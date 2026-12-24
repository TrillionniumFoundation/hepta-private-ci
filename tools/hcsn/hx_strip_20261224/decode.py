"""Decode early temporal symbols from quantized terminal boundaries using native HIA."""

import ctypes
from hashlib import sha256
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from scipy.linalg import hadamard

from decode_source import program

HERE = Path(__file__).resolve().parent
OBJECT = "e94b548d255eecd6ae6cb1b7749595775cc04459feffaf80c888a3e5054070c3"
H = hadamard(16)[:, 1:9]


def signed(op, q):
    if q.ndim != 2 or q.shape[1] != 16 or not ((q >= 0) & (q <= 255) & (q == np.rint(q))).all():
        raise ValueError("16 unsigned byte lanes")
    packed = np.ascontiguousarray(q, dtype=np.uint8).view("<u8")
    code = np.array([op(int(a), int(b)) for a, b in packed], dtype=np.int64)
    out = ((code[:, None] >> (2 * np.arange(8))) & 3) - 1
    if not np.array_equal(out, np.sign(-q.astype(np.int64) @ H)):
        raise ArithmeticError("native decoder mismatch")
    return out


def evaluate(op, key, cap):
    y = np.array(json.loads((HERE / (key + ".json")).read_text())["outputs"])
    words = np.array(list(itertools.product([-1, 1], repeat=8)))
    idx = (words[:, None, :] * H[None, :, :] > 0) @ (2 ** np.arange(7, -1, -1))
    b = y[idx]
    centered = b - b.mean(1, keepdims=True)
    rows = []
    for mode, a, scale in [("raw", b, 0.135), ("scaled", b, cap), ("reject_common", centered, cap)]:
        for bits in (2, 3, 4, 5, 6, 7, 8):
            m = 2 ** (bits - 1) - 1
            u = np.rint(a * (m / scale))
            q = np.clip(u, -m, m) + m
            out = signed(op, q)
            rows.append(
                dict(
                    mode=mode,
                    bits=bits,
                    exact=int((out == words).all(1).sum()),
                    errors=int((out != words).sum()),
                    ties=int((out == 0).sum()),
                    clipped=int((abs(u) > m).sum()),
                    unique=len(np.unique(q, axis=0)),
                )
            )
    return rows


def run():
    if (HERE / "walsh.hepta").read_text() != program():
        raise ValueError("source differs from Walsh construction")
    r = np.array(json.loads((HERE / "carriers.json").read_text())["response"])
    if not (r < 0).all():
        raise ValueError("decoder sign")
    cap = 0.05 * abs(r).sum()
    with tempfile.TemporaryDirectory() as d:
        obj, lib = [Path(d) / s for s in ("walsh.o", "walsh.so")]
        subprocess.run(
            [
                sys.executable,
                "-c",
                "from hepta.cli import hia_main; raise SystemExit(hia_main())",
                "build",
                str(HERE / "walsh.hepta"),
                "-o",
                str(obj),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        if sha256(obj.read_bytes()).hexdigest() != OBJECT:
            raise ValueError("unexpected native object")
        subprocess.run(["cc", "-fPIC", "-shared", str(obj), "-o", str(lib)], check=True)
        op = ctypes.CDLL(str(lib)).walsh16
        op.argtypes = [ctypes.c_uint64, ctypes.c_uint64]
        op.restype = ctypes.c_uint64
        signed(op, 255 * ((np.arange(65536)[:, None] >> np.arange(16)) & 1))
        signed(op, np.random.default_rng(931).integers(256, size=(8192, 16)))
        return dict(
            native=OBJECT,
            corner_cases=65536,
            random=8192,
            cap=cap,
            panels={k: evaluate(op, k, cap) for k in ["messages", "messages_new"]},
        )


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
