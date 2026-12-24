"""HIA integer first-passage accounting inside an otherwise FP64 feedback loop."""

import ctypes
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
import torch
from torch.nn.functional import one_hot

from balance import Balanced
from cohort import evolve
from cohort_fit import task_data, digest
from quality import SEEDS
from write import solve

HERE = Path(__file__).resolve().parent
Q = 1 << 30
OBJECT = "8d7dc9e47b2fe316d8633d13202cf7bcb1f95862740ccf786dc0bd5425b548e3"


class Ledger:
    def __init__(self, lib):
        self.op = lib.sum_stock
        self.op.argtypes = [ctypes.c_size_t] * 2 + [ctypes.c_void_p] * 5
        self.op.restype = ctypes.c_int
        self.entries = 0
        self.groups = 0

    def __call__(self, w, old, new):
        if not (w.shape == old.shape == new.shape) or w.numel() == 0:
            raise ValueError("shape")
        data = []
        for x in (w, old, new):
            if x.requires_grad or x.device.type != "cpu" or x.dtype != torch.double:
                raise ValueError("CPU FP64 inference only")
            data.append(torch.floor(x * Q + 0.5).long().contiguous())
        if not torch.equal(w * Q, data[0]):
            raise ArithmeticError("input mass is not quantized")
        a, j = [torch.empty(w.shape[:-1], dtype=torch.long) for _ in range(2)]
        status = self.op(a.numel(), w.shape[-1], *[t.data_ptr() for t in data + [a, j]])
        if status:
            raise ArithmeticError(status)
        self.entries += w.numel()
        self.groups += a.numel()
        return a.double() / Q, j.double() / Q


def integer_checks(lib):
    op = lib.stock_q30
    op.argtypes = [ctypes.c_uint64] * 3
    op.restype = ctypes.c_uint64
    rng = np.random.default_rng(1224)
    rows = rng.integers(0, Q + 1, (65536, 3)).tolist()
    rows.extend(
        (w, o, n)
        for w in [0, 1, Q // 2, Q - 1, Q]
        for o in [0, 1, Q - 1, Q]
        for n in [0, 1, Q - 1, Q]
    )
    mismatch = 0
    for w, i, k in rows:
        old, now = max(i, k), min(i, k)
        before = (w * old + Q // 2) // Q
        after = (w * now + Q // 2) // Q
        pair = op(w, old, now)
        if (pair >> 32, pair % 2**32) != (after, before - after):
            raise ArithmeticError("Q30 mismatch")
        mismatch += (w * (old - now) + Q // 2) // Q != before - after
    bad = [[1.0, 0.5, 0.6], [1.1, 0.5, 0.4], [1.0, 1.1, 0.0], [1.0, 0.5, -0.1]]
    ledger = Ledger(lib)
    for v in bad:
        try:
            ledger(*(torch.tensor([[i]], dtype=torch.double) for i in v))
        except ArithmeticError:
            continue
        raise ArithmeticError("invalid bounds accepted")
    return dict(pairs=len(rows), independent_rounding_disagreements=mismatch, rejected=len(bad))


@torch.no_grad()
def check(lib):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    ledger = Ledger(lib)
    panels = []
    for task in ("digits", "pen", "speech", "har"):
        x, y, e, z, source = task_data(task)
        for seed in SEEDS:
            torch.manual_seed(seed)
            net = Balanced(x.shape[-1], "white_dual", int(y.max()) + 1).double()
            layer = net.transport
            t = layer.transport

            def encode(seq, engine=None):
                for block in net.blocks:
                    b = evolve(t.fields, block(seq), t.mode, ledger=engine)[0]
                    seq = layer.mix @ (b - layer.offset)
                return seq.flatten(1)

            tr = torch.cat([encode(v.double()) for v in x.split(512)])
            s = tr.std(0, correction=0).clamp_min(1e-4)
            w, b = solve(tr / s, one_hot(y).double(), 0.02)
            test = e.double()
            ref = torch.cat([encode(v) for v in test.split(512)])
            quant = torch.cat([encode(v, ledger) for v in test.split(512)])
            raw, hia = [v / s @ w + b for v in (ref, quant)]
            orig, pred = raw.argmax(1), hia.argmax(1)
            err = float(abs(raw - hia).max())
            if not torch.isfinite(hia).all() or err > 1e-3:
                raise ArithmeticError("score error")
            panels.append(
                dict(
                    task=task,
                    seed=seed,
                    source=source,
                    n=len(e),
                    correct=int((pred == z).sum()),
                    changed=int((orig != pred).sum()),
                    reference=digest(orig),
                    integer=digest(pred),
                    max_score=err,
                    max_feature=float(abs(ref - quant).max()),
                )
            )
    return dict(
        **integer_checks(lib),
        entries=ledger.entries,
        conservation_checks=ledger.groups,
        panels=panels
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        obj, so = [Path(tmp) / name for name in ("stock.o", "stock.so")]
        cli = [sys.executable, "-c", "from hepta.cli import hia_main; raise SystemExit(hia_main())"]
        subprocess.run(
            cli + ["build", str(HERE / "stock.hepta"), "-o", str(obj)],
            stdout=subprocess.DEVNULL,
            check=True,
        )
        if sha256(obj.read_bytes()).hexdigest() != OBJECT:
            raise RuntimeError("unexpected object")
        subprocess.run(
            ["cc", "-O3", "-fPIC", "-shared", str(HERE / "stock.c"), str(obj), "-o", str(so)],
            check=True,
        )
        result = check(ctypes.CDLL(str(so)))
        print(json.dumps(dict(object=OBJECT, **result), indent=2, allow_nan=False))
