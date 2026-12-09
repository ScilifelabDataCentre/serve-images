ARG JUPYTER_IMAGE=quay.io/jupyter/tensorflow-notebook@sha256:b88be8ee4152f72cbf8a532b0b165d61c4146c908347f692e7e213b91d8840a3
FROM ${JUPYTER_IMAGE}
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ARG TARGETARCH
ARG GIT_LFS_VERSION=3.8.1
ARG CONDA_COMPILER_VERSION=16.2.0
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
# Use released Conda compilers, as in the data-science image.
RUN case "$TARGETARCH" in \
        amd64) compiler_platform=linux-64 ;; \
        arm64) compiler_platform=linux-aarch64 ;; \
        *) exit 1 ;; \
    esac \
    && mamba install --yes --freeze-installed \
        "gcc_${compiler_platform}=${CONDA_COMPILER_VERSION}" \
        "gxx_${compiler_platform}=${CONDA_COMPILER_VERSION}" \
        "gfortran_${compiler_platform}=${CONDA_COMPILER_VERSION}" \
    && conda clean --all --yes

USER 0
# Remove Ubuntu's duplicate compiler stack and kernel headers.
# hadolint ignore=DL3008
RUN apt-get update --error-on=any \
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
    && rm -rf /var/lib/apt/lists/*

USER 1000:100
# Keep the modern notebook frontends; Classic bundles unpatched JavaScript.
RUN conda remove --yes --force-remove nbclassic \
    && python -m pip install --no-cache-dir --only-binary=:all: --upgrade "pip==26.3" "setuptools>=78.1.1" \
    && python -m pip install --no-cache-dir --only-binary=:all: -r /tmp/requirements.txt \
    && python -m pip install --no-cache-dir --only-binary=:all: --no-deps --force-reinstall "pyarrow==26.0.1" \
    && python -m pip check \
    && conda clean --all --yes \
    && fix-permissions "${CONDA_DIR}" "/home/${NB_USER}"
