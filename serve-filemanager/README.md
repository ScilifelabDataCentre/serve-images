# Serve File Manager

The image copies the unmodified official File Browser binary onto a pinned
Alpine release with current package security updates. Update both image tags and
digests in `Dockerfile` when updating, then rebuild, test and scan.

The runtime remains UID/GID 1000:1000, serves `/srv` on port 8080, and delegates
authentication to Serve's gateway. Mount only the intended project storage and
keep this service behind Serve authentication. The web command runner and hooks
are disabled. File upload, editing, downloads and archive downloads remain available.
Database initialization is skipped on restart when the database already exists.

File Browser was archived in September 2026 and receives no security fixes:
https://github.com/filebrowser/filebrowser/blob/master/SECURITY.md
This update reduces existing findings; a maintained replacement is needed for
future application and bundled Go dependency fixes. No patched binary builds or
vulnerability suppressions are used.

Run the image tests from the repository root with `IMAGE_NAME=<built-image>
pytest serve-filemanager/tests`. They require Docker and the packages listed in
`serve-filemanager/tests/requirements.txt`.
