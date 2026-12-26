"""Compare all-analytic label fitting with a matched, rerun 240-step AdamW baseline."""

from pathlib import Path
import sys
import numpy as np
from scipy.optimize import minimize
import torch
from soft_record import encode
from direct_pairs import BOX, fit, predict, box2
from shd_reversible import SEEDS, inputs, trial, save
from relation_data import sha
from relation_results import read, check
from vocab_model import timer, digest

ARMS = ["full", "no_phase", "no_option", "direct", "random", "raw", "bp"]


def scipy_reference():
    gen = torch.Generator().manual_seed(713)
    z = torch.randn((112, 2, 2), generator=gen)
    h = z @ z.transpose(1, 2) + torch.eye(2) * 0.001
    b = torch.randn((len(z), 2), generator=gen)
    t, kkt = box2(h, b)
    errors = []
    for H, u, c in zip(h.numpy(), b.numpy(), t.numpy(), strict=True):

        def fn(x):
            return 0.5 * x @ H @ x - x @ u

        r = minimize(
            fn,
            np.zeros(2),
            jac=lambda x: H @ x - u,
            method="SLSQP",
            bounds=[(-BOX, BOX)] * 2,
            options={"maxiter": 200, "ftol": 1e-13},
        )
        assert r.success
        errors.append([float(np.max(abs(c - r.x))), abs(fn(c) - r.fun)])
    error = np.max(errors, axis=0)
    assert error[0] < 1e-5 and error[1] < 1e-10
    return dict(n=len(z), error=error.tolist(), kkt=kkt)


def check_model(z):
    x, w, head = z
    tensors = ([x] if x is not None else []) + w + list(head)
    assert all(
        not p.requires_grad and p.grad_fn is None and torch.isfinite(p).all()
        for p in tensors
    )
    return dict(
        parameters=sum(p.numel() for p in tensors),
        signature=[digest(p) for p in tensors],
    )


@torch.no_grad()
def direct(arm, seed, train, dev, ev):
    clock = {}
    with timer(clock, "fit"):
        weights, report = fit(*train, arm, seed)
    stored = check_model(weights)

    def evaluate(batch):
        x, y = batch[:2]
        values = torch.cat([predict(a, weights, arm) for a in x.split(128)])
        choices = values.argmax(1)
        assert torch.isfinite(values).all()
        return (
            dict(
                hits=int((choices == y).sum()),
                n=len(choices),
                prediction=encode(choices.numpy().astype("u1")),
            ),
            values,
        )

    with timer(clock, "valid"):
        valid, v = evaluate(dev)
    with timer(clock, "test"):
        result, t = evaluate(ev)
    wire = {}
    if arm in ["full", "no_phase", "no_option", "random"]:
        with timer(clock, "replay"):
            ix = torch.arange(0, len(dev[0]), 29)
            actual = predict(dev[0][ix], weights, arm, True)
            err = float((actual - v[ix]).abs().max())
            assert err < 1.0e-8 and torch.equal(v[ix].argmax(1), actual.argmax(1))
            wire = dict(n=len(ix), max_error=err)
    return dict(
        arm=arm,
        seed=seed,
        report=report,
        valid=valid,
        test=result,
        stored=stored,
        clock=clock,
        wire=wire,
    )


def run(path, dest):
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    d = read("shd_rev_index.json")
    check(d["sources"])
    data = inputs(path)
    sources = [
        "SHD_DIRECT_PLAN.md",
        "direct_trial.py",
        "direct_pairs.py",
        "shd_reversible.py",
        "shd_rev_index.json",
        "quote_inverse.py",
        "quote_newton.py",
        "../quotes.py",
        "abandonment.py",
    ]
    fixed = dict(
        sources={p: sha(p) for p in sources},
        arms=ARMS,
        seeds=SEEDS,
        torch=str(torch.__version__),
        reference=scipy_reference(),
    )
    records = read(dest) if dest.exists() else dict(fixed=fixed, rows=[])
    assert records["fixed"] == fixed
    print(fixed["reference"], flush=True)
    j = 0
    for step, seed in enumerate(SEEDS):
        start = [0, 3, 6][step]
        for arm in ARMS[start:] + ARMS[:start]:
            if j < len(records["rows"]):
                assert (records["rows"][j]["seed"], records["rows"][j]["arm"]) == (
                    seed,
                    arm,
                )
            else:
                if arm == "bp":
                    q = trial("physical", seed, *data)
                    previous = read(f"shd_rev_{seed}_physical.json")
                    assert all(q[k] == previous[k] for k in ("order", "init", "mixer"))
                    q["original_same"] = (
                        q["test"]["prediction"] == previous["test"]["prediction"]
                    )
                    q["arm"] = "bp"
                else:
                    q = direct(arm, seed, *data)
                print(seed, arm, q["test"]["hits"], flush=True)
                records["rows"].append(q)
                save(dest, records)
            j += 1


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
