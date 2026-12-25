"""Linux x86-64 only. Reuse the pinned Hepta HIA Q30 relaxation image on real fluxes."""

import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform

import torch

from paired import CURVE, decode, speed, propagate

IMAGE = (
    Path(__file__).resolve().parents[1] / "hia_q30_boundary_20261222/native/program.so"
)
EXPECTED = "14363bc98a7c2ed344eb53f109b9b5ceb39cba5b2ac866dbfc370b6bd221135c"


def replay():
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("requires the Linux x86-64 research image")
    torch.set_num_threads(1)
    torch.manual_seed(813)
    torch.set_default_dtype(torch.float64)
    u = torch.randn(1, 4096, 6)
    v = speed(u, torch.tensor(CURVE["pieces"]))
    wire = propagate(v)[0]
    z = (1 + wire[0]) / 2
    target = 2 * z - torch.cat([torch.full((1, 12), 0.5), z[:-1]])
    # Independent cumulative integral from the two initial densities.
    s = v[0].cumsum(0)
    contrast = 0.85 * (2 * torch.pi * s).sin() / (2 * torch.pi)
    cumulative = torch.cat([s + contrast, s - contrast], -1)
    pulse = torch.diff(cumulative, dim=0, prepend=torch.zeros_like(cumulative[:1]))
    assert (pulse - target).abs().max() < 2e-11
    scale = 1 << 30
    q = (pulse * scale).round().long()
    assert int(q.min()) >= 0 and int(q.max()) <= scale
    history, previous = [], [scale // 2] * 12
    with os.fdopen(os.open(IMAGE, os.O_RDONLY | os.O_NOFOLLOW), "rb") as f:
        if hashlib.sha256(f.read()).hexdigest() != EXPECTED:
            raise ValueError("unexpected image")
        lib = ctypes.CDLL(
            f"/proc/self/fd/{f.fileno()}", mode=os.RTLD_LOCAL | os.RTLD_NOW
        )
        step = lib.relax_q30
        step.argtypes, step.restype = [ctypes.c_uint64] * 3, ctypes.c_uint64
        for row in q.tolist():
            next_state = [step(old, val, scale // 2) for old, val in zip(previous, row)]
            assert next_state == [
                (old + val + 1) // 2 for old, val in zip(previous, row)
            ]
            previous = next_state
            history.append(previous)
    actual = torch.tensor(history, dtype=torch.float64) / scale
    err = float((actual - z).abs().max())
    inv = float((decode(2 * actual[None] - 1) - v).abs().max())
    assert err <= 1.5 / scale + 2e-11 and inv <= 1.5 / scale + 2e-11
    return dict(
        image=EXPECTED,
        native_calls=q.numel(),
        steps=len(q),
        integer_mismatches=0,
        max_state_error=err,
        max_speed_error=inv,
        exact_rounding_bound=1.5 / scale,
        independent_count_discrepancy=float((pulse - target).abs().max()),
        scope="HIA relaxation only, PyTorch FP64 pricing, counts and decoding",
    )


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
