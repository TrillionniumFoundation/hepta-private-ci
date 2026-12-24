"""Measure the Q30 channel inside an actual fitted encoder. Inference only."""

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
from torch import nn

from datasets import load
from model import Encoder
from strip import Strip
from write import direct

HERE = Path(__file__).resolve().parent


class BatchFields(nn.Module):
    def __init__(self, lib, hia):
        super().__init__()
        self.apply_channel = lib.apply
        self.apply_channel.argtypes = [
            ctypes.c_void_p,
            ctypes.c_size_t,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_void_p,
        ]
        self.apply_channel.restype = ctypes.c_int
        self.hia = int(hia)
        self.ctrl = np.ascontiguousarray(Strip().table())
        self.q = np.floor(self.ctrl * (1 << 30) + 0.5).astype(np.uint64)
        self.calls = 0
        self.rest = self.evaluate(torch.tensor(0.24, dtype=torch.float64))

    def evaluate(self, margin):
        if margin.requires_grad or margin.device.type != "cpu" or margin.dtype != torch.float64:
            raise ValueError("batch bridge is CPU FP64 inference only")
        src = margin.contiguous()
        out = torch.empty((*margin.shape, 2), dtype=torch.float64)
        if self.apply_channel(
            src.data_ptr(),
            src.numel(),
            self.ctrl.ctypes.data,
            self.q.ctypes.data,
            self.hia,
            out.data_ptr(),
        ):
            raise ArithmeticError("invalid log margin")
        self.calls += out.numel()
        return out

    def delta(self, margin, mode):
        if mode != "hx":
            raise ValueError(mode)
        return (self.evaluate(margin) - self.rest).unbind(-1)


@torch.no_grad()
def evaluate(lib, task, seed):
    torch.manual_seed(seed)
    x, y, e, z, key = load(task)
    model = Encoder(x.shape[-1]).float()
    direct(model, x, y, True)
    trained = model(e)
    e = e.double()
    model.double()
    ref, fixed = BatchFields(lib, False), BatchFields(lib, True)
    timings = [[], []]
    for i in range(8):
        for j in (i % 2, 1 - i % 2):
            model.fields = [ref, fixed][j]
            begin = time.process_time()
            model(e)
            timings[j].append(time.process_time() - begin)
    model.fields = ref
    a = model(e)
    model.fields = fixed
    fixed.calls = 0
    b = model(e)
    if (b - a).abs().max() > 1e-5 or not b.isfinite().all():
        raise ArithmeticError("Q30 field comparison")
    return dict(
        task=task,
        seed=seed,
        source=key,
        rows=len(e),
        per_pass=fixed.calls,
        ref_cpu_median=float(np.median(timings[0][2:])),
        hia_cpu_median=float(np.median(timings[1][2:])),
        q30_max_logit=float((b - a).abs().max()),
        q30_disagree=int((a.argmax(1) != b.argmax(1)).sum()),
        original_fp32_disagree=int((trained.argmax(1) != b.argmax(1)).sum()),
        original_sha=hashlib.sha256(trained.argmax(1).numpy().astype("u1").tobytes()).hexdigest(),
        correct=int((b.argmax(1) == z).sum()),
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    with tempfile.TemporaryDirectory() as tmp:
        obj, so = Path(tmp) / "strip.o", Path(tmp) / "apply.so"
        cli = [sys.executable, "-c", "from hepta.cli import hia_main; raise SystemExit(hia_main())"]
        subprocess.run(
            cli + ["build", str(HERE / "strip.hepta"), "-o", str(obj)],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        if (
            hashlib.sha256(obj.read_bytes()).hexdigest()
            != json.loads((HERE / "operator.json").read_text())["native"]["object_sha256"]
        ):
            raise RuntimeError("HIA object mismatch")
        subprocess.run(
            ["cc", "-O3", "-fPIC", "-shared", str(HERE / "apply.c"), str(obj), "-o", str(so)],
            check=True,
        )
        lib = ctypes.CDLL(str(so))
        print(
            json.dumps(
                [
                    evaluate(lib, task, seed)
                    for task in ["pen", "digits", "speech"]
                    for seed in [11, 37, 83, 127, 211]
                ],
                allow_nan=False,
                indent=2,
            )
        )
