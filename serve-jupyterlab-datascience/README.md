# Serve JupyterLab data-science image

Uses the official `quay.io/jupyter/datascience-notebook` release pinned by date and digest in `Dockerfile`. The current image has Python 3.13, R 4.5 and Julia 1.13, with JupyterLab 4 and Notebook 7. Classic Notebook is removed because it bundles unpatched JavaScript dependencies.

The image runs as `1000:100`, matching the Serve JupyterLab chart. Test both a fresh workspace and an existing user volume before upgrading a deployment; existing notebooks and user-installed packages may need changes for the newer language versions.

## Release dependencies

Git LFS is downloaded as a checksum-verified official release binary. PyArrow uses the official PyPI wheel at the same version as the upstream Conda package; the Conda build crashes under AMD64 emulation on the development Mac. No tools or dependencies are rebuilt with custom security patches.

Ubuntu packages are upgraded during the build. Duplicate Ubuntu compiler/header packages are removed; the upstream Conda C/C++/Fortran compilers, sysroot, R development support, `make` and `xz` remain available. The standard compiler commands point to those Conda compilers.

Unused Julia test, documentation, fixture and development environments are omitted. These contain separate lockfiles for old dependencies. The active Julia runtime manifests and installed runtime libraries are preserved; removing those files does not patch runtime libraries. Trivy findings are not suppressed.

Update the upstream image date/digest and `GIT_LFS_VERSION` / `PYARROW_VERSION` to compatible official releases, then rebuild, run the tests and rescan. Published upstream binaries may still have findings until their maintainers release fixes.

## Validation

Build and test the production Dockerfile:

```sh
docker build --pull -t test-image ./serve-jupyterlab-datascience
python3 -m pip install -r ./serve-jupyterlab-datascience/tests/requirements.txt
IMAGE_NAME=test-image python3 -m pytest ./serve-jupyterlab-datascience/tests
```

The tests use disposable containers and volumes. They exercise both `/` and a URL prefix, JupyterLab/Notebook frontends, authentication, notebook execution, Git LFS, Python scientific/Arrow/HDF5/plotting packages, the Python/R bridge, R tidyverse/storage, Julia linear algebra/HDF5, and native R extension compilation. They use Serve's UID/GID and container security settings. `Dockerfile.test` adds the notebook fixture for manual use; automated tests mount their own workspace and test the production image.
