ARG JUPYTER_IMAGE=quay.io/jupyter/datascience-notebook:2026-11-23@sha256:7f230d6a36baccb24fa811971f159a20e77a21bcae1ad689cbb467892147ebe1
FROM ${JUPYTER_IMAGE}
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ARG TARGETARCH
ARG GIT_LFS_VERSION=3.8.1
ARG PYARROW_VERSION=26.0.1
LABEL org.opencontainers.image.source=https://github.com/scilifelabdatacentre/serve-images

WORKDIR /home/jovyan

USER 0
# hadolint ignore=DL3008
RUN printf 'Acquire::Retries "3";\nAcquire::http::Timeout "30";\nAcquire::https::Timeout "30";\n' > /etc/apt/apt.conf.d/80-retries \
    && apt-get update --error-on=any \
    && apt-get upgrade --yes --no-install-recommends \
    && apt-get install --yes --no-install-recommends curl ca-certificates \
    && curl -fsSL --retry 3 -o "/tmp/git-lfs-linux-${TARGETARCH}-v${GIT_LFS_VERSION}.tar.gz" \
        "https://github.com/git-lfs/git-lfs/releases/download/v${GIT_LFS_VERSION}/git-lfs-linux-${TARGETARCH}-v${GIT_LFS_VERSION}.tar.gz" \
    && curl -fsSL --retry 3 -o /tmp/git-lfs-hashes.asc \
        "https://github.com/git-lfs/git-lfs/releases/download/v${GIT_LFS_VERSION}/hashes.asc" \
    && awk -v archive="git-lfs-linux-${TARGETARCH}-v${GIT_LFS_VERSION}.tar.gz" \
        '$1 == "SHA256" && $2 == "(" archive ")" { print $4 "  /tmp/" archive }' /tmp/git-lfs-hashes.asc | sha256sum -c - \
    && tar -xzf "/tmp/git-lfs-linux-${TARGETARCH}-v${GIT_LFS_VERSION}.tar.gz" -C /tmp \
    && install -m 0755 "/tmp/git-lfs-${GIT_LFS_VERSION}/git-lfs" /usr/local/bin/git-lfs \
    && git lfs install --system --skip-repo \
    && apt-get purge --yes --auto-remove gcc g++ gfortran linux-libc-dev \
    && apt-get install --yes --no-install-recommends make xz-utils \
    && conda_triplet="$(uname -m)-conda-linux-gnu" \
    && test -x "/opt/conda/bin/${conda_triplet}-cc" \
    && test -x "/opt/conda/bin/${conda_triplet}-c++" \
    && test -x "/opt/conda/bin/${conda_triplet}-gfortran" \
    && ln -s "/opt/conda/bin/${conda_triplet}-cc" /usr/local/bin/gcc \
    && ln -s "/opt/conda/bin/${conda_triplet}-c++" /usr/local/bin/g++ \
    && ln -s "/opt/conda/bin/${conda_triplet}-gfortran" /usr/local/bin/gfortran \
    && ln -s /usr/local/bin/gcc /usr/local/bin/cc \
    && ln -s /usr/local/bin/g++ /usr/local/bin/c++ \
    && rm -rf /tmp/git-lfs* /var/lib/apt/lists/*

USER 1000:100
# Keep the modern notebook frontends; Classic bundles unpatched JavaScript.
# Use the official PyArrow wheel, which also works under AMD64 emulation.
RUN conda remove --yes --force-remove nbclassic \
    && python -m pip install --no-cache-dir --only-binary=:all: --upgrade "pip==26.3" \
    && python -m pip install --no-cache-dir --only-binary=:all: --no-deps --force-reinstall "pyarrow==${PYARROW_VERSION}" \
    && python -m pip check \
    && conda clean --all --yes \
    && fix-permissions "${CONDA_DIR}" "/home/${NB_USER}"

# Omit upstream test/docs environments; keep active runtime manifests untouched.
RUN python - <<'PYTHON'
from pathlib import Path
import hashlib
import shutil

root = Path("/opt/julia")
active = {p: hashlib.sha256(p.read_bytes()).digest() for p in (root / "environments").glob("*/Manifest.toml")}
for package in (root / "packages").glob("*/*"):
    for name in ("test", "tests", "docs", "doc", "page"):
        target = package / name
        if target.is_dir():
            shutil.rmtree(target)
    if package.parent.name == "HDF5" and (package / "gen").is_dir():
        shutil.rmtree(package / "gen")
    # This package ships a development lockfile, unused when loaded as a dependency.
    if package.parent.name == "LazyJLLWrappers":
        (package / "Manifest.toml").unlink(missing_ok=True)
for julia in Path("/opt").glob("julia-*/share/julia"):
    if (julia / "test").is_dir():
        shutil.rmtree(julia / "test")
    for tests in (julia / "stdlib").glob("*/*/test"):
        shutil.rmtree(tests)
    docs = julia / "base/JuliaSyntax/docs"
    if docs.is_dir():
        shutil.rmtree(docs)
for path, before in active.items():
    assert hashlib.sha256(path.read_bytes()).digest() == before, path
PYTHON
