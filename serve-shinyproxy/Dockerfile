ARG SHINYPROXY_IMAGE=openanalytics/shinyproxy:3.2.5
FROM ${SHINYPROXY_IMAGE}

ENV SHINY_USER=shinyproxy

USER 0
RUN apt-get update \
    && apt-get upgrade --yes --no-install-recommends \
    && rm -rf /var/lib/apt/lists/* \
    && install -d -o "$SHINY_USER" -g 1000 -m 0775 /opt/shinyproxy/config \
    && mv /opt/shinyproxy/application.yml /opt/shinyproxy/config/ \
    && chown "$SHINY_USER":1000 /opt/shinyproxy \
    && chmod g+w /opt/shinyproxy

WORKDIR /opt/shinyproxy
# Preserve the upstream identity; the config directory also supports Serve's UID/GID 1000.
USER 1001:1001

CMD ["java", "-Dsun.net.inetaddr.ttl=5", "-XX:MaxRAMPercentage=50.0", "-XX:MinRAMPercentage=20.0", "-XX:+ExitOnOutOfMemoryError", "-jar", "/opt/shinyproxy/shinyproxy.jar", "--spring.jmx.enabled=false", "--spring.config.location=/opt/shinyproxy/config/application.yml"]
