"""Keep user package compilation working after removing duplicate OS toolchains."""

import os

import docker


def test_c_cpp_fortran_and_python_extension_installation():
    code = r"""
import importlib
import pathlib
import shutil
import subprocess
import tempfile

for name in ('linux-libc-dev', 'gcc', 'g++', 'gfortran'):
    package = subprocess.run(['dpkg-query', '-W', '-f=${db:Status-Status}', name], capture_output=True, text=True)
    assert package.stdout != 'installed', (name, package.stdout)

with tempfile.TemporaryDirectory() as work:
    root = pathlib.Path(work)
    cases = [
        ('gcc', 'probe.c', '#include <stdio.h>\nint main(void) { puts("42"); return 0; }\n'),
        ('g++', 'probe.cpp', '#include <iostream>\n#include <vector>\nint main() { std::vector<int> v{40,2}; std::cout << v[0]+v[1] << "\\n"; }\n'),
        ('gfortran', 'probe.f90', 'program probe\n print *, 42\nend program probe\n'),
    ]
    for compiler, filename, content in cases:
        assert shutil.which(compiler), compiler
        source = root / filename
        source.write_text(content)
        executable = root / compiler
        subprocess.run([compiler, str(source), '-o', str(executable)], check=True)
        assert subprocess.check_output([str(executable)], text=True).strip() == '42'
    (root / 'probe.c').write_text(
        '#include <Python.h>\n'
        'static PyObject *answer(PyObject *self, PyObject *args) { return PyLong_FromLong(42); }\n'
        'static PyMethodDef methods[] = {{"answer", answer, METH_NOARGS, "answer"}, {NULL, NULL, 0, NULL}};\n'
        'static struct PyModuleDef module = {PyModuleDef_HEAD_INIT, "serve_compiler_probe", NULL, -1, methods};\n'
        'PyMODINIT_FUNC PyInit_serve_compiler_probe(void) { return PyModule_Create(&module); }\n'
    )
    (root / 'setup.py').write_text(
        'from setuptools import setup, Extension\n'
        'setup(name="serve-compiler-probe", version="0.0.0", ext_modules=[Extension("serve_compiler_probe", ["probe.c"])])\n'
    )
    subprocess.run(['python', '-m', 'pip', 'install', '--no-index', '--no-build-isolation', '--no-deps', str(root)], check=True)
    importlib.invalidate_caches()
    assert importlib.import_module('serve_compiler_probe').answer() == 42
print('C_CPP_FORTRAN_AND_PYTHON_EXTENSION_PASSED')
"""
    client = docker.from_env()
    instance = client.containers.run(
        os.environ["IMAGE_NAME"],
        ["-c", code],
        entrypoint="python",
        platform=os.environ.get("IMAGE_PLATFORM", "linux/amd64"),
        user="1000:100",
        network_mode="none",
        cap_drop=["ALL"],
        security_opt=["no-new-privileges:true"],
        detach=True,
    )
    try:
        status = instance.wait(timeout=360)["StatusCode"]
        output = instance.logs().decode(errors="replace")
        assert status == 0, output
        assert "C_CPP_FORTRAN_AND_PYTHON_EXTENSION_PASSED" in output
    finally:
        instance.remove(force=True, v=True)
        client.close()
