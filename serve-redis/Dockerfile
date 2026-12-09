FROM redis:7.2.17-bookworm@sha256:8ee762cfc4d740ebe5f1371b108487a129cf5fd68b40156d183fc17f0ae512dc
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
LABEL org.opencontainers.image.source=https://github.com/scilifelabdatacentre/serve-images
# Use the official released Redis binaries and current Debian security packages.
# Upgrade vendor packages to include available security fixes.
# hadolint ignore=DL3005
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get dist-upgrade --yes \
    && rm -rf /var/lib/apt/lists/* \
    && rm -f /usr/local/bin/gosu \
    && groupmod --gid 1001 redis \
    && usermod --uid 1001 --gid 1001 redis \
    && mkdir -p /opt/bitnami/redis/etc /opt/bitnami/redis/mounted-etc /data \
    && chown -R 1001:1001 /opt/bitnami/redis /data \
    && test "$REDIS_VERSION" = 7.2.17
USER 1001:1001
WORKDIR /data
EXPOSE 6379
CMD ["redis-server"]
