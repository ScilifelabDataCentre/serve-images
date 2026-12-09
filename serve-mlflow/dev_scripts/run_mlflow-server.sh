#!/bin/bash
set -euo pipefail

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$repo_root"

docker build --pull --platform linux/amd64 -t mlflow-server-dev-img ./serve-mlflow/mlflow
IMAGE_NAME=mlflow-server-dev-img bash ./serve-mlflow/mlflow/tests/smoke.sh
