# Serve JupyterLab base

The image pins the official Jupyter minimal-notebook image and installs the
checksum-verified official Git LFS release. Python dependencies are installed
from released wheels only; no patched tools or source builds are used.

JupyterLab 4 and Notebook 7 are retained. Legacy Notebook Classic is removed
because it bundles unpatched JavaScript. The image runs as UID 1000 / GID 100
and retains pip and conda for notebook users. Python is upgraded from 3.11 in
the deployed 2023 image to 3.13; user-installed packages need to support it.

MLflow, boto3 and MinIO client versions are pinned in `requirements.txt`. Tests
cover notebook execution on a mounted project volume, both frontends, token
authentication and a URL prefix. Separate integration tests use isolated MLflow
3.1.1 and MinIO 2025.6.13 fixtures matching the deployed server versions; they
verify S3 transfers, tracking parameters/metrics, artifacts and a model round trip.
Newer MLflow features can require a newer tracking server; the tests cover the
core tracking, artifact and model APIs used here. The older fixtures are test-only, have no published ports and are removed
along with their test data and Docker network after each run.

Update the base image tag/digest and `GIT_LFS_VERSION` in both Dockerfiles when
upgrading; update released Python versions in `requirements.txt`, then rebuild,
test and rescan. CI tests the production image before publishing.

From the repository root, run `./dev_scripts/run_jupyterlab.sh` to build and test.
