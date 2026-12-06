#!/usr/bin/env bash
set -euo pipefail

docker build --pull --platform linux/amd64 -t mlflow-postgresql-dev ./serve-mlflow-postgresql
POSTGRES_IMAGE=mlflow-postgresql-dev bash ./serve-mlflow-postgresql/tests/smoke.sh
