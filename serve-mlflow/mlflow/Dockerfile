FROM rockylinux/rockylinux:10@sha256:d24beedc58f79b9e0e9289fedaa4fcbcbe692b1438883a86f177fd7c51053ca8 AS base
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ARG TARGETARCH
ARG PYTHON_SERIES=3.14
LABEL org.opencontainers.image.source=https://github.com/scilifelabdatacentre/serve-images

# Match the production chart's commands and runtime utilities.
# hadolint ignore=DL3041
RUN test "${TARGETARCH}" = amd64 \
    && dnf upgrade --refresh --assumeyes \
    && dnf install --assumeyes --setopt=install_weak_deps=False \
        "python${PYTHON_SERIES}" ca-certificates bash git procps-ng which findutils \
    && dnf clean all

FROM base AS dependencies
ARG PIP_VERSION=26.3
# This stage is discarded; only the installed virtual environment is copied.
# hadolint ignore=DL3041,DL3040
RUN dnf install --assumeyes --setopt=install_weak_deps=False "python${PYTHON_SERIES}-pip" \
    && "python${PYTHON_SERIES}" -m venv /opt/venv \
    && /opt/venv/bin/python -m pip install --no-cache-dir --only-binary=:all: --upgrade "pip==${PIP_VERSION}"
COPY requirements.txt /tmp/requirements.txt
RUN /opt/venv/bin/python -m pip install --no-cache-dir --only-binary=:all: --require-hashes -r /tmp/requirements.txt \
    && /opt/venv/bin/python -m pip check

FROM base AS runtime
COPY --from=dependencies /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:${PATH}" \
    HOME=/tmp \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MLFLOW_AUTH_CONFIG_PATH=/bitnami/mlflow-basic-auth/basic_auth.ini

# The chart copies this default file, renders its secrets, then mounts it here.
RUN groupadd --gid 1001 mlflow \
    && useradd --uid 1001 --gid 1001 --home-dir /app --no-create-home --shell /bin/bash mlflow \
    && mkdir -p /app/mlruns /app/mlartifacts /bitnami/mlflow /bitnami/mlflow-basic-auth \
    && python -c 'import importlib.metadata, shutil; shutil.copyfile(importlib.metadata.distribution("mlflow").locate_file("mlflow/server/auth/basic_auth.ini"), "/bitnami/mlflow-basic-auth/basic_auth.ini")' \
    && chown -R 1001:1001 /app /bitnami
WORKDIR /app
USER 1001:1001
EXPOSE 5000
CMD ["mlflow", "server", "--host=0.0.0.0", "--port=5000", "--app-name=basic-auth"]
