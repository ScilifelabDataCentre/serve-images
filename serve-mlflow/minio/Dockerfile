FROM bitnamilegacy/minio:2025.6.13-debian-12-r0@sha256:ad73a3686271f3082b2cc28e3783b2d499193c3887d863f66cfb0f0256b6fd5d
ARG TARGETARCH
ARG DOWNLOADS_URL="https://downloads.bitnami.com/files/stacksmith"
USER root
SHELL ["/bin/bash", "-o", "errexit", "-o", "nounset", "-o", "pipefail", "-c"]
LABEL org.opencontainers.image.source=https://github.com/scilifelabdatacentre/serve-images
# Refresh vendor packages to include Debian security fixes.
# hadolint ignore=DL3005
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get dist-upgrade --yes \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*
# Keep the released binaries while inheriting Bitnami's startup scripts.
# Checksums are pinned in the repository, not fetched from the download host.
COPY checksums.sha256 /tmp/minio-checksums.sha256
# hadolint ignore=DL3003
RUN --mount=type=secret,id=downloads_url \
    if [ -f /run/secrets/downloads_url ]; then DOWNLOADS_URL=$(cat /run/secrets/downloads_url); fi; \
    mkdir -p /tmp/minio-packages; cd /tmp/minio-packages || exit 1; \
    for component in \
        "minio-client-2025.8.13-9-linux-${TARGETARCH:-amd64}-debian-12" \
        "minio-2025.10.15-7-linux-${TARGETARCH:-amd64}-debian-12"; do \
        curl -fsSL "${DOWNLOADS_URL}/${component}.tar.gz" -O; \
        awk -v archive="${component}.tar.gz" '$2 == archive' /tmp/minio-checksums.sha256 | sha256sum --check -; \
        tar -xzf "${component}.tar.gz" -C /opt/bitnami --strip-components=2 --no-same-owner; \
    done; \
    rm -rf /tmp/minio-packages /tmp/minio-checksums.sha256
# The previous MinIO image omits these terminal utilities, marked essential by Debian.
RUN apt-get purge --yes --allow-remove-essential ncurses-bin
ENV APP_VERSION=2025.10.15
LABEL org.opencontainers.image.version=2025.10.15
USER 1001
