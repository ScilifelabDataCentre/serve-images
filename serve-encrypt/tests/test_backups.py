"""Round-trip backups against an isolated PostgreSQL 15.6 fixture."""

import os
import time
import uuid

import docker
import pytest


@pytest.fixture(scope="module")
def backup():
    client = docker.from_env()
    image = os.environ["IMAGE_NAME"]
    platform = os.environ.get("IMAGE_PLATFORM", "linux/amd64")
    network = client.networks.create(
        "serve-backup-test-" + uuid.uuid4().hex, internal=True
    )
    volumes = [client.volumes.create() for _ in range(3)]
    dumps, keys, media = volumes
    database = None
    try:
        mounts = {
            dumps.name: {"bind": "/dumps", "mode": "rw"},
            keys.name: {"bind": "/test-gnupg", "mode": "rw"},
            media.name: {"bind": "/serve-media", "mode": "rw"},
        }
        client.containers.run(
            image,
            platform=platform,
            entrypoint="bash",
            user="0:0",
            remove=True,
            volumes=mounts,
            command=[
                "-ec",
                "chown 1000:1000 /dumps /test-gnupg /serve-media; chmod 700 /test-gnupg; printf 'media backup round trip' > /serve-media/probe.txt",
            ],
        )
        client.containers.run(
            image,
            platform=platform,
            entrypoint="gpg",
            user="1000:1000",
            remove=True,
            environment={"GNUPGHOME": "/test-gnupg"},
            volumes={keys.name: {"bind": "/test-gnupg", "mode": "rw"}},
            command=[
                "--batch",
                "--pinentry-mode",
                "loopback",
                "--passphrase",
                "",
                "--quick-generate-key",
                "Image test <image-test@example.invalid>",
                "future-default",
                "default",
                "1d",
            ],
        )
        password = uuid.uuid4().hex
        database = client.containers.run(
            "postgres:15.6-bookworm",
            platform=platform,
            name="serve-backup-pg-" + uuid.uuid4().hex,
            network=network.name,
            environment={"POSTGRES_PASSWORD": password},
            detach=True,
        )
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            ready = database.exec_run(
                ["pg_isready", "-h", "127.0.0.1", "-U", "postgres"]
            )
            if ready.exit_code == 0:
                break
            time.sleep(1)
        else:
            pytest.fail(database.logs().decode(errors="replace"))
        for statement in (
            "CREATE DATABASE backup_source",
            "CREATE DATABASE backup_restored",
        ):
            result = database.exec_run(
                ["psql", "-U", "postgres", "-v", "ON_ERROR_STOP=1", "-c", statement]
            )
            assert result.exit_code == 0, result.output.decode()
        result = database.exec_run(
            [
                "psql",
                "-U",
                "postgres",
                "-d",
                "backup_source",
                "-v",
                "ON_ERROR_STOP=1",
                "-c",
                "CREATE TABLE probe (id integer PRIMARY KEY, value text); INSERT INTO probe VALUES (1, 'round trip'), (2, 'på svenska');",
            ]
        )
        assert result.exit_code == 0, result.output.decode()

        def run(
            script, *, test_key=False, decrypt=False, success=True, image_name=None
        ):
            selected_mounts = {
                dumps.name: {"bind": "/dumps", "mode": "rw"},
                media.name: {"bind": "/serve-media", "mode": "ro"},
            }
            environment = {
                "PGHOST": database.name,
                "PGUSER": "postgres",
                "PGPASSWORD": password,
            }
            if test_key:
                selected_mounts[keys.name] = {
                    "bind": "/test-gnupg",
                    "mode": "rw" if decrypt else "ro",
                }
                environment["GNUPGHOME"] = "/test-gnupg"
            instance = client.containers.run(
                image_name or image,
                platform=platform,
                entrypoint="bash",
                user="1000:1000",
                command=["-o", "pipefail", "-ec", script],
                read_only=True,
                cap_drop=["ALL"],
                security_opt=["no-new-privileges:true"],
                network=network.name,
                volumes=selected_mounts,
                environment=environment,
                detach=True,
            )
            try:
                status = instance.wait(timeout=120)["StatusCode"]
                output = instance.logs().decode(errors="replace")
                if success:
                    assert status == 0, output
                else:
                    assert status != 0, output
                return output
            finally:
                instance.remove(force=True, v=True)

        yield run
    finally:
        if database:
            database.remove(force=True, v=True)
        for volume in volumes:
            volume.remove()
        network.remove()
        client.close()


def test_runtime_identity_and_client_major(backup):
    output = backup("id; pg_dump --version; gpg --version")
    assert "uid=1000(pguser) gid=1000(pguser)" in output
    assert "pg_dump (PostgreSQL) 15." in output
    assert "gpg (GnuPG) 2.2." in output


def test_existing_recipient_on_read_only_filesystem(backup):
    backup(
        "printf 'production recipient probe' | gpg --batch --yes --trust-model always --encrypt -r serve@scilifelab.se --output /dumps/production.gpg; test -s /dumps/production.gpg"
    )
    output = backup("gpg --batch --list-packets /dumps/production.gpg || test $? -eq 2")
    assert "DD98E8D0C31132D8" in output
    assert ":encrypted data packet:" in output or ":aead encrypted packet:" in output


def test_postgres_dump_encrypt_decrypt_restore(backup):
    backup(
        "pg_dump backup_source | gpg --batch --yes --trust-model always --encrypt -r image-test@example.invalid --output /dumps/database.gpg",
        test_key=True,
    )
    backup(
        "gpg --batch --pinentry-mode loopback --passphrase '' --decrypt /dumps/database.gpg | psql -d backup_restored -v ON_ERROR_STOP=1",
        test_key=True,
        decrypt=True,
    )
    output = backup(
        "psql -d backup_restored -At -c 'SELECT value FROM probe ORDER BY id'"
    )
    assert output.strip() == "round trip\npå svenska"


def test_media_archive_encrypt_decrypt(backup):
    backup(
        "tar -czf /dumps/media.tar.gz /serve-media/; gpg --batch --yes --trust-model always --encrypt -r image-test@example.invalid --output /dumps/media.tar.gz.gpg /dumps/media.tar.gz; rm /dumps/media.tar.gz",
        test_key=True,
    )
    backup(
        "gpg --batch --pinentry-mode loopback --passphrase '' --decrypt /dumps/media.tar.gz.gpg | tar -xzOf - serve-media/probe.txt > /dumps/recovered.txt",
        test_key=True,
        decrypt=True,
    )
    assert backup("cat /dumps/recovered.txt") == "media backup round trip"


def test_failed_dump_does_not_report_success_with_pipefail(backup):
    backup(
        "pg_dump nonexistent_database | gpg --batch --yes --trust-model always --encrypt -r serve@scilifelab.se --output /dumps/failed.gpg",
        success=False,
    )


def test_previous_image_can_decrypt_new_backups(backup):
    backup(
        "printf 'legacy decryptor compatibility' | gpg --batch --yes --trust-model always --encrypt -r image-test@example.invalid --output /dumps/legacy.gpg",
        test_key=True,
    )
    backup(
        "gpg --batch --pinentry-mode loopback --passphrase '' --decrypt /dumps/legacy.gpg > /dumps/legacy.txt",
        test_key=True,
        decrypt=True,
        image_name="ghcr.io/scilifelabdatacentre/serve-encrypt:240312-1531",
    )
    assert backup("cat /dumps/legacy.txt") == "legacy decryptor compatibility"
