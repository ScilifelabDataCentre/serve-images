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
    finally:
        if ws is not None:
            ws.close()
        response = session.delete(url + "api/kernels/" + kernel, timeout=10)
        assert response.status_code == 204, response.text


def _execute(ws, code, timeout=90):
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
    deadline = time.monotonic() + timeout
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


def _run_kernel(notebook, language, code):
    session = notebook["session"]
    url = notebook["url"]
    response = session.get(url + "api/kernelspecs", timeout=10)
    assert response.status_code == 200
    specs = response.json()["kernelspecs"]
    names = [
        name
        for name, spec in specs.items()
        if spec["spec"]["language"].lower() == language
    ]
    assert names, f"No {language} kernel in {list(specs)}"
    response = session.post(url + "api/kernels", json={"name": names[0]}, timeout=60)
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
        return _execute(ws, code, timeout=300)
    finally:
        if ws is not None:
            ws.close()
        response = session.delete(url + "api/kernels/" + kernel, timeout=30)
        assert response.status_code == 204, response.text


def test_scientific_python_and_r_bridge(notebook):
    code = """
import numpy as np, pandas as pd, scipy.linalg, h5py, matplotlib, pyarrow as pa
import pyarrow.parquet as pq
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.linear_model import LinearRegression
from rpy2.robjects import r
import ipywidgets
assert np.allclose(scipy.linalg.solve([[3., 1.], [1., 2.]], [9., 8.]), [2., 3.])
assert pd.DataFrame({'x': [1, 2, 3]}).x.sum() == 6
table = pa.table({'x': [1, 2, 3]})
pq.write_table(table, 'serve-test-volume/arrow.parquet')
assert pq.read_table('serve-test-volume/arrow.parquet').equals(table)
model = LinearRegression().fit([[0.], [1.]], [0., 2.])
assert abs(model.predict([[2.]])[0] - 4.) < 1e-6
with h5py.File('serve-test-volume/python-science.h5', 'w') as f:
    f['sample'] = [1, 2, 3]
with h5py.File('serve-test-volume/python-science.h5', 'r') as f:
    assert list(f['sample'][:]) == [1, 2, 3]
plt.plot([1, 2, 3]); plt.savefig('serve-test-volume/python-science.png'); plt.close()
assert list(r('sum(c(1, 2, 3))'))[0] == 6
assert ipywidgets.IntSlider(value=3).value == 3
print('PYTHON_SCIENCE_OK')
"""
    assert "PYTHON_SCIENCE_OK" in _run_kernel(notebook, "python", code)


def test_r_kernel_tidyverse_and_storage(notebook):
    code = """
library(tidyverse)
d <- tibble(x=1:3, y=c(2,4,6))
stopifnot(sum(d$x) == 6)
fit <- lm(y ~ x, data=d)
stopifnot(abs(predict(fit, data.frame(x=4)) - 8) < 1e-6)
saveRDS(d, file='serve-test-volume/r-science.rds')
stopifnot(identical(readRDS('serve-test-volume/r-science.rds'), d))
cat('R_KERNEL_OK')
"""
    assert "R_KERNEL_OK" in _run_kernel(notebook, "r", code)


def test_julia_kernel_linear_algebra_and_hdf5(notebook):
    code = r"""
using LinearAlgebra, HDF5
A = [3.0 1.0; 1.0 2.0]
@assert isapprox(A \ [9.0, 8.0], [2.0, 3.0])
h5open("serve-test-volume/julia-science.h5", "w") do f
    f["sample"] = [1, 2, 3]
end
values = h5open("serve-test-volume/julia-science.h5", "r") do f
    read(f["sample"])
end
@assert values == [1, 2, 3]
println("JULIA_KERNEL_OK")
"""
    assert "JULIA_KERNEL_OK" in _run_kernel(notebook, "julia", code)


def test_r_native_extension_compilation(notebook):
    script = r"""
set -e
cd /home/jovyan/work/serve-test-volume
printf '%s\n' '#include <R.h>' '#include <Rinternals.h>' 'SEXP serve_answer(void) { return ScalarInteger(42); }' > serve_compile.c
R CMD SHLIB serve_compile.c
Rscript -e 'dyn.load("serve_compile.so"); stopifnot(.Call("serve_answer") == 42L); cat("R_COMPILE_OK")'
"""
    result = notebook["container"].exec_run(["bash", "-lc", script])
    assert result.exit_code == 0, result.output.decode()
    assert "R_COMPILE_OK" in result.output.decode()
