"""HAR 113 reference inference. Six input axes per 50 Hz sample in the UCI frame."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import torch

from deploy import restore
from sensors import ARCHIVE, frame_features, moments, raw_windows


HERE = Path(__file__).resolve().parent
LABELS = [
    "walking",
    "walking_upstairs",
    "walking_downstairs",
    "sitting",
    "standing",
    "laying",
]


def digest(name):
    return hashlib.sha256((HERE / name).read_bytes()).hexdigest()


def calibration(raw):
    (train, _, _), _, valid = raw_windows(raw)
    mu, sd = moments(frame_features(train)[~valid])
    return dict(
        source=ARCHIVE,
        windows=int((~valid).sum()),
        center=mu.tolist(),
        scale=sd.tolist(),
        model=digest("har113.json"),
        table=digest("curve.json"),
    )


@torch.no_grad()
def predict(windows):
    config = json.loads((HERE / "calibration.json").read_bytes())
    if config["model"] != digest("har113.json") or config["table"] != digest(
        "curve.json"
    ):
        raise ValueError("checkpoint or price table changed")
    a = np.asarray(windows)
    if a.dtype.kind not in "fiu":
        raise ValueError("expected real numeric array")
    if a.ndim == 2:
        a = a[None]
    x = frame_features(a)
    feat = torch.as_tensor(
        (x - config["center"]) / config["scale"], dtype=torch.float32
    )
    net = restore()
    out = torch.cat([net(part) for part in feat.split(256)])
    if not torch.isfinite(out).all():
        raise ValueError("nonfinite score")
    return out


def verify(raw):
    if calibration(raw) != json.loads((HERE / "calibration.json").read_bytes()):
        raise ValueError("different calibration")
    _, (x, y, _), _ = raw_windows(raw)
    result = predict(x).argmax(1).numpy() == y
    archive = json.loads((HERE / "har_cpu.json").read_bytes())["records"]
    old = next(r for r in archive if r["arm"] == "hx_bp" and r["seed"] == 113)
    if np.packbits(result).tobytes().hex() != old["correct"]:
        raise ValueError("correctness masks differ")
    return dict(n=len(result), correct=int(result.sum()), mask_equal=True)


if __name__ == "__main__":
    torch.set_num_threads(1)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument("--calibrate", action="store_true")
    flags.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.calibrate or args.verify:
        report = (calibration if args.calibrate else verify)(args.input.read_bytes())
        print(json.dumps(report, indent=2, allow_nan=False))
    else:
        values = np.load(args.input, allow_pickle=False)
        for logits in predict(values):
            i = int(logits.argmax())
            print(
                json.dumps(
                    dict(index=i, label=LABELS[i], logits=logits.tolist()),
                    allow_nan=False,
                )
            )
