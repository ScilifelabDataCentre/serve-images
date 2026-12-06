"""Exercise the upstream framework, optimizer, and model serialization."""

import os

import docker


def test_framework_training_and_save_load():
    client = docker.from_env()
    container = client.containers.run(
        os.environ["IMAGE_NAME"],
        [
            "-c",
            "import io, torch\nx = torch.tensor([2.0], requires_grad=True)\ny = x.square().sum(); y.backward(); assert x.grad.item()==4.0\nmodel=torch.nn.Linear(2,1); optimizer=torch.optim.SGD(model.parameters(),lr=0.1)\na=torch.ones(8,2); target=torch.ones(8,1)\nfirst=torch.nn.functional.mse_loss(model(a),target).item()\nfor i in range(10):\n optimizer.zero_grad(); loss=torch.nn.functional.mse_loss(model(a),target); loss.backward(); optimizer.step()\nassert torch.nn.functional.mse_loss(model(a),target).item()<first\nbuf=io.BytesIO();torch.save(model.state_dict(),buf);buf.seek(0);state=torch.load(buf,weights_only=True);assert 'weight' in state\nprint(torch.__version__)\n",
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
