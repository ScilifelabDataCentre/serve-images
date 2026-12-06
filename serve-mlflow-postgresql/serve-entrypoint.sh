#!/usr/bin/env bash
set -Eeuo pipefail

if [[ "${1:-}" == -* ]]; then set -- postgres "$@"; fi
if [[ "${1:-}" != postgres ]]; then exec "$@"; fi
for option in "$@"; do
    case "$option" in --help|-\?|--version|-V) exec "$@" ;; esac
done

fail() { printf 'Serve PostgreSQL: %s\n' "$*" >&2; exit 1; }
[[ "$(id -u)" == 1001 ]] || fail 'Start as UID 1001 with the chart filesystem permissions.'
[[ "${POSTGRESQL_ENABLE_TLS:-no}" == no ]] || fail 'This image targets the current non-TLS chart configuration.'
[[ "${POSTGRESQL_ENABLE_LDAP:-no}" == no ]] || fail 'LDAP is not configured in this image.'
[[ -z "${POSTGRESQL_REPLICATION_MODE:-}" ]] || fail 'Only the current standalone chart configuration is supported.'

# Resolve the existing chart's password-file variables without logging their values.
read_setting() {
    local variable="$1" fallback="${2:-}" file_variable="${1}_FILE"
    [[ -z "${!variable:-}" || -z "${!file_variable:-}" ]] || fail "Set only $variable or $file_variable."
    if [[ -n "${!file_variable:-}" ]]; then
        [[ -r "${!file_variable}" ]] || fail "Cannot read $file_variable."
        printf '%s' "$(< "${!file_variable}")"
    else
        printf '%s' "${!variable:-$fallback}"
    fi
}
application_user="${POSTGRES_USER:-${POSTGRESQL_USERNAME:-bn_mlflow}}"
application_database="${POSTGRES_DATABASE:-${POSTGRESQL_DATABASE:-bitnami_mlflow}}"
application_password="$(read_setting POSTGRES_PASSWORD "$(read_setting POSTGRESQL_PASSWORD)")"
admin_password="$(read_setting POSTGRES_POSTGRES_PASSWORD "$(read_setting POSTGRESQL_POSTGRES_PASSWORD)")"
[[ -n "$application_password" && -n "$admin_password" ]] || fail 'Both application and postgres passwords are required.'
[[ "$application_user" != postgres ]] || fail 'The application must use its own non-superuser role.'
export POSTGRES_POSTGRES_PASSWORD="$admin_password"
export POSTGRES_USER=postgres POSTGRES_DB=postgres POSTGRES_PASSWORD="$admin_password"
unset POSTGRES_PASSWORD_FILE POSTGRES_USER_FILE POSTGRES_DB_FILE
export PGDATA="${PGDATA:-/bitnami/postgresql/data}" PGHOST=/tmp PGPORT="${POSTGRESQL_PORT_NUMBER:-5432}"
volume_directory="${POSTGRESQL_VOLUME_DIR:-/bitnami/postgresql}"
configuration_directory=/opt/bitnami/postgresql/conf
runtime_directory=/opt/bitnami/postgresql/tmp
progress_file="$volume_directory/.serve-initializing"
[[ ! -e "$progress_file" ]] || fail 'An earlier initialization failed; restore/recreate the test or new volume before retrying.'
if [[ -f "$PGDATA/PG_VERSION" ]]; then
    [[ "$(< "$PGDATA/PG_VERSION")" == 17 ]] || fail 'Refusing a data directory from a different PostgreSQL major version.'
fi
mkdir -p "$configuration_directory" "$runtime_directory"

