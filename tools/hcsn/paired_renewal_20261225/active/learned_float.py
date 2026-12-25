"""Compare every decision with unquantized training and direct fp64 repricing."""

import json
from pathlib import Path
import numpy as np
import torch
from selective import SIZES, learn, sample, replay


@torch.inference_mode()
def check(test, weights, rows, part):
    x, d, y = test
    c = torch.from_numpy(np.einsum("ntd,id->int", x, np.array(weights)))
    m, b = replay(c, 0.09 * torch.from_numpy(d).double())
    changes = 0
    fit_error = []
    for w, v, r in zip(weights, m, rows, strict=True):
        wq = np.array(r["w"]) / (1 << 22)
        fit_error.append(float(np.max(np.abs(w - wq))))
        native = np.unpackbits(
            np.frombuffer(bytes.fromhex(r[part]["predictions"]), dtype=np.uint8)
        ).astype(bool)
        expected = v.numpy() > 0
        if (
            len(native) != len(y)
            or int((native == (y > 0)).sum()) != r[part]["correct"]
        ):
            raise ArithmeticError("predictions")
        changes += int((native != expected).sum())
    return dict(
        n=m.numel(),
        changes=changes,
        margin=float(m.abs().min()),
        weights=max(fit_error),
        range=[float(b.min()), float(b.max())],
    )


def run():
    torch.set_num_threads(1)
    raw = json.loads(Path("learned.json").read_text())["records"]
    items = []
    for seed in range(20):
        g = np.random.default_rng(3024 + seed)
        axis = g.normal(size=24)
        axis /= np.linalg.norm(axis)
        tr = sample(g, axis, 256, 12)
        weights = [learn(*(q[:k] for q in tr)) for k in SIZES]
        test = sample(g, axis, 512, 12)
        long = sample(g, axis, 128, 64)
        rows = [r for r in raw if r["seed"] == seed]
        assert [r["n"] for r in rows] == SIZES
        for a, ws, R, part in [
            (test, weights, rows, "short"),
            (long, weights[-1:], rows[-1:], "long"),
        ]:
            items.append(dict(seed=seed, task=part, **check(a, ws, R, part)))
        print(seed, sum(r["changes"] for r in items), flush=True)
    return dict(
        samples=sum(r["n"] for r in items),
        changed=sum(r["changes"] for r in items),
        max_weight_error=max(r["weights"] for r in items),
        min_distance=min(r["margin"] for r in items),
        records=items,
    )


if __name__ == "__main__":
    Path("learned_float.json").write_text(
        json.dumps(run(), allow_nan=False, indent=2) + "\n"
    )
