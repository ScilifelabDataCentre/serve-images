"""Exercise the upstream framework, optimizer, and model serialization."""

import os

import docker


def test_framework_training_and_save_load():
    client = docker.from_env()
    container = client.containers.run(
        os.environ["IMAGE_NAME"],
        [
            "-c",
            "import tempfile, pathlib, numpy as np, tensorflow as tf\nx=tf.Variable([2.0])\nwith tf.GradientTape() as tape: y=tf.reduce_sum(x*x)\nassert tape.gradient(y,x).numpy()[0]==4.0\nmodel=tf.keras.Sequential([tf.keras.layers.Input((2,)),tf.keras.layers.Dense(1)])\nmodel.compile(optimizer=tf.keras.optimizers.SGD(0.1),loss='mse')\na=np.ones((8,2),dtype=np.float32);b=np.ones((8,1),dtype=np.float32)\nfirst=float(model.test_on_batch(a,b));model.reset_metrics()\nfor i in range(10): model.train_on_batch(a,b)\nmodel.reset_metrics();assert float(model.test_on_batch(a,b))<first\nwith tempfile.TemporaryDirectory() as d:\n path=pathlib.Path(d)/'probe.keras';model.save(path);restored=tf.keras.models.load_model(path);np.testing.assert_allclose(model(a).numpy(),restored(a).numpy())\nprint(tf.__version__)\n",
        ],
        entrypoint="python",
        platform="linux/amd64",
        user="1000:100",
        environment={
            "OMP_NUM_THREADS": "1",
            "TF_NUM_INTRAOP_THREADS": "1",
            "TF_NUM_INTEROP_THREADS": "1",
        },
        network_mode="none",
        cap_drop=["ALL"],
        detach=True,
    )
    try:
        status = container.wait(timeout=360)["StatusCode"]
        assert status == 0, container.logs().decode(errors="replace")
    finally:
        container.remove(force=True, v=True)
        client.close()
