# JupyterLab minimal

The image pins the official Jupyter minimal-notebook release and digest, applies
Ubuntu updates, and installs the checksum-verified official Git LFS release.
Update `JUPYTER_IMAGE`, `GIT_LFS_VERSION`, and the pip version in both Dockerfiles
when upgrading; rebuild, run the API tests, and rescan.

JupyterLab 4 and Notebook 7 are included. Legacy Notebook Classic is removed
because it bundles unpatched JavaScript. The runtime remains UID 1000 / GID 100.
Python 3.13 is included; user-installed packages must support that version.

From the repository root, build and run the production-image tests with
`./dev_scripts/run_jupyterlab-minimal.sh`. Tests cover both frontends,
authentication, notebook upload and execution, Git LFS, and a URL prefix.
