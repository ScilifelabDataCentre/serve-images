"""Check current notebook clients against Serve's deployed service versions."""

import os
import uuid

import docker
import pytest

MLFLOW_SERVER_IMAGE = "ghcr.io/mlflow/mlflow:v3.1.1"
MINIO_SERVER_IMAGE = "docker.io/bitnamilegacy/minio:2025.6.13-debian-12-r0"


@pytest.fixture(scope="module")
def services():
    client = docker.from_env()
    network = client.networks.create(
        "serve-jupyter-test-" + uuid.uuid4().hex, internal=True
    )
    servers = []
    image = os.environ["IMAGE_NAME"]
    platform = os.environ.get("IMAGE_PLATFORM", "linux/amd64")
    architecture = client.info()["Architecture"]
    native_arch = {"aarch64": "arm64", "x86_64": "amd64"}.get(
        architecture, architecture
    )
    service_platform = os.environ.get("SERVICE_PLATFORM", "linux/" + native_arch)
    access_key = "serve-test"
    secret_key = uuid.uuid4().hex
    try:
        storage = client.containers.run(
            MINIO_SERVER_IMAGE,
            platform=service_platform,
            name="serve-minio-" + uuid.uuid4().hex,
            network=network.name,
            environment={
                "MINIO_ROOT_USER": access_key,
                "MINIO_ROOT_PASSWORD": secret_key,
            },
            detach=True,
        )
        servers.append(storage)
        tracking = client.containers.run(
            MLFLOW_SERVER_IMAGE,
            platform=service_platform,
            name="serve-mlflow-" + uuid.uuid4().hex,
            network=network.name,
            entrypoint="mlflow",
            command=[
                "server",
                "--host",
                "0.0.0.0",
                "--port",
                "5000",
                "--backend-store-uri",
                "sqlite:////tmp/mlflow.db",
                "--default-artifact-root",
                "s3://serve-security-artifacts/tracking",
            ],
            environment={
                "AWS_ACCESS_KEY_ID": access_key,
                "AWS_SECRET_ACCESS_KEY": secret_key,
                "MLFLOW_S3_ENDPOINT_URL": f"http://{storage.name}:9000",
            },
            detach=True,
        )
        servers.append(tracking)
        environment = {
            "AWS_ACCESS_KEY_ID": access_key,
            "AWS_SECRET_ACCESS_KEY": secret_key,
            "AWS_DEFAULT_REGION": "us-east-1",
            "AWS_EC2_METADATA_DISABLED": "true",
            "MLFLOW_S3_ENDPOINT_URL": f"http://{storage.name}:9000",
            "MLFLOW_TRACKING_URI": f"http://{tracking.name}:5000",
            "MLFLOW_ENABLE_ASYNC_LOGGING": "false",
        }

        def run(code):
            instance = client.containers.run(
                image,
                platform=platform,
                entrypoint="python",
                command=["-c", code],
                network=network.name,
                environment=environment,
                user="1000:100",
                cap_drop=["ALL"],
                security_opt=["no-new-privileges:true"],
                detach=True,
            )
            try:
                status = instance.wait(timeout=240)["StatusCode"]
                output = instance.logs().decode(errors="replace")
                assert status == 0, output
                return output
            finally:
                instance.remove(force=True, v=True)

        run(
            """
import os, time, requests
urls=[os.environ['MLFLOW_S3_ENDPOINT_URL']+'/minio/health/ready', os.environ['MLFLOW_TRACKING_URI']+'/health']
for url in urls:
    deadline=time.monotonic()+180
    while time.monotonic()<deadline:
        try:
            if requests.get(url,timeout=3).status_code==200: break
        except requests.RequestException: pass
        time.sleep(1)
    else: raise RuntimeError('Service readiness timed out: '+url)
"""
        )
        yield run
    finally:
        for server in reversed(servers):
            server.remove(force=True, v=True)
        network.remove()
        client.close()


def test_s3_clients_and_mlflow_against_deployed_versions(services):
    output = services(
        """
import io, os, pathlib, tempfile, uuid
import boto3, mlflow, minio, requests
from botocore.client import Config
from sklearn.linear_model import LinearRegression
from urllib.parse import urlparse
assert requests.get(os.environ['MLFLOW_TRACKING_URI']+'/version',timeout=10).text.strip()=='3.1.1'
endpoint=os.environ['MLFLOW_S3_ENDPOINT_URL']
s3=boto3.client('s3',endpoint_url=endpoint,config=Config(signature_version='s3v4',s3={'addressing_style':'path'}))
bucket='serve-security-artifacts'
s3.create_bucket(Bucket=bucket)
s3.put_object(Bucket=bucket,Key='boto-probe.txt',Body=b'boto3 round trip')
assert s3.get_object(Bucket=bucket,Key='boto-probe.txt')['Body'].read()==b'boto3 round trip'
store=minio.Minio(urlparse(endpoint).netloc,access_key=os.environ['AWS_ACCESS_KEY_ID'],secret_key=os.environ['AWS_SECRET_ACCESS_KEY'],secure=False)
store.put_object(bucket,'minio-probe.txt',io.BytesIO(b'minio round trip'),len(b'minio round trip'))
response=store.get_object(bucket,'minio-probe.txt')
try: assert response.read()==b'minio round trip'
finally: response.close(); response.release_conn()
experiment=mlflow.create_experiment('serve-smoke-'+uuid.uuid4().hex,artifact_location='s3://'+bucket+'/tracking')
with tempfile.TemporaryDirectory() as work:
    artifact=pathlib.Path(work)/'probe.txt'; artifact.write_text('artifact round trip')
    with mlflow.start_run(experiment_id=experiment) as run:
        mlflow.log_param('probe','ok'); mlflow.log_metric('score',0.75)
        mlflow.log_artifact(str(artifact))
        model=LinearRegression().fit([[0.0],[1.0]], [0.0,2.0])
        info=mlflow.sklearn.log_model(model,artifact_path='model')
        run_id=run.info.run_id
    saved=mlflow.MlflowClient().get_run(run_id)
    assert saved.data.params['probe']=='ok' and saved.data.metrics['score']==0.75
    downloaded=mlflow.MlflowClient().download_artifacts(run_id,'probe.txt',work)
    assert pathlib.Path(downloaded).read_text()=='artifact round trip'
    restored=mlflow.sklearn.load_model(info.model_uri)
    assert abs(restored.predict([[2.0]])[0]-4.0)<1e-6
print('BOTO3_MINIO_MLFLOW_ROUND_TRIPS_PASSED')
"""
    )
    assert "BOTO3_MINIO_MLFLOW_ROUND_TRIPS_PASSED" in output
