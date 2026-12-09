#!/bin/bash
set -euo pipefail

container=$(docker run -d --platform linux/amd64 --network none \
    --read-only --tmpfs /tmp:uid=1001,gid=1001 --cap-drop ALL \
    --security-opt no-new-privileges --workdir /tmp \
    -e MLFLOW_FLASK_SERVER_SECRET_KEY=isolated-smoke-test \
    -e MLFLOW_AUTH_ADMIN_USERNAME=admin -e MLFLOW_AUTH_ADMIN_PASSWORD=isolated-smoke-test-password \
    "${IMAGE_NAME:?Set IMAGE_NAME}" \
    mlflow server --host=127.0.0.1 --port=5000 --app-name=basic-auth \
    --backend-store-uri=sqlite:////tmp/mlflow.db --default-artifact-root=/tmp/artifacts)
trap 'docker logs "$container"; docker rm -f "$container" >/dev/null' EXIT

docker exec "$container" python -m pip check
docker exec -i "$container" python - <<'PYTHON'
import os
import time

import boto3
import psycopg
import requests
import virtualenv
from prometheus_flask_exporter import PrometheusMetrics

assert os.getuid() == 1001
for attempt in range(90):
    try:
        if requests.get("http://127.0.0.1:5000/health", timeout=2).status_code == 200:
            break
    except requests.RequestException:
        pass
    time.sleep(2)
else:
    raise RuntimeError("MLflow did not become healthy")

url = "http://127.0.0.1:5000/api/2.0/mlflow/experiments/search"
assert requests.post(url, json={"max_results": 1}, timeout=10).status_code == 401
credentials = (os.environ["MLFLOW_AUTH_ADMIN_USERNAME"], os.environ["MLFLOW_AUTH_ADMIN_PASSWORD"])
assert requests.post(url, json={"max_results": 1}, auth=credentials, timeout=10).status_code == 200
print("MLflow startup, authentication and dependencies passed")
PYTHON
