"""Exercise the published runtime image through Jupyter's HTTP/WebSocket APIs."""

import datetime
import json
import os
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse

import docker
import pytest
import requests
from websocket import WebSocketTimeoutException, create_connection


@pytest.fixture(scope="module", params=["/", "/serve-security/"])
def notebook(request):
    client = docker.from_env()
    token = uuid.uuid4().hex
    volume = client.volumes.create()
    instance = None
    session = requests.Session()
    session.headers["Authorization"] = f"token {token}"
    mount = {volume.name: {"bind": "/home/jovyan/work/serve-test-volume", "mode": "rw"}}
    try:
        client.containers.run(
            os.environ["IMAGE_NAME"],
            platform=os.environ.get("IMAGE_PLATFORM", "linux/amd64"),
            user="0:0",
            entrypoint="chown",
            command=["1000:100", "/home/jovyan/work/serve-test-volume"],
            volumes=mount,
            remove=True,
        )
        instance = client.containers.run(
            os.environ["IMAGE_NAME"],
            platform=os.environ.get("IMAGE_PLATFORM", "linux/amd64"),
            command=[
                "start-notebook.py",
                f"--IdentityProvider.token={token}",
                f"--ServerApp.base_url={request.param}",
            ],
            ports={"8888/tcp": ("127.0.0.1", None)},
            working_dir="/home/jovyan/work",
            volumes=mount,
            user="1000:100",
            cap_drop=["ALL"],
            security_opt=["no-new-privileges:true"],
            detach=True,
        )
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            instance.reload()
            if instance.status != "running":
                pytest.fail(instance.logs().decode(errors="replace"))
            port = instance.ports["8888/tcp"][0]["HostPort"]
            url = f"http://127.0.0.1:{port}{request.param}"
            try:
                if session.get(url + "api/status", timeout=5).status_code == 200:
                    break
            except requests.RequestException:
                pass
            time.sleep(1)
        else:
            pytest.fail(instance.logs().decode(errors="replace"))
        yield {"container": instance, "url": url, "session": session, "token": token}
    finally:
        session.close()
        if instance is not None:
            instance.remove(force=True, v=True)
        volume.remove()
        client.close()


def test_identity_and_package_tools(notebook):
    code = """
import importlib.metadata as m
import importlib.util
import os
assert (os.getuid(), os.getgid()) == (1000, 100)
assert importlib.util.find_spec('nbclassic') is None
assert m.version('notebook').startswith('7.')
assert m.version('jupyterlab').startswith('4.')
assert m.version('pip') == '26.3'
"""
    result = notebook["container"].exec_run(["python", "-c", code])
    assert result.exit_code == 0, result.output.decode()
    for command in (["conda", "--version"], ["git", "lfs", "version"]):
        result = notebook["container"].exec_run(command)
        assert result.exit_code == 0, result.output.decode()


def test_lab_frontend(notebook):
    response = notebook["session"].get(notebook["url"] + "lab", timeout=10)
    assert response.status_code == 200
    assert "JupyterLab" in response.text


def test_notebook_frontend(notebook):
    response = notebook["session"].get(notebook["url"] + "tree", timeout=10)
    assert response.status_code == 200
    assert "Jupyter Notebook" in response.text


def test_api_requires_authentication(notebook):
    response = requests.get(
        notebook["url"] + "api/contents", timeout=5, allow_redirects=False
    )
    assert response.status_code in (302, 403)


def test_notebook_execution_and_git_lfs(notebook):
    session = notebook["session"]
    url = notebook["url"]
    fixture = Path(__file__).resolve().parent / "notebooks/basic.ipynb"
    content = json.loads(fixture.read_text())
    path = "serve-test-volume/security-smoke.ipynb"
    response = session.put(
        url + "api/contents/" + path,
        json={"type": "notebook", "format": "json", "content": content},
        timeout=10,
    )
    assert response.status_code in (200, 201), response.text
    response = session.get(url + "api/contents/" + path, timeout=10)
    assert response.status_code == 200
    code = [
        c["source"]
        for c in response.json()["content"]["cells"]
        if c["cell_type"] == "code" and c["source"]
    ]
    response = session.post(url + "api/kernels", json={"name": "python3"}, timeout=30)
    assert response.status_code == 201, response.text
    kernel = response.json()["id"]
    ws = None
    try:
        ws = create_connection(
            url.replace("http://", "ws://", 1) + f"api/kernels/{kernel}/channels",
            header={"Authorization": f"token {notebook['token']}"},
            origin=f"http://{urlparse(url).netloc}",
            timeout=5,
        )
        outputs = [_execute(ws, c) for c in code]
        assert outputs[0].strip() == "9"
        assert "Git LFS initialized." in outputs[1]
        assert outputs[2].startswith("git-lfs/")
        assert (
            _execute(ws, "import mlflow, boto3, minio; print(mlflow.__version__)")
            .strip()
            .splitlines()[-1]
            == "3.18.0"
        )
    finally:
        if ws is not None:
            ws.close()
        response = session.delete(url + "api/kernels/" + kernel, timeout=10)
        assert response.status_code == 204, response.text


def _execute(ws, code):
    message_id = uuid.uuid4().hex
    ws.send(
        json.dumps(
            {
                "header": {
                    "msg_id": message_id,
                    "username": "test",
                    "session": uuid.uuid4().hex,
                    "date": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    "msg_type": "execute_request",
                    "version": "5.3",
                },
                "parent_header": {},
                "metadata": {},
                "channel": "shell",
                "content": {
                    "code": code,
                    "silent": False,
                    "store_history": False,
                    "user_expressions": {},
                    "allow_stdin": False,
                    "stop_on_error": True,
                },
            }
        )
    )
    output = []
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        try:
            message = json.loads(ws.recv())
        except WebSocketTimeoutException:
            continue
        if message.get("parent_header", {}).get("msg_id") != message_id:
            continue
        kind = message.get("msg_type", message.get("header", {}).get("msg_type"))
        if kind == "error":
            pytest.fail(str(message["content"]))
        if kind == "stream" and message["content"]["name"] == "stdout":
            output.append(message["content"]["text"])
        if kind == "status" and message["content"]["execution_state"] == "idle":
            return "".join(output)
    pytest.fail("Kernel execution timed out")
