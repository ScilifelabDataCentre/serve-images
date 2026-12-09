#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$repo_root"

docker build --pull --platform linux/amd64 -t mlflow-postgresql-dev ./serve-mlflow/postgresql
POSTGRES_IMAGE=mlflow-postgresql-dev bash ./serve-mlflow/postgresql/tests/smoke.sh
