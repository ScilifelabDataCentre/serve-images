"""Exercise code-server with the Serve chart command, identity, Python and extensions."""

import os
import time

import docker
import pytest
import requests


@pytest.fixture(scope="module")
def ide():
    c = docker.from_env()
    image = os.environ["IMAGE_NAME"]
    app = c.containers.run(
        image,
        platform="linux/amd64",
        entrypoint="/bin/bash",
        command=[
            "-l",
            "-c",
            "umask 007 && exec /usr/bin/code-server --auth=none --bind-addr=0.0.0.0:8080 /home/serve/",
        ],
        user="1001:1000",
        cap_drop=["ALL"],
        security_opt=["no-new-privileges:true"],
        ports={"8080/tcp": ("127.0.0.1", None)},
        detach=True,
    )
    try:
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            app.reload()
            if app.status != "running":
                pytest.fail(app.logs().decode(errors="replace"))
            url = "http://127.0.0.1:" + app.ports["8080/tcp"][0]["HostPort"]
            try:
                if requests.get(url + "/healthz", timeout=3).status_code == 200:
                    break
            except requests.RequestException:
                pass
            time.sleep(1)
        else:
            pytest.fail(app.logs().decode(errors="replace"))
        yield app, url
    finally:
        app.remove(force=True, v=True)
        c.close()


def check(app, cmd):
    r = app.exec_run(cmd)
    assert r.exit_code == 0, r.output.decode(errors="replace")
    return r.output.decode()


def test_ide_frontend_and_chart_port(ide):
    app, url = ide
    r = requests.get(url + "/", timeout=10)
    assert r.status_code == 200
    assert "vscode" in r.text.lower() or "code-server" in r.text.lower()
    assert "4.146.0" in check(app, ["code-server", "--version"])


def test_python_jupyter_extensions_and_shared_permissions(ide):
    app, url = ide
    extensions = check(app, ["code-server", "--list-extensions", "--show-versions"])
    assert (
        "ms-python.python@2026.10.0" in extensions
        and "ms-toolsai.jupyter@2025.9.1" in extensions
    )
    assert "1001:1000" in check(
        app, ["bash", "-lc", "printf '%s:%s' $(id -u) $(id -g)"]
    )
    check(
        app,
        [
            "bash",
            "-lc",
            "umask 007; mkdir -p /home/serve/serve-test; printf 'print(42)\\n' > /home/serve/serve-test/check.py; test $(stat -c %a /home/serve/serve-test/check.py) = 660; test $(python /home/serve/serve-test/check.py) = 42; python -m pip check",
        ],
    )
    code = """from jupyter_client import KernelManager
km=KernelManager(kernel_name='python3');km.start_kernel();kc=km.blocking_client();kc.start_channels()
try:
 kc.wait_for_ready(timeout=30);mid=kc.execute('print(6*7)');found=False
 while True:
  m=kc.get_iopub_msg(timeout=30)
  if m['parent_header'].get('msg_id')!=mid:continue
  if m['msg_type']=='stream':found|='42' in m['content']['text']
  if m['msg_type']=='error':raise RuntimeError(m['content'])
  if m['msg_type']=='status' and m['content']['execution_state']=='idle':break
 assert found
finally:kc.stop_channels();km.shutdown_kernel(now=True)
"""
    check(app, ["/home/serve/.venv/bin/python", "-c", code])
