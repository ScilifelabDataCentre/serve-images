FROM bitnamilegacy/postgresql:17.5.0-debian-12-r12@sha256:957db4fc8ba3045ce29f4a7163b7bddcabbd5cf896eb5d2cc8777cb13236b0f2
USER root
# Upgrade vendor packages to include available security fixes.
# hadolint ignore=DL3005
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get dist-upgrade --yes \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*
USER 1001
