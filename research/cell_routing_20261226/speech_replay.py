"""Check the original two short-PCM baselines locally, with no audio export."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import struct
import sys
from zipfile import ZipFile

import torch

PLAN = "bebb2539c0d57cac029042312f30c9e51e5ae168"
PCM = "a3b4cd020fba3a776e2a5ade622128e0dfabc9312881ffc92e2892cb4418cbf9"
AGG = "66ef9be1b49dac5374993dbef752f164670ad50ab58e8c7cad8aada1bf03949b"
FILES = {
    "../image_reconstruction/image_models.py": "69cf56194a6272859d07ff8c460075314b20516fe29ccf5694d9f36bfb9b73fa",
    "../text_models.py": "a2f3f7593ef6db19eb5e5da38350c163e1d6111eb28fdd8ff3ddebe044b5d699",
    "speech_data.py": "f9966f87bbd98c687fbbb0e6f78c7a488d7eac5b245159107e972ef644b1d0cb",
    "speech_models.py": "704a024374942aacacaeaa26940291b6e363a587f12d8748d9052ae25317a344",
    "train_speech.py": "a84297b984982faef0979377909730f8c252194cc950b4473db627e213a32d8d",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(path):
    return sha256(path.read_bytes()).hexdigest()


def write(path, payload):
    with path.open("x") as f:
        print(json.dumps(payload, sort_keys=True, allow_nan=False, separators=(",", ":")), file=f)


def stream(seed):
    g = torch.Generator().manual_seed(10000 + seed)
    ids = torch.cat([torch.randint(256, (16,), generator=g) for _ in range(100)])
    return ids, sha256(struct.pack("<1600I", *ids.tolist())).hexdigest()


def setup(root, src, subset, proof):
    require(identity(proof) == AGG and identity(subset) == PCM, "input identity")
    for k, h in FILES.items():
        require(identity(src/k) == h, k)
    sys.path[:0] = [str(src), str(src.parent), str(src.parent/"image_reconstruction")]
    import train_speech as base
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    require(torch.__version__ == "2.9.1+cpu", "torch")
    types = base.pinned_types(root)
    _, data = base.tensors(subset, PCM)
    p = json.loads(proof.read_bytes())
    require(p["completed"] and p["subset_sha256"] == PCM, "prior")
    x, lengths, _ = data["train"]
    mask = base.valid_mask(x, lengths)
    mean = (x*mask).sum(0, keepdim=True)/mask.sum(0, keepdim=True).clamp_min(1)
    for split in ["validation", "test"]:
        part = data[split]
        require(base.metrics(torch.zeros_like(part[0]), *part) == p["baselines"][split]["silence"], split)
        require(base.metrics(mean.expand_as(part[0]), *part) == p["baselines"][split]["training_mean_waveform"], split)
    return base, types, data, p, mean


@torch.no_grad()
def replay(root, src, subset, proof, private):
    base, types, data, p, mean = setup(root, src, subset, proof)
    x, lengths, _ = data["test"]
    models, refs = {}, {"silence": torch.zeros_like(x), "mean": mean.expand_as(x)}
    ids, order = stream(2963)
    results = {}
    with ZipFile(private) as z:
        for r in p["runs"]:
            kind, pin = r["kind"], r["checkpoint"]
            matching = [i for i in z.infolist() if Path(i.filename).name == pin["file"]]
            require(len(matching) == 1 and matching[0].file_size == pin["bytes"], "weights")
            raw = z.read(matching[0])
            require(sha256(raw).hexdigest() == pin["sha256"], kind)
            require(r["training_batch_index_sha256"] == order and r["seed"] == 2963, "stream")
            require(int(data["train"][1][ids].sum()) == r["train_valid_sample_targets"], "exposure")
            model = base.make_model(kind, types)
            model.load_state_dict(torch.load(BytesIO(raw), map_location="cpu", weights_only=True), strict=True)
            model.eval()
            normal, latent = base.predictions(model, x, lengths)
            zero = model.decode(torch.zeros_like(latent))
            swapped = model.decode(latent.roll(1, dims=0))
            modes = dict(normal=normal, zero_state=zero, cyclic_swapped_state=swapped)
            metrics = {k: base.metrics(v, *data["test"]) for k, v in modes.items()}
            require(metrics == r["test"], "test replay " + kind)
            ref = r["reload_reference"]
            pins = [i for i in z.infolist() if Path(i.filename).name == ref["file"]]
            require(len(pins) == 1 and pins[0].file_size == ref["bytes"], "reference")
            payload = z.read(pins[0])
            require(sha256(payload).hexdigest() == ref["sha256"], "reference identity")
            expected = torch.load(BytesIO(payload), map_location="cpu", weights_only=True)["reconstruction"]
            check = model(*(v[:8] for v in data["train"][:2]))["reconstruction"]
            require(torch.equal(check, expected), "reload")
            refs[kind] = normal
            models[kind] = model
            results[kind] = dict(pin=pin["sha256"], reference=ref["sha256"], reload=True,
                                 mse={k: v["mse"] for k, v in metrics.items()}, step=r["selected_step"])
    require(set(results) == {"hcsn_state", "mlp"} and int(lengths.sum()) == 180493, "coverage")
    receipt = dict(plan=PLAN, aggregate=AGG, subset=PCM, order=order,
                   results=results, baselines={k: v["mse"] for k, v in p["baselines"]["test"].items()},
                   sources=FILES, script=identity(Path(__file__)), torch=torch.__version__,
                   targets=int(data["train"][1][ids].sum()), samples=int(lengths.sum()))
    return base, types, data, refs, models["hcsn_state"], receipt


if __name__ == "__main__":
    *args, out = [Path(x).resolve() for x in sys.argv[1:]]
    write(out, replay(*args)[-1])
