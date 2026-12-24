"""Measure actual probe streams against direct weight transfer at the same bit depth."""

import argparse
from base64 import b64encode
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from time import process_time as clock
import numpy as np
import torch

from roll_min import bank, expose, weights, decode, pack, KINDS, KEYS
from roll_har import SEEDS, load, output, info
from roll_teachers import restore


@torch.no_grad()
def one(seed):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    model = restore(seed)
    _, _, (x, y), _ = load()
    correct = info(output(model, x), y)["guesses"]
    assert (
        correct == json.loads(Path(f"roll_har_{seed}.json").read_text())["arms"]["roll"]["guesses"]
    )
    start = clock()
    inputs = bank()
    setup = clock() - start
    rows = {}
    for exact in (False, True):
        target = deepcopy(model).double() if exact else model
        u = inputs.double() if exact else inputs
        t = clock()
        observed = expose(target, u)
        capture = clock() - t
        for kind in KINDS:
            if kind == "direct" and exact:
                continue
            for extra in ([0, 16] if kind == "sensitive" and not exact else [0]):
                for bits in ([64] if exact else [8, 12, 16, 20, 24, 32]):
                    label = f"{kind}_{extra}_{bits}"
                    start = clock()
                    blob = pack(
                        kind,
                        bits,
                        extra,
                        teacher=target if kind == "direct" else None,
                        observed=observed if kind != "direct" else None,
                    )
                    encoding = clock() - start
                    start = clock()
                    net, cond, clipped = decode(blob, inputs)
                    decoding = clock() - start
                    errs = []
                    for key in KEYS:
                        old = weights(getattr(target, key)).astype(float)
                        new = weights(getattr(net, key)).astype(float)
                        errs.append(float(np.linalg.norm(new - old) / np.linalg.norm(old)))
                    data = info(output(net.float(), x), y)
                    count = sum(a != b for a, b in zip(data["guesses"], correct))
                    rows[label] = dict(
                        size=len(blob),
                        hash=sha256(blob).hexdigest(),
                        capture=0.0 if kind == "direct" else capture,
                        encode=encoding,
                        decode=decoding,
                        condition=cond,
                        clipped=clipped,
                        relative=errs,
                        flips=count,
                        **data,
                    )
                    if (kind == "sensitive" and not extra and bits in (16, 20, 24)) or (
                        kind == "direct" and bits == 16
                    ):
                        rows[label]["data"] = b64encode(blob).decode()
                    print(seed, label, len(blob), count, *[round(v, 8) for v in errs], flush=True)
    return dict(
        seed=seed,
        records=rows,
        bank_seconds=setup,
        bank=sha256(inputs.numpy().tobytes()).hexdigest(),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("seed", type=int, choices=SEEDS)
    args = p.parse_args()
    data = one(args.seed)
    Path(f"roll_min_{args.seed}.json").write_text(json.dumps(data, allow_nan=False) + "\n")