# Configuration is generated in the same writable emptyDir used by the chart.
# It is separate from the persistent database and never resets existing passwords.
cat > "$configuration_directory/pg_hba.conf" <<'HBA'
local all all scram-sha-256
host all all 0.0.0.0/0 scram-sha-256
host all all ::/0 scram-sha-256
HBA
cp /usr/share/postgresql/17/postgresql.conf.sample "$configuration_directory/postgresql.conf"
arguments=("${@:2}" -c "config_file=$configuration_directory/postgresql.conf"
    -c "hba_file=$configuration_directory/pg_hba.conf"
    -c "data_directory=$PGDATA" -c "port=$PGPORT" -c 'listen_addresses=*'
    -c 'unix_socket_directories=/tmp' -c "external_pid_file=$runtime_directory/postgresql.pid"
    -c 'password_encryption=scram-sha-256' -c 'logging_collector=off'
    -c "shared_preload_libraries=${POSTGRESQL_SHARED_PRELOAD_LIBRARIES:-pgaudit}"
    -c "log_hostname=${POSTGRESQL_LOG_HOSTNAME:-false}"
    -c "log_connections=${POSTGRESQL_LOG_CONNECTIONS:-false}"
    -c "log_disconnections=${POSTGRESQL_LOG_DISCONNECTIONS:-false}"
    -c "client_min_messages=${POSTGRESQL_CLIENT_MIN_MESSAGES:-error}"
    -c "pgaudit.log_catalog=${POSTGRESQL_PGAUDIT_LOG_CATALOG:-off}")

# Reuse the official image's unmodified initialization and script-processing helpers.
# shellcheck source=/dev/null
source /usr/local/bin/docker-entrypoint.sh
docker_setup_env
docker_create_db_directories
if [[ -z "$DATABASE_ALREADY_EXISTS" ]]; then
    touch "$progress_file"
    docker_verify_minimum_env
    export POSTGRES_INITDB_ARGS="${POSTGRESQL_INITDB_ARGS:-${POSTGRES_INITDB_ARGS:-}} --auth-local=scram-sha-256 --auth-host=scram-sha-256"
    docker_init_database_dir
    export PGPASSWORD="$admin_password"
    trap 'docker_temp_server_stop || true' EXIT
    docker_temp_server_start postgres "${arguments[@]}"
    docker_setup_db
    export SERVE_PG_APP_PASSWORD="$application_password"
    docker_process_sql --set=serve_user="$application_user" \
        --set=serve_database="$application_database" <<'SQL'
\getenv serve_password SERVE_PG_APP_PASSWORD
CREATE ROLE :"serve_user" LOGIN NOSUPERUSER CREATEDB NOCREATEROLE NOREPLICATION PASSWORD :'serve_password';
CREATE DATABASE :"serve_database" OWNER :"serve_user";
SQL
    unset SERVE_PG_APP_PASSWORD
    docker_process_init_files /docker-entrypoint-initdb.d/*
    docker_temp_server_stop
    trap - EXIT
    rm "$progress_file"
fi
# Inspect locally before accepting application traffic on a reused volume.
export PGPASSWORD="$admin_password"
trap 'docker_temp_server_stop || true' EXIT
docker_temp_server_start postgres "${arguments[@]}"
mismatches="$(psql -XAt -U postgres -d postgres -v ON_ERROR_STOP=1 -c \
    'SELECT datname FROM pg_database WHERE datallowconn AND datcollversion IS DISTINCT FROM pg_database_collation_actual_version(oid)')"
[[ -z "$mismatches" ]] || fail 'Database collation changed. Back up and reindex the affected databases before restarting.'
databases="$(psql -XAt -U postgres -d postgres -v ON_ERROR_STOP=1 -c 'SELECT datname FROM pg_database WHERE datallowconn')"
while IFS= read -r database; do
    mismatches="$(psql -XAt -U postgres -d "$database" -v ON_ERROR_STOP=1 -c \
        'SELECT count(*) FROM pg_collation WHERE collversion IS NOT NULL AND collversion IS DISTINCT FROM pg_collation_actual_version(oid)')"
    [[ "$mismatches" == 0 ]] || fail 'A collation library changed. Back up and reindex the affected databases before restarting.'
done <<< "$databases"
docker_temp_server_stop
trap - EXIT
unset POSTGRES_PASSWORD POSTGRES_POSTGRES_PASSWORD PGPASSWORD application_password admin_password
# Keep the probe marker in the chart's writable runtime directory.
touch "$runtime_directory/.initialized"
exec postgres "${arguments[@]}"
