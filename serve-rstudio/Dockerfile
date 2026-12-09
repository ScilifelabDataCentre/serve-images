FROM rockylinux/rockylinux:10@sha256:d24beedc58f79b9e0e9289fedaa4fcbcbe692b1438883a86f177fd7c51053ca8

ARG TARGETARCH
ARG R_VERSION=4.6.2
ARG R_SHA256=12c3dc43e1ac5635ca513a25871b688a60678ad80f59f6898a463477ba80e769
ARG RSTUDIO_VERSION=2026.11.1-204
ARG RSTUDIO_SHA256=fcaca650f9f1e7800da152ef146798fd7f5b35a0f55109b5a1f5dd2028f6227e
ARG BIOCONDUCTOR_VERSION=3.23

SHELL ["/bin/bash", "-o", "pipefail", "-c"]
LABEL org.opencontainers.image.source=https://github.com/scilifelabdatacentre/serve-images
ENV LANG=en_US.UTF-8 LANGUAGE=en_US.UTF-8 LC_ALL=en_US.UTF-8 TZ=Etc/UTC

# Retain the standard compiler toolchain and development headers for R packages.
# hadolint ignore=DL3041
RUN test "${TARGETARCH}" = amd64 \
    && dnf upgrade --refresh --assumeyes \
    && dnf install --assumeyes dnf-plugins-core epel-release \
    && dnf config-manager --set-enabled crb \
    && dnf install --assumeyes \
        ca-certificates curl glibc-langpack-en shadow-utils \
        gcc gcc-c++ gcc-gfortran make glibc-devel kernel-headers \
        clang-devel libcurl-devel openssl-devel libxml2-devel glpk-devel \
        fontconfig-devel freetype-devel harfbuzz-devel fribidi-devel \
        libpng-devel libtiff-devel libjpeg-turbo-devel libpq unixODBC-devel libXt \
        pcre2-devel xz-devel bzip2-devel zlib-devel libicu-devel \
        psmisc procps-ng findutils git \
    && dnf clean all

# Install pinned official R and RStudio binaries; no custom tool builds.
# hadolint ignore=DL3041,SC2016
RUN curl -fsSL --retry 3 "https://cdn.posit.co/r/rhel-10/pkgs/R-${R_VERSION}-1-1.x86_64.rpm" -o /tmp/R.rpm \
    && echo "${R_SHA256}  /tmp/R.rpm" | sha256sum -c - \
    && curl -fsSL --retry 3 "https://download2.rstudio.org/server/rhel9/x86_64/rstudio-server-rhel-${RSTUDIO_VERSION}-x86_64.rpm" -o /tmp/rstudio-server.rpm \
    && echo "${RSTUDIO_SHA256}  /tmp/rstudio-server.rpm" | sha256sum -c - \
    && dnf install --assumeyes /tmp/R.rpm /tmp/rstudio-server.rpm \
    && dnf clean all \
    && rm -f /tmp/R.rpm /tmp/rstudio-server.rpm \
    && ln -s "/opt/R/${R_VERSION}/bin/R" /usr/local/bin/R \
    && ln -s "/opt/R/${R_VERSION}/bin/Rscript" /usr/local/bin/Rscript \
    && ln -s /usr/lib/rstudio-server/bin/quarto/bin/tools/x86_64/pandoc /usr/local/bin/pandoc \
    && printf 'lock-type=advisory\n' > /etc/rstudio/file-locks \
    && printf 'www-frame-origin=same\n' >> /etc/rstudio/rserver.conf \
    && R_HOME="$(/usr/local/bin/R RHOME)" \
    && printf 'TZ=Etc/UTC\n' >> "${R_HOME}/etc/Renviron.site" \
    && printf '%s\n' 'options(repos=c(CRAN="https://packagemanager.posit.co/cran/__linux__/rhel10/latest"))' \
        'options(HTTPUserAgent=sprintf("R/%s R (%s)", getRversion(), paste(getRversion(), R.version$platform, R.version$arch, R.version$os)))' \
        >> "${R_HOME}/etc/Rprofile.site"

# Use released R packages and verify each requested installation.
RUN BIOC_VERSION="${BIOCONDUCTOR_VERSION}" Rscript -e 'install.packages(c("tidyverse", "BiocManager")); stopifnot(requireNamespace("tidyverse", quietly=TRUE), requireNamespace("BiocManager", quietly=TRUE)); BiocManager::install(version=Sys.getenv("BIOC_VERSION"), ask=FALSE, update=FALSE); stopifnot(requireNamespace("BiocVersion", quietly=TRUE), as.character(BiocManager::version()) == Sys.getenv("BIOC_VERSION"))'

# Match Serve's workspace identity and mounted storage paths.
ENV USER=jovyan GROUP=jovyan DISABLE_AUTH=1 HOME=/home/jovyan
RUN groupadd --gid 1000 jovyan \
    && useradd --uid 1000 --gid 1000 --create-home --shell /bin/bash jovyan \
    && mkdir -p /var/run/rstudio-server /var/lib/rstudio-server /var/log/rstudio-server \
    && chown -R 1000:1000 /home/jovyan /etc/rstudio /var/run/rstudio-server /var/lib/rstudio-server /var/log/rstudio-server

WORKDIR /home/jovyan
COPY --chmod=0755 run.sh /etc/run.sh
USER 1000:1000
# Make the default personal library available for unprivileged package installs.
RUN Rscript -e 'lib <- Sys.getenv("R_LIBS_USER"); stopifnot(nzchar(lib)); dir.create(lib, recursive=TRUE, showWarnings=FALSE); stopifnot(file.access(lib, 2) == 0)'
EXPOSE 8787
ENTRYPOINT ["/etc/run.sh"]
