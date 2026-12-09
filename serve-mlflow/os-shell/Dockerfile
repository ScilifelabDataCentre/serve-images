# Copyright Broadcom, Inc. All Rights Reserved.
# SPDX-License-Identifier: APACHE-2.0

FROM debian:trixie-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0

ARG DOWNLOADS_URL="https://downloads.bitnami.com/files/stacksmith"
ARG TARGETARCH

LABEL org.opencontainers.image.base.name="docker.io/library/debian:trixie-slim" \
      org.opencontainers.image.created="2026-11-30T22:13:27Z" \
      org.opencontainers.image.description="Application packaged by Broadcom, Inc." \
      org.opencontainers.image.documentation="https://github.com/bitnami/containers/tree/main/bitnami/os-shell/README.md" \
      org.opencontainers.image.source="https://github.com/scilifelabdatacentre/serve-images" \
      org.opencontainers.image.title="os-shell" \
      org.opencontainers.image.vendor="Broadcom, Inc." \
      org.opencontainers.image.version="12"

ENV HOME="/" \
    OS_ARCH="${TARGETARCH:-amd64}" \
    OS_FLAVOUR="debian-13" \
    OS_NAME="linux"

COPY LICENSE.upstream.md /opt/bitnami/licenses/licenses.txt
COPY checksums.sha256 /tmp/bitnami-checksums.sha256
SHELL ["/bin/bash", "-o", "errexit", "-o", "nounset", "-o", "pipefail", "-c"]
# Install required system packages and dependencies
# hadolint ignore=DL3008
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install --yes --no-install-recommends ca-certificates curl jq procps \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*
# Keep the download cache local to this RUN.
# hadolint ignore=DL3003
RUN --mount=type=secret,id=downloads_url \
    if [ -f /run/secrets/downloads_url ]; then DOWNLOADS_URL=$(cat /run/secrets/downloads_url); fi ; \
    mkdir -p /tmp/bitnami/pkg/cache/ ; cd /tmp/bitnami/pkg/cache/ || exit 1 ; \
    COMPONENTS=( \
      "yq-4.54.3-1-linux-${OS_ARCH}-debian-12" \
      "wait-for-port-1.0.11-6-linux-${OS_ARCH}-debian-12" \
      "render-template-1.0.10-7-linux-${OS_ARCH}-debian-12" \
      "ini-file-1.4.10-8-linux-${OS_ARCH}-debian-12" \
      "scuttle-1.1.18-1-linux-${OS_ARCH}-debian-12" \
    ) ; \
    for COMPONENT in "${COMPONENTS[@]}"; do \
      if [ ! -f "${COMPONENT}.tar.gz" ]; then \
        curl -SsLf "${DOWNLOADS_URL}/${COMPONENT}.tar.gz" -O ; \
      fi ; \
      awk -v archive="${COMPONENT}.tar.gz" '$2 == archive' /tmp/bitnami-checksums.sha256 | sha256sum --check - ; \
      tar -zxf "${COMPONENT}.tar.gz" -C /opt/bitnami --strip-components=2 --no-same-owner ; \
      rm -rf "${COMPONENT}".tar.gz ; \
    done ; \
    rm -f /tmp/bitnami-checksums.sha256 ;
RUN apt-get update && apt-get upgrade -y && \
    apt-get clean && rm -rf /var/lib/apt/lists /var/cache/apt/archives
RUN useradd -r -u 1001 -g root os-shell
RUN find / -perm /6000 -type f -exec chmod a-s {} \; || true

ENV APP_VERSION="12" \
    BITNAMI_APP_NAME="os-shell" \
    IMAGE_REVISION="86" \
    PATH="/opt/bitnami/common/bin:$PATH"

USER 1001
