FROM postgres:17.12-bookworm@sha256:1eff563f6c868b9b433566e9f3cf6e5c79fbd3b95bf70ec7277d376cdbfc50d7
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ARG TARGETARCH
ARG POSTGRES_VERSION=17.12
ARG PGAUDIT_VERSION=17.2
LABEL org.opencontainers.image.source=https://github.com/scilifelabdatacentre/serve-images

# Use released Debian/PGDG packages and retain their vulnerability metadata.
# hadolint ignore=DL3008,DL3009,DL3015
RUN test "${TARGETARCH}" = amd64 \
    && apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get dist-upgrade --yes \
    && DEBIAN_FRONTEND=noninteractive apt-get install --yes --no-install-recommends \
        "postgresql-17=${POSTGRES_VERSION}-1.pgdg12+1" \
        "postgresql-17-pgaudit=${PGAUDIT_VERSION}-1.pgdg12+1" \
        systemd-standalone-sysusers systemd-standalone-tmpfiles ca-certificates \
    && apt-mark manual ca-certificates locales postgresql-17 postgresql-17-pgaudit xz-utils zstd \
    && apt-get purge --yes --auto-remove gnupg less libnss-wrapper mount \
    && rm -f /usr/local/bin/gosu \
    && rm -rf /var/lib/apt/lists/* /run/postgresql \
    && ln -s /tmp /run/postgresql \
    && groupmod --gid 1001 postgres \
    && usermod --uid 1001 --gid 1001 postgres \
    && mkdir -p /bitnami/postgresql /opt/bitnami/postgresql/conf /opt/bitnami/postgresql/tmp \
    && chown -R 1001:1001 /bitnami/postgresql /opt/bitnami/postgresql \
    && test "$(postgres --version | awk '{print $3}')" = "${POSTGRES_VERSION}" \
    && grep --fixed-strings "default_version = '${PGAUDIT_VERSION}'" /usr/share/postgresql/17/extension/pgaudit.control

# The official image already supplies the unchanged initialization helpers.
COPY --chmod=755 serve-entrypoint.sh /usr/local/bin/serve-postgresql-entrypoint.sh
ENV PG_MAJOR=17 \
    PGDATA=/bitnami/postgresql/data \
    PGHOST=/tmp \
    LANG=en_US.utf8 \
    HOME=/tmp
WORKDIR /tmp
USER 1001:1001
EXPOSE 5432
STOPSIGNAL SIGINT
ENTRYPOINT ["/usr/local/bin/serve-postgresql-entrypoint.sh"]
CMD ["postgres"]
