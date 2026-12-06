#!/bin/bash
set -euo pipefail

volume=$(docker volume create)
container=
trap 'if [[ -n "$container" ]]; then docker logs "$container"; docker rm -f "$container" >/dev/null; fi; docker volume rm "$volume" >/dev/null' EXIT
container=$(docker run -d --platform linux/amd64 --network none \
    --read-only --cap-drop ALL --security-opt no-new-privileges \
    --tmpfs /tmp:uid=1001,gid=1001 \
    --tmpfs /opt/bitnami/postgresql/conf:uid=1001,gid=1001 \
    --tmpfs /opt/bitnami/postgresql/tmp:uid=1001,gid=1001 \
    --mount "type=volume,source=$volume,target=/bitnami/postgresql" \
    -e POSTGRESQL_USERNAME=bn_mlflow -e POSTGRESQL_DATABASE=bitnami_mlflow \
    -e POSTGRESQL_PASSWORD=isolated-app-password \
    -e POSTGRESQL_POSTGRES_PASSWORD=isolated-admin-password \
    "${POSTGRES_IMAGE:?Set POSTGRES_IMAGE}")

sql() {
    docker exec -e PGPASSWORD=isolated-app-password "$container" \
        psql -XAt -h 127.0.0.1 -U bn_mlflow -d bitnami_mlflow -v ON_ERROR_STOP=1 -c "$1"
}
ready() {
    for attempt in {1..90}; do
        if sql 'SELECT 1' >/dev/null 2>&1; then return; fi
        sleep 2
    done
    echo 'PostgreSQL did not become ready' >&2
    return 1
}
ready
[[ "$(sql 'SHOW server_version_num')" == 170012 ]]
[[ "$(docker exec -e PGPASSWORD=isolated-admin-password "$container" \
    psql -XAt -h 127.0.0.1 -U postgres -d postgres -v ON_ERROR_STOP=1 \
    -c 'SHOW shared_preload_libraries')" == pgaudit ]]
[[ "$(sql 'SELECT rolsuper FROM pg_roles WHERE rolname=current_user')" == f ]]
if docker exec -e PGPASSWORD=wrong-password "$container" \
    psql -XAt -h 127.0.0.1 -U bn_mlflow -d bitnami_mlflow -c 'SELECT 1' >/dev/null 2>&1; then
    echo 'PostgreSQL accepted an incorrect password' >&2
    exit 1
fi
sql "CREATE TABLE serve_smoke(value text); INSERT INTO serve_smoke VALUES ('preserved')"
docker restart "$container" >/dev/null
ready
[[ "$(sql 'SELECT value FROM serve_smoke')" == preserved ]]
echo 'PostgreSQL startup, authentication and persistent data passed'
