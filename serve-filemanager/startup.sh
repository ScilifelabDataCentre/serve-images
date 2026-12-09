#!/bin/ash
set -eu

if [ ! -f "${FB_DATABASE:-/home/serve/database.db}" ]; then
    /filebrowser --config /.filebrowser.json config init
    /filebrowser --config /.filebrowser.json users add "${FB_USERNAME:?FB_USERNAME is required}" "${FB_PASSWORD:?FB_PASSWORD is required}" --perm.execute=false
fi

# Serve authenticates access at the gateway; keep the web command runner disabled.
/filebrowser --config /.filebrowser.json config set \
    --branding.name "Serve File Manager" \
    --branding.files "/home/serve/branding" \
    --branding.disableExternal \
    --auth.method=noauth \
    --disableExec=true

exec /filebrowser --config /.filebrowser.json "$@"
