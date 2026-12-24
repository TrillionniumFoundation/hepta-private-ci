"""Independent continuations for the single-sign-flip memory experiment."""

import argparse
import json
from pathlib import Path
from time import process_time
import numpy as np
from all_messages import batched
from carrier_paths import WORDS

SETTINGS = (("noise", 0.2), ("positive", 0.2), ("negative", 0.2), ("noise", 0.7))


def tail_for(name):
    if name == "noise":
        return np.random.default_rng(22037).normal(0, 0.55, 2048)
    if name == "positive":
        return np.full(2048, 1.5)
    if name == "negative":
        return np.full(2048, -1.5)
    raise ValueError(name)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("number", type=int, choices=range(4))
    p.add_argument("out", type=Path)
    opt = p.parse_args()
    kind, amplitude = SETTINGS[opt.number]
    t = process_time()
    values, error = batched(WORDS, tail_for(kind), amplitude)
    assert np.max(abs(values)) <= 0.135 and error < 1e-9
    row = dict(kind=kind, a=amplitude, cpu=process_time() - t, error=error, outputs=values.tolist())
    with (opt.out / f"flip_{opt.number}.json").open("x") as f:
        print(json.dumps(row, separators=(",", ":"), allow_nan=False), file=f)
