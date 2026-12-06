FROM bitnamilegacy/postgresql:15.6.0-debian-12-r15@sha256:8e610a4ad1fd8ceee99117d49da540031edfc549de98341ea2b092dd85caac57
USER root
# Upgrade vendor packages to include available security fixes.
# hadolint ignore=DL3005
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get dist-upgrade --yes \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*
USER 1001
