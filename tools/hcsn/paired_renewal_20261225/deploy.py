"""Portable HAR weights and full-panel test of the original native Q30 relaxer."""

import ctypes
import hashlib
import json
import os
from pathlib import Path
import sys
import time

import torch

from bench import build, fit, assess
from paired import RHO, speed
from sensors import data
from native import EXPECTED, IMAGE

HERE = Path(__file__).resolve().parent


def export(raw):
    train, valid, test, ids = data("cpu", raw)
    net = build("hx_bp", 113, "cpu")
    rec = fit(net, "hx_bp", train, valid, 113)
    check = assess(net, test, ids)
    old = json.loads((HERE / "har_cpu.json").read_text())["records"]
    selected = next(r for r in old if r["seed"] == 113 and r["arm"] == "hx_bp")
    if (
        check["correct"] != selected["correct"]
        or rec["best_index"] != selected["best_index"]
    ):
        raise ValueError("seed-113 checkpoint reproduction differs")
    params = {k: v.detach().tolist() for k, v in net.named_parameters()}
    (HERE / "har113.json").write_text(
        json.dumps(params, separators=(",", ":"), allow_nan=False) + "\n"
    )
    return test


def restore():
    net = build("hx_bp", 113, "cpu")
    data = json.loads((HERE / "har113.json").read_text())
    if set(data) != set(dict(net.named_parameters())):
        raise ValueError("model parameter set")
    net.load_state_dict(
        dict(
            table=net.table,
            **{k: torch.tensor(v, dtype=torch.float32) for k, v in data.items()},
        ),
        strict=True,
    )
    if not all(torch.isfinite(p).all() for p in net.parameters()):
        raise ValueError("nonfinite parameters")
    return net.eval()


@torch.no_grad()
def compare(net, test):
    x, y = test
    logits = net(x)
    first, state = net.stream(x[:, :3])
    last, _ = net.stream(x[:, 3:], state)
    stream_logits = net.head(torch.cat((first, last), 1).mean(1))
    net = net.double()
    ref = net(x.double())
    scale = 1 << 30
    with os.fdopen(os.open(IMAGE, os.O_RDONLY | os.O_NOFOLLOW), "rb") as fd:
        if hashlib.sha256(fd.read()).hexdigest() != EXPECTED:
            raise ValueError("image digest")
        lib = ctypes.CDLL(
            f"/proc/self/fd/{fd.fileno()}", mode=os.RTLD_LOCAL | os.RTLD_NOW
        )
        step = lib.relax_q30
        step.argtypes, step.restype = [ctypes.c_uint64] * 3, ctypes.c_uint64
        calls = 0
        times = []
        h = x.double()
        for layer in net.body:
            # Recompute the real-valued upstream on the actual preceding HIA output.
            v = speed(layer(h), net.table)
            s = v.cumsum(1)
            diff = RHO / (2 * torch.pi) * torch.sin(2 * torch.pi * s)
            cumulative = torch.cat([s + diff, s - diff], -1)
            pulses = torch.diff(
                cumulative, dim=1, prepend=torch.zeros_like(cumulative[:, :1])
            )
            ticks = (scale * pulses).round().long()
            assert int(ticks.min()) >= 0 and int(ticks.max()) <= scale
            states = []
            state = [scale // 2] * (len(x) * ticks.shape[2])
            start = time.perf_counter()
            for row in ticks.unbind(1):
                q = row.flatten().tolist()
                nxt = [step(a, b, scale // 2) for a, b in zip(state, q)]
                assert all((a + b + 1) // 2 == c for a, b, c in zip(state, q, nxt))
                calls += len(nxt)
                states.append(nxt)
                state = nxt
            times.append(time.perf_counter() - start)
            h = (
                torch.tensor(states, dtype=torch.float64)
                .view(8, len(x), -1)
                .transpose(0, 1)
                * (2 / scale)
                - 1
            )
        hybrid = net.head(h.mean(1))
    err = float((hybrid - ref).abs().max())
    gaps = ref.topk(2, 1).values
    return dict(
        seed=113,
        subjects_disjoint=True,
        windows=len(y),
        calls=calls,
        integer_mismatches=0,
        native_boundary_only=True,
        scalar_loop_with_checks_seconds=times,
        correct_fp32=int((logits.argmax(1) == y).sum()),
        correct_hybrid=int((hybrid.argmax(1) == y).sum()),
        decisions_changed_fp32_stream=int(
            (stream_logits.argmax(1) != logits.argmax(1)).sum()
        ),
        decisions_changed_fp32_hybrid=int((hybrid.argmax(1) != logits.argmax(1)).sum()),
        decisions_changed_fp64_hybrid=int((hybrid.argmax(1) != ref.argmax(1)).sum()),
        max_logit_difference_vs_fp64=err,
        min_top_gap_fp64=float((gaps[:, 0] - gaps[:, 1]).min()),
        robust_at_observed_error=int(((gaps[:, 0] - gaps[:, 1]) > 2 * err).sum()),
        image=EXPECTED,
        model_sha256=hashlib.sha256((HERE / "har113.json").read_bytes()).hexdigest(),
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    raw = Path(sys.argv[1]).read_bytes()
    test = export(raw) if "--export" in sys.argv else data("cpu", raw)[2]
    print(json.dumps(compare(restore(), test), indent=2))
