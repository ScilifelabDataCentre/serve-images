ARG FILEBROWSER_IMAGE=filebrowser/filebrowser:v2.63.23@sha256:a469ea076d4a1b4b1d86a41d130f2f536cd9da996a2b1fb39c0d7635f9d89b9a
ARG ALPINE_IMAGE=alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf
FROM ${FILEBROWSER_IMAGE} AS upstream
FROM ${ALPINE_IMAGE}
LABEL org.opencontainers.image.source=https://github.com/scilifelabdatacentre/serve-images

# Use the official binary without rebuilding or patching it.
COPY --from=upstream /bin/filebrowser /filebrowser
# Install current security updates from the pinned Alpine release.
# hadolint ignore=DL3018
RUN apk upgrade --no-cache \
    && apk add --no-cache ca-certificates mailcap wget zip unzip \
    && addgroup -g 1000 serve \
    && adduser -D -u 1000 -G serve -h /home/serve serve \
    && mkdir -p /srv

COPY filebrowser.json /.filebrowser.json
COPY --chmod=0755 startup.sh /usr/local/bin/startup.sh
COPY --chown=1000:1000 branding/ /home/serve/branding/

USER 1000:1000
WORKDIR /home/serve
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8080/health"]
ENTRYPOINT ["/usr/local/bin/startup.sh"]
