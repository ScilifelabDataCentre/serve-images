ARG JUPYTER_IMAGE=quay.io/jupyter/minimal-notebook:2026-11-23@sha256:b97cc9adde649c3b7b8209f4aa17996b7ec0df8b5424f22aae50ce1329d900c8
FROM ${JUPYTER_IMAGE}
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ARG TARGETARCH
ARG GIT_LFS_VERSION=3.8.1
LABEL org.opencontainers.image.source=https://github.com/scilifelabdatacentre/serve-images

WORKDIR /home/jovyan

COPY requirements.txt /tmp/requirements.txt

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
    && rm -rf /tmp/git-lfs* /var/lib/apt/lists/*

USER 1000:100
# Keep the modern notebook frontends; Classic bundles unpatched JavaScript.
RUN conda remove --yes --force-remove nbclassic \
    && python -m pip install --no-cache-dir --only-binary=:all: --upgrade "pip==26.3" \
    && python -m pip install --no-cache-dir --only-binary=:all: --upgrade --upgrade-strategy eager -r /tmp/requirements.txt \
    && python -m pip check \
    && conda clean --all --yes \
    && fix-permissions "${CONDA_DIR}" "/home/${NB_USER}"
