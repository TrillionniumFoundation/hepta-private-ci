"""Compute a finite 8-bit memory task exactly over all drive words."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import multiprocessing as mp
import numpy as np
from time import process_time
import sys

from long_grad import forward, reference, vjp

SIZE = 4096
BLOCK = 256
DELAYS = np.arange(2304, 4097, 256)
ALL = np.arange(256)
WORDS = 1.0 - 2 * ((ALL[:, None] >> np.arange(8)) & 1)


def drive(a):
    return np.r_[np.repeat(a, BLOCK), np.zeros(SIZE // 2)]


def traces(item):
    i, a = item
    t = process_time()
    tape = forward(drive(a * WORDS[i]))
    y = tape.boundary
    assert np.max(abs(y)) <= 0.135 and tape.fire.min() >= -1e-10
    return dict(
        i=int(i),
        amplitude=a,
        last=y[-8:].tolist(),
        spread=y[DELAYS].tolist(),
        cpu=process_time() - t,
        activity=float(tape.fire.sum()),
    )


def derivatives():
    y = forward(np.zeros(SIZE))
    ids = np.r_[np.arange(SIZE - 8, SIZE), DELAYS - 1]
    columns = np.zeros((SIZE, 16))
    columns[ids, np.arange(16)] = 1.0
    J = vjp(y, columns)[: SIZE // 2].T.reshape(16, 8, BLOCK).sum(2)
    errors = []
    for a in (np.arange(1, 9) / 8, WORDS[134], WORDS[209]):
        b = forward(1j * 1e-20 * drive(a)).boundary[1:]
        errors.append(float(np.abs(J @ a - b[ids].imag * 1e20).max()))
    assert max(errors) < 1e-9
    return dict(last=J[:8].tolist(), spread=J[8:].tolist(), error=errors)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--derivatives", action="store_true")
    p.add_argument("--amplitude", type=float, nargs="+", default=[0.2, 0.7])
    args = p.parse_args()
    if args.derivatives:
        print(json.dumps(derivatives(), allow_nan=False))
    else:
        if sys.platform == "linux":
            reference(SIZE, True)
        context = mp.get_context("fork" if sys.platform == "linux" else "spawn")
        with ProcessPoolExecutor(max_workers=args.workers, mp_context=context) as pool:
            for j, row in enumerate(
                pool.map(traces, [(i, a) for a in args.amplitude for i in ALL])
            ):
                if j % 32 == 0:
                    print(j, row["cpu"], file=sys.stderr, flush=True)
                print(json.dumps(row, allow_nan=False, separators=(",", ":")), flush=True)
