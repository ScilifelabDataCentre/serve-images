"""Exercise the runtime with the identity and storage layout used by Serve."""

import io
import os
import time
import uuid
import zipfile
from pathlib import Path

import docker
import pytest
import requests


def _wait(instance):
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        instance.reload()
        if instance.status != "running":
            pytest.fail(instance.logs().decode(errors="replace"))
        port = instance.ports["8080/tcp"][0]["HostPort"]
        url = f"http://127.0.0.1:{port}"
        try:
            if requests.get(url + "/health", timeout=3).status_code == 200:
                return url
        except requests.RequestException:
            pass
        time.sleep(1)
    pytest.fail(instance.logs().decode(errors="replace"))


def _login(url):
    session = requests.Session()
    response = session.post(url + "/api/login", json={}, timeout=10)
    assert response.status_code == 200, response.text
    session.headers["X-Auth"] = response.text.strip()
    return session


@pytest.fixture(scope="module")
def browser():
    client = docker.from_env()
    image = os.environ["IMAGE_NAME"]
    platform = os.environ.get("IMAGE_PLATFORM", "linux/amd64")
    volume = client.volumes.create()
    instance = None
    session = None
    try:
        client.containers.run(
            image,
            platform=platform,
            user="0:0",
            entrypoint="/bin/ash",
            command=["-c", "chown 1000:1000 /srv/project"],
            volumes={volume.name: {"bind": "/srv/project", "mode": "rw"}},
            remove=True,
        )
        instance = client.containers.run(
            image,
            platform=platform,
            user="1000:1000",
            environment={"FB_USERNAME": "dummyvalue", "FB_PASSWORD": "dummyvalue123"},
            cap_drop=["ALL"],
            security_opt=["no-new-privileges:true"],
            volumes={volume.name: {"bind": "/srv/project", "mode": "rw"}},
            ports={"8080/tcp": ("127.0.0.1", None)},
            detach=True,
        )
        url = _wait(instance)
        session = _login(url)
        yield {"container": instance, "url": url, "session": session}
    finally:
        if session:
            session.close()
        if instance:
            instance.remove(force=True, v=True)
        volume.remove()
        client.close()


def test_runtime_identity_and_tools(browser):
    instance = browser["container"]
    result = instance.exec_run(["id"])
    assert result.exit_code == 0
    assert "uid=1000(serve) gid=1000(serve)" in result.output.decode()
    result = instance.exec_run(["/bin/ash", "-c", "tr '\\000' ' ' < /proc/1/cmdline"])
    assert "/filebrowser --config /.filebrowser.json" in result.output.decode()
    for command in (
        ["/filebrowser", "version"],
        ["wget", "--version"],
        ["zip", "-v"],
        ["unzip", "-v"],
    ):
        result = instance.exec_run(command)
        assert result.exit_code == 0, result.output.decode()


def test_frontend_and_branding(browser):
    response = requests.get(browser["url"] + "/", timeout=10)
    assert response.status_code == 200
    assert "Serve File Manager" in response.text
    assert '"EnableExec":false' in response.text
    assert '"NoAuth":true' in response.text
    css = requests.get(browser["url"] + "/static/custom.css", timeout=10)
    assert css.status_code == 200
    assert (
        css.content
        == (Path(__file__).resolve().parents[1] / "branding/custom.css").read_bytes()
    )
    result = browser["container"].exec_run(
        ["test", "-r", "/home/serve/branding/custom.css"]
    )
    assert result.exit_code == 0


def test_file_upload_edit_download_delete(browser):
    session = browser["session"]
    url = browser["url"]
    name = "smoke-" + uuid.uuid4().hex + ".txt"
    path = "/project/" + name
    try:
        response = session.post(
            url + "/api/resources" + path, data=b"initial", timeout=10
        )
        assert response.status_code in (200, 201), response.text
        response = session.get(url + "/api/resources/project/", timeout=10)
        assert response.status_code == 200, response.text
        assert name in [item["name"] for item in response.json()["items"]]
        response = session.put(
            url + "/api/resources" + path, data=b"edited", timeout=10
        )
        assert response.status_code in (200, 204), response.text
        response = session.get(url + "/api/raw" + path, timeout=10)
        assert response.status_code == 200
        assert response.content == b"edited"
        response = session.get(
            url + "/api/raw/project/", params={"algo": "zip"}, timeout=10
        )
        assert response.status_code == 200
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            member = next(item for item in archive.namelist() if item.endswith(name))
            assert archive.read(member) == b"edited"
    finally:
        response = session.delete(url + "/api/resources" + path, timeout=10)
        assert response.status_code in (200, 204), response.text
    assert session.get(url + "/api/resources" + path, timeout=10).status_code == 404


def test_external_symlink_is_not_served(browser):
    instance = browser["container"]
    name = "outside-" + uuid.uuid4().hex
    result = instance.exec_run(["ln", "-s", "/etc/passwd", "/srv/project/" + name])
    assert result.exit_code == 0
    try:
        response = browser["session"].get(
            browser["url"] + "/api/raw/project/" + name, timeout=10
        )
        assert response.status_code in (400, 403, 404), response.text
    finally:
        instance.exec_run(["rm", "/srv/project/" + name])


def test_restart_preserves_database_and_storage(browser):
    instance = browser["container"]
    name = "restart-" + uuid.uuid4().hex + ".txt"
    url = browser["url"]
    response = browser["session"].post(
        url + "/api/resources/project/" + name, data=b"persisted", timeout=10
    )
    assert response.status_code in (200, 201), response.text
    instance.restart(timeout=10)
    url = _wait(instance)
    session = _login(url)
    try:
        response = session.get(url + "/api/raw/project/" + name, timeout=10)
        assert response.status_code == 200
        assert response.content == b"persisted"
    finally:
        session.delete(url + "/api/resources/project/" + name, timeout=10)
        session.close()
    assert "already exists" not in instance.logs().decode(errors="replace")
