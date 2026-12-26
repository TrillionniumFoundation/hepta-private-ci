"""Interventions on forbidden inputs, exact RGB residuals and sparse gradients."""

import tempfile
from pathlib import Path

import adjoint
import numpy as np
import recursive_value as rv
import torch
from generator import VISUAL
from losses import continuous

from build_inputs import batch, fit, inputs, labels
from training_ieo import Process, dumps, identifier, load, trial


def fixture(n=32):
    g = np.random.default_rng(1692)
    return {
        "actor": np.repeat(np.arange(n // 4), 4),
        "wav": g.integers(-32768, 32768, size=(n, 21, 800), dtype=np.int16),
        "frames": g.integers(0, 256, size=(n, 21, 32, 32, 3), dtype=np.uint8),
    }


def grads(net, data, law, arm):
    _, _, u, w, _ = adjoint.fit_rule(net, data, law, arm)
    net.zero_grad(set_to_none=True)
    adjoint.replay(net, data, arm, w, u, chunk=9)

    def stack():
        return torch.cat([t.grad.flatten() for t in net.parameters()])

    a = stack()
    net.zero_grad(set_to_none=True)
    y, s = continuous(net, data)
    loss = (
        torch.dot(s, data["prob"]) if arm == "S" else -(y * torch.from_numpy(w)).sum()
    )
    loss.backward()
    b = stack()
    if not torch.allclose(a, b, atol=1e-14, rtol=1e-12):
        raise ArithmeticError("gradient")
    return float((a - b).abs().max())


def check():
    torch.set_num_threads(1)
    raw = fixture()
    const = fit(raw)
    x = inputs(raw, const)
    y = labels(raw)
    if set(y) != set(range(4)):
        raise ValueError("fixture support")
    twin = fixture()
    for k in ("wav", "frames"):
        twin[k][:, 16:] = 0
    assert np.array_equal(x, inputs(twin, const))
    assert not labels(twin).any()
    for k, grant in (("wav", 1), ("frames", 2)):
        twin = fixture()
        twin[k][:, 12:16] = 0
        z = inputs(twin, const)
        assert np.array_equal(labels(twin), y)
        assert np.array_equal((x != z).any((0, 2)), np.arange(3) == grant)
    law = rv.history(raw, rv.thresholds(raw))
    worst = rgb = 0.0
    for rep in ("A", "B"):
        b = batch(raw, const, rep)
        for kind in "HRF":
            model = Process(kind, 17)
            if kind == "H":
                common = {
                    k: p.detach()
                    for k, p in model.named_parameters()
                    if not k.startswith("core.")
                }
            assert all(
                torch.equal(p, common[k])
                for k, p in model.named_parameters()
                if k in common
            )
            for arm in "SE":
                worst = max(worst, grads(model, b, law, arm))
            with torch.no_grad():
                for rows, nodes, _, _, d in model(b["x"]):
                    slot = np.asarray(VISUAL)[nodes]
                    f = raw["frames"]
                    i = rows % len(f)
                    ref = f[i, 11 + slot * 4] if rep == "A" else const.template[None]
                    target = f[i][:, [20, 16, 17, 18, 19]]
                    err = (
                        ref[:, None].astype(float) - target
                    ) / 255 + d.numpy().repeat(4, 2).repeat(4, 3)[..., None]
                    truth = (err**2).mean((2, 3, 4))
                    pred = b["mse"][rows, slot] + (
                        d * (d + 2 * b["tile"][rows, slot])
                    ).mean((2, 3))
                    rgb = max(rgb, np.max(np.abs(truth - pred.numpy())).item())
                first = b["x"][:, 0]
                state, out = model.step(
                    first, torch.zeros(len(first), dtype=torch.long)
                )
                for p, q in zip(model.emit(state), out, strict=True):
                    assert torch.equal(p, q)
        with tempfile.TemporaryDirectory() as td:
            directory = Path(td)
            spec = trial(b, law, 17, rep, "H" if rep == "B" else "F", directory, 2, 1)
            for arm in ("parent", "S", "E"):
                load(directory, spec, arm)
    assert rgb < 1e-14
    return {"code": identifier(), "gradient_max": worst, "mse_max": rgb, "checks": 12}


if __name__ == "__main__":
    print(dumps(check()), end="")
