#!/bin/bash
set -euo pipefail

docker build --pull --platform linux/amd64 -t mlflow-server-dev-img ./serve-mlflow-server
IMAGE_NAME=mlflow-server-dev-img bash ./serve-mlflow-server/tests/smoke.sh
