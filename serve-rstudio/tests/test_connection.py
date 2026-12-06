"""Exercise RStudio with Serve's workspace identity and security settings."""

import json
import os
import time
import uuid
from html.parser import HTMLParser

import docker
import pytest
import requests


@pytest.fixture(scope="module")
def rstudio():
    client = docker.from_env()
    volume = client.volumes.create()
    container = None
    session = requests.Session()
    session.headers["User-Agent"] = (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
    mount = {volume.name: {"bind": "/home/jovyan/data", "mode": "rw"}}
    try:
        client.containers.run(
            os.environ["IMAGE_NAME"],
            platform="linux/amd64",
            user="0:0",
            entrypoint="chown",
            command=["1000:1000", "/home/jovyan/data"],
            volumes=mount,
            remove=True,
        )
        container = client.containers.run(
            os.environ["IMAGE_NAME"],
            platform="linux/amd64",
            user="1000:1000",
            cap_drop=["ALL"],
            security_opt=["no-new-privileges:true"],
            ports={"8787/tcp": ("127.0.0.1", None)},
            volumes=mount,
            detach=True,
        )
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            container.reload()
            if container.status != "running":
                pytest.fail(container.logs().decode(errors="replace"))
            port = container.ports["8787/tcp"][0]["HostPort"]
            url = f"http://127.0.0.1:{port}/"
            try:
                if session.get(url, timeout=10).status_code == 200:
                    break
            except requests.RequestException:
                pass
            time.sleep(1)
        else:
            pytest.fail(container.logs().decode(errors="replace"))
        yield {"container": container, "url": url, "session": session}
    finally:
        session.close()
        if container is not None:
            container.remove(force=True, v=True)
        volume.remove()
        client.close()


def _r(rstudio, code):
    result = rstudio["container"].exec_run(["Rscript", "-e", code])
    assert result.exit_code == 0, result.output.decode(errors="replace")
    return result.output.decode()


def test_serve_identity(rstudio):
    result = rstudio["container"].exec_run(["id"])
    assert result.exit_code == 0
    assert b"uid=1000(jovyan) gid=1000(jovyan)" in result.output
    _r(
        rstudio,
        'stopifnot(Sys.getenv("HOME") == "/home/jovyan", Sys.getenv("TZ") == "Etc/UTC")',
    )


def test_rstudio_frontend(rstudio):
    response = rstudio["session"].get(rstudio["url"], timeout=30)
    assert response.status_code == 200
    assert "RStudio" in response.text
    assert "Browser Not Supported" not in response.text
    assert "rstudio.nocache.js" in response.text
    assert "Sign in to RStudio" not in response.text


def test_r_session_initialization(rstudio):
    session = rstudio["session"]

    class CsrfParser(HTMLParser):
        token = None

        def handle_starttag(self, tag, attrs):
            values = dict(attrs)
            if tag == "meta" and values.get("name") == "rs-csrf-token":
                self.token = values.get("content")

    parser = CsrfParser()
    parser.feed(session.get(rstudio["url"], timeout=30).text)
    assert parser.token, "RStudio did not supply a CSRF token"
    headers = {
        "X-RS-CSRF-Token": parser.token,
        "Origin": rstudio["url"].rstrip("/"),
        "Referer": rstudio["url"],
    }
    response = session.post(
        rstudio["url"] + "rpc/client_init",
        headers=headers,
        json={
            "method": "client_init",
            "clientVersion": "",
            "params": [rstudio["url"], uuid.uuid4().hex],
            "id": 1,
        },
        timeout=120,
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert not data.get("error"), data
    assert data.get("result"), data
    rstudio["rpc"] = data["result"]
    assert "4.6.2" in json.dumps(data), data
    info = data["result"]
    code = (
        'writeLines(as.character(sum(1:3)), "/home/jovyan/data/console-result.txt")\n'
    )
    response = session.post(
        rstudio["url"] + "rpc/console_input",
        headers=headers,
        json={
            "method": "console_input",
            "params": [code, "", 0],
            "id": 2,
            "clientId": info["clientId"],
            "clientVersion": info["client_version"],
        },
        timeout=30,
    )
    assert response.status_code == 200, response.text
    assert not response.json().get("error"), response.text
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        result = rstudio["container"].exec_run(
            ["cat", "/home/jovyan/data/console-result.txt"]
        )
        if result.exit_code == 0:
            assert result.output.strip() == b"6", result.output
            break
        time.sleep(1)
    else:
        pytest.fail("RStudio session did not execute console code")


def test_tidyverse_and_persistent_workspace(rstudio):
    output = _r(
        rstudio,
        """
library(tidyverse)
stopifnot(nrow(systemfonts::system_fonts()) > 0)
d <- tibble(x=1:3, y=c(2,4,6))
stopifnot(sum(d$x) == 6)
stopifnot(abs(predict(lm(y ~ x, data=d), data.frame(x=4)) - 8) < 1e-6)
saveRDS(d, '/home/jovyan/data/smoke.rds')
stopifnot(identical(readRDS('/home/jovyan/data/smoke.rds'), d))
ggsave('/home/jovyan/data/smoke.png', ggplot(d, aes(x, y)) + geom_point())
stopifnot(file.info('/home/jovyan/data/smoke.png')$size > 0)
cat('TIDYVERSE_OK')
""",
    )
    assert "TIDYVERSE_OK" in output


def test_bioconductor_release_and_repositories(rstudio):
    _r(
        rstudio,
        """
stopifnot(as.character(BiocManager::version()) == '3.23')
stopifnot(requireNamespace('BiocVersion', quietly=TRUE))
stopifnot(getRversion() == '4.6.2')
stopifnot(getOption('repos')[["CRAN"]] == 'https://packagemanager.posit.co/cran/__linux__/rhel10/latest')
stopifnot(grepl('R/4.6.2', getOption('HTTPUserAgent'), fixed=TRUE))
""",
    )


def test_native_r_extension_compilation(rstudio):
    script = r"""
set -e
cd /home/jovyan/data
printf '%s\n' '#include <R.h>' '#include <Rinternals.h>' 'SEXP serve_answer(void) { return ScalarInteger(42); }' > serve_compile.c
R CMD SHLIB serve_compile.c
Rscript -e 'dyn.load("serve_compile.so"); stopifnot(.Call("serve_answer") == 42L); cat("R_COMPILE_OK")'
"""
    result = rstudio["container"].exec_run(["bash", "-lc", script])
    assert result.exit_code == 0, result.output.decode()
    assert "R_COMPILE_OK" in result.output.decode()


def test_document_rendering(rstudio):
    output = _r(
        rstudio,
        """
writeLines(c('---', 'title: Serve smoke test', 'output: html_document', '---', '', '```{r}', 'sum(1:3)', '```'), '/home/jovyan/data/smoke.Rmd')
rmarkdown::render('/home/jovyan/data/smoke.Rmd', quiet=TRUE)
stopifnot(file.info('/home/jovyan/data/smoke.html')$size > 0)
cat('RENDER_OK')
""",
    )
    assert "RENDER_OK" in output


def test_package_installation_as_workspace_user(rstudio):
    output = _r(
        rstudio,
        """
root <- '/home/jovyan/data/serveSmoke'
dir.create(file.path(root, 'R'), recursive=TRUE, showWarnings=FALSE)
writeLines(c('Package: serveSmoke', 'Version: 0.0.1', 'Title: Serve Test Package', 'Description: A local installation smoke test.', 'License: MIT', 'Author: Serve', 'Maintainer: Serve <test@example.org>'), file.path(root, 'DESCRIPTION'))
writeLines('export(answer)', file.path(root, 'NAMESPACE'))
writeLines('answer <- function() 42L', file.path(root, 'R/answer.R'))
lib <- '/home/jovyan/data/user-library'
dir.create(lib, showWarnings=FALSE)
install.packages(root, repos=NULL, type='source', lib=lib)
library(serveSmoke, lib.loc=lib)
stopifnot(answer() == 42L)
cat('PACKAGE_INSTALL_OK')
""",
    )
    assert "PACKAGE_INSTALL_OK" in output


def test_native_package_with_c_cpp_and_fortran(rstudio):
    output = _r(
        rstudio,
        r"""
root <- '/home/jovyan/data/serveNativeSmoke'
dir.create(file.path(root, 'src'), recursive=TRUE, showWarnings=FALSE)
dir.create(file.path(root, 'R'), showWarnings=FALSE)
writeLines(c('Package: serveNativeSmoke', 'Version: 0.0.1', 'Title: Native Serve Test', 'Description: Tests the standard C, C++ and Fortran toolchain.', 'License: MIT', 'Author: Serve', 'Maintainer: Serve <test@example.org>'), file.path(root, 'DESCRIPTION'))
writeLines(c('useDynLib(serveNativeSmoke)', 'export(native_pid, cpp_sum, fortran_sum)'), file.path(root, 'NAMESPACE'))
writeLines(c('#include <Rinternals.h>', '#include <unistd.h>', '#include <linux/types.h>', 'SEXP serve_pid(void) { __u32 pid = (__u32)getpid(); return ScalarInteger((int)pid); }'), file.path(root, 'src/native.c'))
writeLines(c('#include <vector>', '#include <numeric>', '#include <Rinternals.h>', 'extern "C" SEXP serve_cpp_sum(SEXP x) { std::vector<double> v(REAL(x), REAL(x) + XLENGTH(x)); return ScalarReal(std::accumulate(v.begin(), v.end(), 0.0)); }'), file.path(root, 'src/vector.cpp'))
writeLines(c('subroutine serve_fortran_sum(n,x,out)', 'integer n', 'double precision x(n),out', 'out=sum(x)', 'end subroutine'), file.path(root, 'src/sum.f90'))
writeLines(c('native_pid <- function() .Call("serve_pid")', 'cpp_sum <- function(x) .Call("serve_cpp_sum", as.double(x))', 'fortran_sum <- function(x) .Fortran("serve_fortran_sum", as.integer(length(x)), as.double(x), out=double(1))$out'), file.path(root, 'R/native.R'))
lib <- '/home/jovyan/data/native-library'
dir.create(lib, showWarnings=FALSE)
install.packages(root, repos=NULL, type='source', lib=lib)
library(serveNativeSmoke, lib.loc=lib)
stopifnot(native_pid() == Sys.getpid(), cpp_sum(1:3) == 6, fortran_sum(1:3) == 6)
cat('NATIVE_C_CPP_FORTRAN_OK')
""",
    )
    assert "NATIVE_C_CPP_FORTRAN_OK" in output


def test_cran_binary_and_source_installation(rstudio):
    output = _r(
        rstudio,
        r"""
options(timeout=max(120, getOption('timeout')))
lib <- '/home/jovyan/data/cran-library'
dir.create(lib, showWarnings=FALSE)
stopifnot(file.access(.libPaths()[1], 2) == 0)
install.packages('jsonlite')
library(jsonlite)
stopifnot(startsWith(find.package('jsonlite'), Sys.getenv('R_LIBS_USER')))
stopifnot(fromJSON('{"value":42}')$value == 42)
install.packages('digest', repos='https://cloud.r-project.org', type='source', lib=lib)
library(digest, lib.loc=lib)
stopifnot(nchar(digest('serve')) == 32)
cat('CRAN_BINARY_AND_SOURCE_OK')
""",
    )
    assert "* installing *binary* package" in output
    assert "* installing *source* package" in output
    assert "CRAN_BINARY_AND_SOURCE_OK" in output


def test_bundled_quarto_rendering(rstudio):
    _r(
        rstudio,
        "writeLines(c('---', 'title: Serve Quarto test', 'format: html', '---', '', 'A rendering test.'), '/home/jovyan/data/quarto-smoke.qmd')",
    )
    result = rstudio["container"].exec_run(
        [
            "/usr/lib/rstudio-server/bin/quarto/bin/quarto",
            "render",
            "/home/jovyan/data/quarto-smoke.qmd",
            "--to",
            "html",
        ]
    )
    assert result.exit_code == 0, result.output.decode()
    _r(rstudio, "stopifnot(file.info('/home/jovyan/data/quarto-smoke.html')$size > 0)")
