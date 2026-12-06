#!/bin/bash

set -euo pipefail

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$repo_root"

docker build --platform linux/amd64 -t mlflow-dev-img -f ./serve-mlflow/legacy/Dockerfile.test ./serve-mlflow/legacy
python3 -m venv venv
source ./venv/bin/activate
python3 -m pip install --upgrade pip
pip install -r ./serve-mlflow/legacy/tests/requirements.txt
export IMAGE_NAME=mlflow-dev-img
python3 -m pytest ./serve-mlflow/legacy
