#!/bin/bash

set -o errexit
docker build --pull --platform linux/amd64 -t jupyterlab-minimal-dev-img ./serve-jupyterlab-minimal
python3 -m venv venv
source ./venv/bin/activate
python3 -m pip install --upgrade pip
pip install -r ./serve-jupyterlab-minimal/tests/requirements.txt
export IMAGE_NAME=jupyterlab-minimal-dev-img
python3 -m pytest ./serve-jupyterlab-minimal/tests/
