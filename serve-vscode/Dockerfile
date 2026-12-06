FROM ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ARG TARGETARCH
LABEL org.opencontainers.image.source=https://github.com/scilifelabdatacentre/serve-images
# Upgrade vendor packages to include available security fixes.
# hadolint ignore=DL3005
RUN test "$TARGETARCH" = amd64 \
    && apt-get update && DEBIAN_FRONTEND=noninteractive apt-get dist-upgrade --yes \
    && DEBIAN_FRONTEND=noninteractive apt-get install --yes --no-install-recommends ca-certificates curl git python3 python3-pip python3-venv libatomic1 \
    && rm -rf /var/lib/apt/lists/*
# Install the published release binaries with their upstream checksums.
RUN curl -fsSL https://github.com/coder/code-server/releases/download/v4.146.0/code-server_4.146.0_amd64.deb -o /tmp/code-server.deb \
    && echo 'e4825ae7afb441dfa63a4f579c121569de7c7958d2f35c3d18d803c8a3c7018f  /tmp/code-server.deb' | sha256sum --check \
    && dpkg -i /tmp/code-server.deb && rm /tmp/code-server.deb \
    && curl -fsSL https://github.com/git-lfs/git-lfs/releases/download/v3.8.1/git-lfs-linux-amd64-v3.8.1.tar.gz -o /tmp/git-lfs.tar.gz \
    && echo 'e72cf723a4a660438862282e8aecf3885fc8123e88bfcad534cf6b941a354b75  /tmp/git-lfs.tar.gz' | sha256sum --check \
    && tar -xzf /tmp/git-lfs.tar.gz -C /tmp && install /tmp/git-lfs-3.8.1/git-lfs /usr/local/bin/git-lfs \
    && rm -rf /tmp/git-lfs* \
    && useradd --uid 1001 --gid 1000 --create-home serve \
    && chmod 770 /home/serve && printf 'umask 007\n' > /etc/profile.d/custom_umask.sh
USER 1001:1000
WORKDIR /home/serve
SHELL ["/bin/bash", "-l", "-o", "pipefail", "-c"]
RUN python3 -m venv .venv \
    && .venv/bin/python -m pip install --no-cache-dir --only-binary=:all: pip==26.3 jupyterlab notebook ipykernel \
    && .venv/bin/python -m pip check
RUN curl -fsSL 'https://open-vsx.org/api/ms-python/python/linux-x64/2026.10.0/file/ms-python.python-2026.10.0@linux-x64.vsix' -o /tmp/python.vsix \
    && echo '4a05e50fee8d6c613a4a17f3ee1c9c0e318f0d9bcfa636dbe079d9c8e1506e05  /tmp/python.vsix' | sha256sum --check \
    && code-server --install-extension /tmp/python.vsix && rm /tmp/python.vsix
RUN curl -fsSL 'https://open-vsx.org/api/ms-toolsai/jupyter/2025.9.1/file/ms-toolsai.jupyter-2025.9.1.vsix' -o /tmp/jupyter.vsix \
    && echo '110660656944c4ab0ff687db488c2e8c59c67ec121dcf09bcaa54b6edd9ce71f  /tmp/jupyter.vsix' | sha256sum --check \
    && code-server --install-extension /tmp/jupyter.vsix && rm /tmp/jupyter.vsix
ENV PATH="/home/serve/.venv/bin:${PATH}"
RUN mkdir -p /home/serve/.local/share/code-server/User \
    && printf '%s\n' '{"python.defaultInterpreterPath":"/home/serve/.venv/bin/python3"}' > /home/serve/.local/share/code-server/User/settings.json
CMD ["/bin/bash", "-l", "-c", "umask 007 && /usr/bin/code-server --auth=none --bind-addr=0.0.0.0:1234 /home/serve/"]
