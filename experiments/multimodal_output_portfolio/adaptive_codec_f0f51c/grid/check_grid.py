"""No recordings required. Verify causal input, output, loss and gradient identities."""

import hashlib
import json
from pathlib import Path

import boundary
import numpy as np
import qvi_torch
import torch

import features as f
import forward_grid as net

HERE = Path(__file__).resolve().parent


def synthetic(n):
    rng = np.random.default_rng(78541)
    return {
        "video": rng.integers(0, 256, (n, 14, 5, 32, 32, 3), dtype=np.uint8),
        "audio": rng.integers(-32768, 32768, (n, 14, 1600), dtype=np.int16),
        "labels": rng.integers(4, size=(n, 2), dtype=np.int64),
        "actor": np.arange(n),
    }


def equal(x, y):
    for a, b in zip(
        (x.logits, x.sound, x.residual), (y.logits, y.sound, y.residual), strict=True
    ):
        torch.testing.assert_close(a, b, atol=0, rtol=0)


def run():
    if not __debug__:
        raise RuntimeError("enable assertions")
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    raw = synthetic(32)
    norm = f.fit(raw)
    data = f.dataset(norm, raw)
    count = 0
    grad = 0
    shared = None
    diff = 0.0
    models = {}
    for kind in ("H", "F", "R"):
        m = net.Grid(kind, 17).eval()
        models[kind] = sum(x.numel() for x in m.parameters())
        enc = {
            k: v.detach() for k, v in m.named_parameters() if not k.startswith("core.")
        }
        if shared is not None:
            assert enc.keys() == shared.keys()
            for k, tensor in enc.items():
                torch.testing.assert_close(tensor, shared[k], rtol=0, atol=0)
        shared = enc
        for s in range(4):
            x = data["x"].clone().requires_grad_()
            y = data["y"].clone().requires_grad_()
            i = torch.arange(len(x))
            q = i % 2
            seen = torch.full_like(i, s)
            actual = m(x, y, q, seen)
            v = raw["video"]
            a = raw["audio"]
            capture = f.visible(
                norm,
                list(f.QUESTIONS) * 16,
                a[:, :4],
                v[:, :4],
                a[:, 4:7] if s & 1 else None,
                v[:, 4:7] if s & 2 else None,
            )
            with torch.no_grad():
                direct = m.inference(capture)
                equal(actual, direct)
                x2, y2 = x.clone(), y.clone()
                if not s & 1:
                    x2[:, 40:] = torch.nan
                if not s & 2:
                    y2[:, 20:] = torch.nan
                equal(direct, m(x2, y2, q, seen))
                assert all(
                    torch.isfinite(t).all()
                    for t in (actual.logits, actual.sound, actual.residual)
                )
            parts = net.loss_parts(actual, data, i, q, seen)
            loss = net.supervised(parts).sum()
            dx, dy = torch.autograd.grad(loss, (x, y))
            assert torch.isfinite(dx).all() and torch.isfinite(dy).all()
            assert (dx[:, :40].abs().sum((1, 2)) > 0).all() and (
                dy[:, :20].abs().sum((1, 2)) > 0
            ).all()
            for z, allowed in ((dx[:, 40:], s & 1), (dy[:, 20:], s & 2)):
                observed = z.abs().sum((1, 2)) > 0
                assert torch.all(observed == bool(allowed))
                grad += len(z)
            offset = actual.residual.detach().numpy().repeat(4, 2).repeat(4, 3)
            ref = v[:, 6 if s & 2 else 3, 4]
            truth = v[:, 7:11].reshape(len(v), 20, 32, 32, 3)[:, :16]
            error = (
                (ref[:, None].astype(float) - truth) / 255 + offset[..., None]
            ) ** 2
            precise = error.mean((2, 3, 4)) / 0.0025
            for target, score in (
                (precise[:, -1], parts[1]),
                (precise[:, :15].mean(1), parts[3]),
            ):
                diff = max(diff, float(np.abs(target - score.detach().numpy()).max()))
            count += len(x)
    if diff > 1e-12:
        raise ArithmeticError("image proxy")
    return {
        "requests": count,
        "gradient_checks": grad,
        "pixel_error": diff,
        "models": models,
        "programs": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (
                Path(__file__),
                *(Path(z.__file__) for z in (net, f, boundary, qvi_torch)),
            )
        },
    }


if __name__ == "__main__":
    out = run()
    print(out)
    path = HERE / "causal_v1.json"
    if path.exists():
        if json.loads(path.read_text()) != out:
            raise ArithmeticError("different result")
    else:
        with path.open("x") as dest:
            print(json.dumps(out, indent=2, sort_keys=True), file=dest)
