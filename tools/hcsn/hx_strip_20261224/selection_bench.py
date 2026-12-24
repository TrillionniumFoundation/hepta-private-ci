"""Fit only on the inner split. Freeze decisions before reporting test scores."""

from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace

import numpy as np
import torch
from torch import nn
from choose_write import candidates, predict
from hepta_flow import HeptaContinuousSpiking
from flow_bench import digest
from quality import SEEDS
from smooth_package import build_smooth


def normalize(x, y, train, valid, test):
    x = torch.as_tensor(x, dtype=torch.double)
    y = torch.as_tensor(y, dtype=torch.long)
    s, m = torch.std_mean(x[train], (0, 1), correction=0)
    x = (x - m) / s.clamp_min(1e-4)
    return x[train], y[train], x[valid], y[valid], x[test], y[test]


def singles(name, key, x, y, v, b, e, z):
    return name, key, x, y, v, b, e, z, {"test": torch.ones(len(z), dtype=torch.bool)}


def tasks():
    from sklearn.datasets import load_digits
    from sklearn.model_selection import train_test_split
    from quality import split
    from holdout import arrays
    from fusion import data, join, ALL
    from datasets import speech

    x, y = load_digits(return_X_y=True)
    key = sha256(x.tobytes() + y.tobytes()).hexdigest()
    tr, ev = train_test_split(np.arange(len(y)), stratify=y, test_size=0.25, random_state=1224)
    fit, val = train_test_split(tr, test_size=0.15, random_state=1729, stratify=y[tr])
    yield singles("digits", key, *normalize(x.reshape(-1, 8, 8), y, fit, val, ev))
    x, y, v, b, e, z, key = split("har")
    yield singles("motion", key, x, y, v, b, e, z)
    a, y, _, g, _, _ = data()
    r = arrays()
    X = join(a, ALL)
    assert torch.equal(X[g == 0], r["tr"]) and torch.equal(y[g == 1], r["valid"])
    E = torch.cat([X[g >= 2], r["new"]])
    Z = torch.cat([y[g >= 2], r["z"]])
    j = torch.cat([g[g >= 2], r["v"]])
    yield "av", r["inputs"], r["tr"], r["y"], X[g == 1], r["valid"], E, Z, {
        "actor": j == 2,
        "script": j == 3,
    }
    x, y, sp, _, key = speech()
    ids = sorted(set(sp))
    assert len(ids) == 6
    for i, test in enumerate(ids):
        valid = ids[(i + 1) % len(ids)]
        train = (sp != test) & (sp != valid)
        assert train.sum() == 2000 and (sp == test).sum() == (sp == valid).sum() == 500
        yield singles("speaker_" + test, key, *normalize(x, y, train, sp == valid, sp == test))


class Fixed(nn.Module):
    """Exactly the fixed-contract, eight-frame path needed for these CPU comparisons."""

    def __init__(self, op):
        super().__init__()
        self.op = op

    def forward(self, drive, logits, state=None):
        if (state is not None and any(state)) or drive.shape[1] != 8 or logits.count_nonzero():
            raise ValueError("requires a fresh full window and baseline contracts")
        return SimpleNamespace(message=self.op(drive))


@torch.no_grad()
def run(op, name, key, x, y, v, b, e, z, masks):
    x, v, e = x.double(), v.double(), e.double()
    sizes = {k: int(mask.sum()) for k, mask in masks.items()}
    report = dict(source=key, train=len(y), valid=len(b), samples=sizes, rows=[])
    for seed in SEEDS:
        torch.manual_seed(seed)
        model = HeptaContinuousSpiking(x.size(-1), int(y.max()) + 1, dtype=torch.double)
        flow = model.flow
        model.flow = Fixed(op)
        t = time.process_time()
        bank, decision = candidates(model, x, y, v, b, seed=seed)
        elapsed = time.process_time() - t
        # Selection has finished. Do not refit on validation or expose test to candidates().
        scores = {}
        worst = 0.0
        for method, m in bank.items():
            p = predict(m, e)
            scores[method] = dict(
                pred=digest(p.to(torch.uint8)),
                counts={k: int((p[q] == z[q]).sum()) for k, q in masks.items()},
            )
            native = m(v[:12])
            m.flow = flow
            discrepancy = float((native - m(v[:12])).abs().max())
            assert discrepancy < 1e-8, discrepancy
            worst = max(worst, discrepancy)
        row = dict(seed=seed, decision=asdict(decision), cpu=elapsed, maximum=worst, scores=scores)
        report["rows"].append(row)
        print(
            name,
            seed,
            decision.selected,
            decision.correct,
            scores[decision.selected]["counts"],
            round(elapsed, 2),
            file=sys.stderr,
            flush=True,
        )
    return report


def main():
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    with tempfile.TemporaryDirectory() as folder:
        p = Path(folder) / "selection_native.py"
        p.write_text(build_smooth())
        sys.path.insert(0, folder)
        try:
            import selection_native

            op = selection_native.FastNet(quadratic=True).double().transport
            op(torch.zeros(1, 8, 24, dtype=torch.double))
            for args in tasks():
                print(
                    json.dumps({args[0]: run(op, *args)}, separators=(",", ":"), allow_nan=False),
                    flush=True,
                )
        finally:
            sys.path.pop(0)


if __name__ == "__main__":
    main()
