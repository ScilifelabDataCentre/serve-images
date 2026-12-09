#!/bin/bash
set -euo pipefail

# Serve provides authentication at the gateway; RStudio runs as the workspace user.
exec /usr/lib/rstudio-server/bin/rserver \
  --server-daemonize=0 \
  --server-working-dir="${HOME}" \
  --server-user="${USER}" \
  --www-address=0.0.0.0 \
  --www-port=8787 \
  --auth-none="${DISABLE_AUTH}" \
  --rsession-which-r="$(command -v R)" \
  "$@"
