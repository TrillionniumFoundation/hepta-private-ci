"""Build private auxiliary panels from *only* the 12 training speakers."""

import argparse
import hashlib
import os
import time
from pathlib import Path

import numpy as np
from media import crossfit, load
from regression import recourse_data


def build(source, out):
    if out.exists():
        raise ValueError("existing panel")
    start = time.perf_counter()
    data = load(source, range(1, 13))
    x, q = crossfit(data, 6)
    print("base", x.shape, q.shape, round(time.perf_counter() - start, 2), flush=True)
    auxiliary = recourse_data(data, 6)
    print(
        "nested",
        [p.shape for p in auxiliary],
        round(time.perf_counter() - start, 2),
        flush=True,
    )
    with out.open("xb") as f:
        np.savez(
            f,
            x=x,
            q=q,
            actor=np.tile(data["actor"], 2),
            cx=auxiliary[0],
            cq=auxiliary[1],
            rx=auxiliary[2],
            rq=auxiliary[3],
            seconds=time.perf_counter() - start,
        )
    print(hashlib.sha256(out.read_bytes()).hexdigest())


def read(source):
    with np.load(source, allow_pickle=False) as z:
        x, q = z["x"], z["q"]
        extra = tuple(z[k] for k in ("cx", "cq", "rx", "rq"))
        if (
            x.shape != (1440, 4, 259)
            or q.shape != (1440, 4, 4)
            or not np.array_equal(
                z["actor"], np.tile(np.repeat(np.arange(1, 13), 60), 2)
            )
        ):
            raise ValueError("wrong training panel")
        if any(
            p.shape != (6, 240, 4, d)
            for p, d in zip(extra, (259, 4, 259, 4), strict=True)
        ):
            raise ValueError("bad nested panel")
        if not all(np.isfinite(p).all() for p in (x, q) + extra):
            raise ValueError("incomplete panel")
        return x, q, extra, float(z["seconds"])


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("source", type=Path)
    a.add_argument("out", type=Path)
    args = a.parse_args()
    os.umask(0o077)
    build(args.source, args.out)
