FROM bitnamilegacy/rabbitmq:3.13.1-debian-12-r0@sha256:8349abcac1b655162c520b5c46d699cd3c721508ae6c2dc3183a3c63a9491b30
USER root
# Upgrade vendor packages to include available security fixes.
# hadolint ignore=DL3005
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get dist-upgrade --yes \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*
USER 1001
