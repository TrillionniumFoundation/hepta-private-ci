"""Export seed 11 only. Refit from original training labels, then check the pinned test outputs."""

from base64 import b64encode
from hashlib import sha256
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import torch
from listener import FORMAT
from progress_bench import features
from shd_bench import model, fit
from speech_projection import direct


def digest(b):
    return sha256(b).hexdigest()


def pack(t):
    a = np.asarray(t).astype("<f8" if t.dtype == np.float64 else "<f4")
    b = a.tobytes()
    return dict(
        dtype=a.dtype.str, shape=a.shape, sha256=digest(b), bytes=b64encode(b).decode("ascii")
    )


def record(folder, kind, parts):
    arrays = {name: pack(value) for name, value in parts.items()}
    content = dict(
        format=FORMAT,
        kind=kind,
        seed=11,
        source="SHD, Cramer, Stradmann, Schemmel and Zenke, CC BY 4.0, https://zenkelab.org/resources/spiking-heidelberg-datasets-shd/",
        arrays=arrays,
    )
    with (folder / ("listen_" + kind + ".json")).open("x") as f:
        print(json.dumps(content, separators=(",", ":"), allow_nan=False), file=f)


def generate(root, out):
    import chart_device as m

    torch.set_num_threads(1)
    out.mkdir(parents=True, exist_ok=True)
    W = np.load(root / "bands_weights.npy", allow_pickle=False)
    assert (
        digest(W.tobytes()) == json.loads(Path("progress_clock.json").read_bytes())["bands"]["hash"]
    )
    with np.load(root / "bands.npz", allow_pickle=False) as f:
        a = torch.from_numpy(f["arr_0"]).float().log1p()
        sd, center = torch.std_mean(a, (0, 1), correction=0)
    scale = sd.clamp_min(0.001)
    x, y, e, z, h = features(root, "bands")
    torch.testing.assert_close((a - center) / scale, x, atol=0, rtol=0)
    row = json.loads(Path("vtest_a.json").read_bytes())[0]
    assert row["seed"] == 11
    base = m.Learnable(70).float()
    record(out, "front", dict(clock=W, center=center.numpy(), scale=scale.numpy()))
    for tag, ref in (("ridge", row["original"]), ("lda", row["selected"]), ("bp", row["bp"][-1])):
        net = model(base, m, "hcsn", 11)
        if tag == "bp":
            fit(net, x, y, 11)
        else:
            direct(net, m, x, y, 11, 5 if tag == "lda" else 0)
        with torch.no_grad():
            net.eval()
            a = torch.cat([net(b) for b in e.split(256)])
            pred = a.argmax(1)
            assert digest(pred.byte().numpy().tobytes()) == ref["pred"]
            assert int((pred == z).sum()) == ref["correct"]
            parts = {n: t.detach().numpy().copy() for n, t in net.named_parameters()}
            assert sum(v.size for v in parts.values()) == 6260
            if tag == "ridge":
                old = parts
            if tag == "lda":
                assert all(
                    v.tobytes() == old[n].tobytes()
                    for n, v in parts.items()
                    if not n.startswith("head.")
                )
                parts = {n: v for n, v in parts.items() if n.startswith("head.")}
            record(out, tag, parts)
            print(tag, ref["correct"], file=sys.stderr, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    generate(args.root, args.out)
