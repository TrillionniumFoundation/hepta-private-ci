"""Physical terminal masses, their shortcut, and a matched scalar-attractor baseline."""

import numpy as np
import torch
import roll_mass as rm
from roll_phase import run
from roll_switch import read
from roll_mass_fit import PAIRS, PATHS, TRAIN


def physical():
    gen = torch.Generator().manual_seed(8364)

    def sample(*shape):
        return 2 * torch.rand(*shape, dtype=torch.double, generator=gen) - 1

    logits = sample(2, 3, 5).requires_grad_()
    old, new = sample(2, 5, 2).requires_grad_(), sample(2, 5, 2).requires_grad_()
    p = logits.softmax(-1)
    y = p @ ((new + 1) / 2)
    noise = sample(2, 4104, 3, 2) * 0.2
    coeff = sample(*y.shape)

    def grad(item):
        return torch.autograd.grad(
            (coeff * item).sum(), (logits, old, new), retain_graph=True, allow_unused=True
        )

    ref = grad(y)
    for k in (0, 8, 64, 512, 4096):
        pop = rm.rollout(p, new, noise[:, : 8 + k], old=old, chunk=23)
        got = rm.read(pop)
        torch.testing.assert_close(got, y, atol=1e-13, rtol=1e-13)
        a, b, c = grad(got)
        torch.testing.assert_close(a, ref[0])
        torch.testing.assert_close(c, ref[2])
        assert b.abs().max() == 0
        expected = 0.999**k
        mixed = rm.read(rm.mix(pop, 0.001, k))
        torch.testing.assert_close(mixed, 0.5 + expected * (y - 0.5))
        torch.testing.assert_close(grad(mixed)[0], expected * ref[0])
        print(k, float(a.abs().max()), expected)
    # Same detector after a fresh four-frame command from every old history.
    mass, z = pop
    for sign in (1, -1, -1, 1):
        control = z.new_full((z.shape[1], 4, z.shape[-1]), 7.0 * sign)
        z = run(control, z, gain=9.0)[1]
        out = rm.read(rm.Population(mass, z))
        torch.testing.assert_close(out, torch.full_like(y, (1 + sign) / 2))
    # Zero drive loses sensitivity, irrespective of the stored weights.
    fail = rm.rollout(p, new, torch.zeros_like(noise[:, :8]), old=old, strength=0.0)
    torch.testing.assert_close(rm.read(fail), torch.full_like(y, 0.5))
    assert grad(rm.read(fail))[0].abs().max() < 1e-14
    # Physical state derivatives also vanish on the locked plateaus.
    obs = noise[:, :13].clone().requires_grad_()
    locked = rm.rollout(p, new, obs, old=old)
    assert torch.autograd.grad(rm.read(locked).sum(), obs)[0].abs().max() == 0
    for bad in (p * 2, p - 1, p * float("nan")):
        try:
            rm.marginal(bad, new)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid mass")


def experiments():
    docs = [read("roll_mass_fit_" + str(i)) for i in range(5)]
    for path in PATHS:
        print(path)
        for i, doc in enumerate(docs):
            entry = doc[path]
            assert entry["seed"] == read(f"roll_bits_{i}")["seed"]
            for local, atom in PAIRS:
                left, right = [entry["rows"][k] for k in (local, atom)]
                assert max(entry["errors"][atom].values()) < 1e-8
                assert left["selection"] == right["selection"]
                assert left["fair"] == right["fair"]
            if path == "raw":
                before = read(f"roll_bits_{i}")["rows"]
                for k in ("corrected", "local", "end64"):
                    assert before[k]["fair"] == entry["rows"][k]["fair"]
        for key in ("corrected", *TRAIN):
            rows = [d[path]["rows"][key] for d in docs]
            a = np.array([x["fair"] for x in rows])
            assert a.shape == (5, 2, 151) and (a >= 0).all() and (a <= 6).all()
            duration = np.median([x["seconds"] for x in rows])
            grad = 0
            if key in TRAIN:
                g = np.array([x["grad"] for x in rows])
                assert g.shape == (5, 72, 2) and np.isfinite(g).all()
                grad = np.median(g[:, :, 1])
            print(key, a.mean() / 6, np.mean([x["nll"] for x in rows]), duration, grad)
    for power in (1, 64):
        baseline = None
        for dtype in (32, 64):
            d = read(f"roll_mass_av_{dtype}_{power}")
            assert d["words"] == 20 * 1812 * 8 and d["mass_error"] < 1e-6
            for delay in (0, 64, 512, 4096):
                row = d["rows"][str(delay)]
                assert row["lim"][0] >= 0.25 and row["lim"][1] <= -0.22
                assert row["near"] == (10 if (dtype, power) == (64, 64) else 0)
                assert row["changed"] == 0 and row["hits"] == row["copied"]
                assert row["error"] < (2e-6 if dtype == 32 else 1e-12)
                if baseline is None:
                    baseline = row["digest"]
                assert baseline == row["digest"]


if __name__ == "__main__":
    torch.set_num_threads(1)
    physical()
    experiments()
