"""Load the seed-11 SHD runs, or apply a head edit without a training runtime.

Input consists of 140 successive 10 ms packets with 70 integer counts each.
The clock sees no class, speaker, true duration or future count.
"""

from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import torch
from hepta_flow import HeptaContinuousSpiking
from progress_stream import SpikeClassifier

HERE = Path(__file__).resolve().parent
FORMAT = "hcsn.shd.11.v1"


def read(root, name, schema):
    raw = (root / ("listen_" + name + ".json")).read_bytes()
    record = json.loads(raw)
    if record["format"] != FORMAT or record["kind"] != name:
        raise ValueError("wrong SHD packet")
    tensors = record["arrays"]
    if set(tensors) != set(schema):
        raise ValueError("wrong SHD fields")
    out = {}
    for key, (shape, dtype) in schema.items():
        tensor = tensors[key]
        if tensor["shape"] != list(shape) or tensor["dtype"] != dtype:
            raise ValueError("incompatible tensor")
        b = b64decode(tensor["bytes"], validate=True)
        if sha256(b).hexdigest() != tensor["sha256"]:
            raise ValueError("tensor checksum")
        x = np.frombuffer(b, dtype=dtype).reshape(shape)
        if not np.isfinite(x).all():
            raise ValueError("nonfinite tensor")
        out[key] = x.astype(x.dtype.newbyteorder("="), copy=True)
    return out


def load_front(root=HERE):
    f = read(
        root,
        "front",
        {"clock": ((140, 25), "<f8"), "center": ((70,), "<f4"), "scale": ((70,), "<f4")},
    )
    if not (f["scale"] > 0).all():
        raise ValueError("invalid channel scale")
    return f["clock"], torch.from_numpy(f["center"]), torch.from_numpy(f["scale"])


def parameters(model):
    return {n: (tuple(t.shape), "<f4") for n, t in model.named_parameters()}


@torch.no_grad()
def load_network(kind="bp", root=HERE, *, wide=False):
    if kind not in ("bp", "ridge", "lda"):
        raise ValueError("choose bp, ridge or lda")
    with torch.random.fork_rng(devices=[]):
        net = HeptaContinuousSpiking(70, 20, dtype=torch.float64 if wide else torch.float32).eval()
    parts = read(root, "bp" if kind == "bp" else "ridge", parameters(net))
    if kind == "lda":
        parts.update(
            read(
                root,
                "lda",
                {n: spec for n, spec in parameters(net).items() if n.startswith("head.")},
            )
        )
    for n, t in net.named_parameters():
        t.copy_(torch.from_numpy(parts[n]))
    return net.requires_grad_(False)


class Listener:
    """Load once, start a new streaming state per recording. Weights stay read-only."""

    def __init__(self, kind="bp", root=HERE, *, wide=True):
        self.weights, self.center, self.scale = load_front(root)
        self.net = load_network(kind, root, wide=wide)

    def start(self):
        return SpikeClassifier(self.weights, self.net, self.center, self.scale)

    @torch.no_grad()
    def __call__(self, packets):
        if np.shape(packets) != (140, 70):
            raise ValueError("one complete 140 by 70 recording required")
        session = self.start()
        for v in packets:
            scores = session.push(v)
        return scores[0]
