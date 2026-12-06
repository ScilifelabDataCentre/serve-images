import os
import time

import docker
import pytest
import requests

PORT = 8080


@pytest.fixture(scope="module")
def container():
    client = docker.from_env()
    instance = client.containers.run(
        image=os.environ["IMAGE_NAME"],
        platform=os.environ.get("IMAGE_PLATFORM", "linux/amd64"),
        ports={f"{PORT}/tcp": ("127.0.0.1", None)},
        detach=True,
        mem_limit="1g",
    )
    try:
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            instance.reload()
            if instance.status != "running":
                pytest.fail(instance.logs().decode(errors="replace"))
            try:
                response = requests.get(_get_url(instance) + "/login", timeout=5)
                if response.status_code == 200:
                    break
            except requests.RequestException:
                pass
            time.sleep(1)
        else:
            pytest.fail(
                "ShinyProxy did not become ready:\n"
                + instance.logs().decode(errors="replace")
            )
        yield instance
    finally:
        instance.remove(force=True, v=True)
        client.close()


def test_container_status(container):
    assert container.status == "running"


def test_container_ports(container):
    binding = container.ports[f"{PORT}/tcp"][0]
    assert binding["HostIp"] == "127.0.0.1"
    assert int(binding["HostPort"]) > 0


def test_login(container):
    response = requests.get(_get_url(container) + "/login", timeout=5)
    assert response.status_code == 200
    assert "Shiny" in response.text
    assert "_csrf" in response.text


def _get_url(container):
    binding = container.ports[f"{PORT}/tcp"][0]
    return f"http://127.0.0.1:{binding['HostPort']}"
