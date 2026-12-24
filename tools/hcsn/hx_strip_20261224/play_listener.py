"""Reproduce a full event stream for each SHD listener, with no optimizer or training examples."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import time
import numpy as np
import torch
from listener import Listener, HERE
from auditory_clock import collect
from progress_clock import counts, convert


def digest(x):
    return sha256(x.tobytes()).hexdigest()


@torch.no_grad()
def replay(root, packets, wide=False):
    import h5py
    from shd_bins import download
    import io
    import zipfile

    torch.set_num_threads(1)
    x = counts(collect(root, "test"))
    path = download(root, "test")
    with zipfile.ZipFile(path) as a:
        with h5py.File(io.BytesIO(a.read(path.stem)), "r") as f:
            labels = np.array(f["labels"], dtype=np.int64)
    target = json.loads((HERE / "vtest_a.json").read_bytes())[0]
    outputs = {}
    preds = {}
    for tag, entry in (
        ("ridge", target["original"]),
        ("lda", target["selected"]),
        ("bp", target["bp"][-1]),
    ):
        net = Listener(tag, packets, wide=wide)
        tick = time.process_time
        t = tick()
        records = []
        for record in x:
            records.append(net(record))
        elapsed = tick() - t
        scores = torch.stack(records)
        frames, _ = convert(x, net.weights)
        xs = (torch.from_numpy(frames).to(net.net.head.weight).log1p() - net.center) / net.scale
        batch = torch.cat([net.net(a) for a in xs.split(128)])
        if not torch.isfinite(scores).all() or not torch.isfinite(batch).all():
            raise ArithmeticError("invalid scores")
        pred = scores.argmax(-1).byte().numpy()
        bp = batch.argmax(-1).byte().numpy()
        preds[tag] = pred
        out = dict(
            cpu=elapsed,
            n=len(x),
            correct=int((pred == labels).sum()),
            pred=digest(pred),
            original=entry["pred"],
            batch=digest(bp),
            changed=int((pred != bp).sum()),
            error=float((scores - batch).abs().max()),
            margin=float((scores.topk(2).values.diff().abs()).min()),
        )
        outputs[tag] = out
        print(tag, out, file=sys.stderr, flush=True)
    pair = {}
    for i, j in (("ridge", "lda"), ("lda", "bp")):
        a = preds[i]
        b = preds[j]
        pair[i + "_to_" + j] = dict(
            revised=int((a != b).sum()),
            fixed=int(((a != labels) & (b == labels)).sum()),
            lost=int(((a == labels) & (b != labels)).sum()),
        )
    return dict(results=outputs, transitions=pair)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--packets", type=Path, default=HERE)
    p.add_argument("--wide", action="store_true")
    a = p.parse_args()
    print(json.dumps(replay(a.root, a.packets, a.wide), separators=(",", ":"), allow_nan=False))
