"""Check the guarded pair primitive, then replay identical classifiers."""

import ctypes
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import torch

from datasets import load
from deployment import BatchFields
from model import Encoder
from strip import Strip
from write import direct

HERE = Path(__file__).resolve().parent


class Pair(BatchFields):
    def __init__(self, lib, hia, table):
        torch.nn.Module.__init__(self)
        self.q = table
        self.apply_channel = lib.apply_pair
        self.apply_channel.argtypes = [
            ctypes.c_void_p,
            ctypes.c_size_t,
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_void_p,
        ]
        self.apply_channel.restype = ctypes.c_int
        self.hia = int(hia)
        self.rest = self.evaluate(torch.tensor(0.24, dtype=torch.float64))

    def evaluate(self, margin):
        if margin.requires_grad or margin.dtype != torch.float64 or margin.device.type != "cpu":
            raise ValueError("CPU FP64 inference only")
        src = margin.contiguous()
        out = torch.empty((*src.shape, 2), dtype=torch.float64)
        if self.apply_channel(
            src.data_ptr(), src.numel(), self.q.ctypes.data, self.hia, out.data_ptr()
        ):
            raise ArithmeticError("invalid log margin")
        return out


@torch.no_grad()
def run(lib):
    curve = Strip()
    table = np.floor(curve.values(np.arange(8193) / 8192) * (1 << 20) + 0.5).astype(np.uint64)
    if table.max() > 1 << 20:
        raise ValueError("invalid channel")
    table = np.ascontiguousarray((table[:, 0] << 32) + table[:, 1])
    modes = dict(
        c=BatchFields(lib, False),
        cubic=BatchFields(lib, True),
        packed_c=Pair(lib, False, table),
        packed=Pair(lib, True, table),
    )
    grid = np.linspace(0, 1, 65537)
    x = torch.from_numpy(grid)
    paired = modes["packed"].evaluate(x).numpy()
    np.testing.assert_array_equal(paired, modes["packed_c"].evaluate(x))
    error = float(abs(paired - curve.values(grid)).max())
    # Additional exact-integer randomized oracle including extreme lane positions.
    op = lib.strip_pair
    op.argtypes = [ctypes.c_uint64] * 3
    op.restype = ctypes.c_uint64
    rng = np.random.default_rng(700)
    rows = rng.integers(0, (1 << 20) + 1, (8192, 4))
    rows[:16] = np.indices((2,) * 4).reshape(4, -1).T * (1 << 20)
    for i, (h, l, m, n) in enumerate(rows.tolist()):
        a, b = h * (1 << 32) + l, m * (1 << 32) + n
        u = i % 1025
        if op(a, b, u) != (1024 - u) * a + u * b:
            raise ArithmeticError("packed integer mismatch")
    records = []
    for task in ["pen", "digits", "speech"]:
        x, y, e, z, _ = load(task)
        for seed in [11, 37, 83, 127, 211]:
            torch.manual_seed(seed)
            model = Encoder(x.shape[-1]).float()
            direct(model, x, y, True)
            pred = model(e).argmax(1)
            model.double()
            val = e.double()
            timers = {k: [] for k in modes}
            logits = {}
            for i in range(8):
                order = list(modes)
                order = order[i % 4 :] + order[: i % 4]
                for k in order:
                    model.fields = modes[k]
                    start = time.process_time()
                    logits[k] = model(val)
                    timers[k].append(time.process_time() - start)
            torch.testing.assert_close(logits["packed_c"], logits["packed"], atol=0, rtol=0)
            new = logits["packed"].argmax(1)
            records.append(
                dict(
                    task=task,
                    seed=seed,
                    rows=len(val),
                    correct=int((new == z).sum()),
                    changed=int((new != pred).sum()),
                    max_logit=float(abs(logits["packed"] - logits["c"]).max()),
                    original_sha=hashlib.sha256(pred.numpy().astype("u1").tobytes()).hexdigest(),
                    cpu={k: float(np.median(t[2:])) for k, t in timers.items()},
                )
            )
    return dict(
        max_field_error=error,
        positions=len(grid),
        integer_checks=len(rows),
        packed_table_bytes=table.nbytes,
        records=records,
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    with tempfile.TemporaryDirectory() as tmp:
        expected = [
            "11100300d4f301344319ea65a38cfeba360055a83427d7c6d01d7ac9c7c318eb",
            "db70cf7e39d87c994fe072b92cf52eba49636a4698204485772eb70076e9c771",
        ]
        obj, so = [], Path(tmp) / "pair.so"
        for name, digest in zip(["strip", "pair"], expected):
            target = Path(tmp) / (name + ".o")
            cli = [sys.executable, "-c", "from hepta.cli import hia_main; raise SystemExit(hia_main())"]
            subprocess.run(
                cli + ["build", str(HERE / (name + ".hepta")), "-o", str(target)],
                check=True,
                stdout=subprocess.DEVNULL,
            )
            if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
                raise ValueError("unexpected object")
            obj.append(str(target))
        subprocess.run(
            [
                "cc",
                "-O3",
                "-fPIC",
                "-shared",
                str(HERE / "pair.c"),
                str(HERE / "apply.c"),
                *obj,
                "-o",
                str(so),
            ],
            check=True,
        )
        result = run(ctypes.CDLL(str(so)))
        print(json.dumps(dict(objects=expected, **result), indent=2, allow_nan=False))
