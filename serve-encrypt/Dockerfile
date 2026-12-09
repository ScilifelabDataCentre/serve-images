ARG DEBIAN_IMAGE=debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e
FROM ${DEBIAN_IMAGE}
LABEL org.opencontainers.image.source=https://github.com/scilifelabdatacentre/serve-images
ENV GNUPGHOME=/home/pguser/.gnupg

# Keep the existing Debian tools and PostgreSQL client major; take security updates.
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get upgrade --yes --no-install-recommends \
    && apt-get install --yes --no-install-recommends ca-certificates gnupg2 curl postgresql-client-15 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 1000 pguser \
    && useradd --create-home --uid 1000 --gid pguser pguser

WORKDIR /home/pguser
COPY --chown=1000:1000 --chmod=0600 gpg-public-key /home/pguser/gpg-public-key
USER pguser
RUN install -d -m 0700 "$GNUPGHOME" \
    && gpg --batch --import /home/pguser/gpg-public-key
