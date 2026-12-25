"""Recover actual messages and weights. Sample the physical cycles independently."""

import argparse
from pathlib import Path
import json
import numpy as np
import torch
import restart_wire as w
from restart import scalar, participation
from restart_box import run as validate_box
from check_nominal import direct


def compare():
    t, o, b, r, l, low, hi, v, _, _ = w.constants()
    a = torch.linspace(-4, 4, 177, dtype=torch.double, requires_grad=True)
    y = w.boundary(a)
    c, p = w.prices(y)
    ex = []
    for k, d in enumerate(a.detach().numpy()):
        j = scalar(w.A0 + w.SPAN * np.tanh(d), b, w.WIDTH)
        op = t.contract(j)
        row = direct(op, np.array([np.log(v / op.B)]))[0]
        ex.append([op.B, row[1], row[2]])
    diff = np.max(np.abs(torch.stack([y, c, p], 1).detach().numpy() - ex), 0)
    assert max(diff) < 1e-11
    u = torch.autograd.grad(w.normalize(y).sum(), a)[0]
    eta = participation(
        w.incentive(a).detach().numpy() + b * w.reserve(w.incentive(a)).detach().numpy(), w.WIDTH
    )
    true = (1 - b) * eta / (1 - b * eta) * (1 - np.tanh(a.detach().numpy()) ** 2)
    err = max(abs(u.numpy() - true))
    assert err < 1e-13
    edge = w.WIDTH * (1 - b / 2)
    corners = torch.tensor([0.0, edge], dtype=torch.double, requires_grad=True)
    left = w.reserve(corners)
    slopes = torch.autograd.grad(left.sum(), corners)[0]
    assert abs(slopes[0]) < 1e-12 and abs(slopes[1] - 1 / (1 - b)) < 1e-12
    for invalid in (t.base, t.base + t.slope * (hi + 0.00001), float("nan")):
        try:
            w.drive(torch.tensor(invalid, dtype=torch.double))
        except ValueError:
            continue
        raise AssertionError("accepted an unreachable absolute boundary")
    return dict(reference=diff.tolist(), slope=err, corners=slopes.tolist())


def gradients():
    torch.manual_seed(328)

    def rd(*s):
        return torch.randn(*s, dtype=torch.double) * 0.22

    x = rd(3, 9, 5)
    w0, w1, b0, b1 = rd(5, 4), rd(4, 2), rd(4), rd(2)
    A = rd(3, 9, 2)

    def layers(x, u, v, l, h):
        p = w.recurrence(x @ u + l)[0]
        q = w.recurrence(w.normalize(p) @ v + h)[0]
        return p, q

    def loss(*args):
        _, q = layers(*args)
        return ((w.normalize(q) - A) ** 2).sum()

    inputs = [r.requires_grad_() for r in (x, w0, w1, b0, b1)]
    g = torch.autograd.grad(loss(*inputs), inputs)
    errors = []
    for j in range(24):
        path = [rd(*u.shape) for u in inputs]

        def val(s):
            return float(loss(*[v.detach() + s * d for v, d in zip(inputs, path)]))

        step = 1e-4
        numerical = (val(-2 * step) - 8 * val(-step) + 8 * val(step) - val(2 * step)) / (12 * step)
        analytic = sum(float((a * d).sum()) for a, d in zip(g, path))
        errors.append(abs(numerical - analytic))
    assert max(errors) < 1e-6
    J = torch.autograd.functional.jacobian(
        lambda v: w.normalize(w.recurrence(v[:, None])[0])[:, 0], rd(28)
    )
    assert J.triu(1).count_nonzero() == 0 and J.diag().min() > 0
    with torch.no_grad():
        p, q = layers(*inputs)
        u, l, r0 = w.write(x, p)
        v, h, r1 = w.write(w.normalize(p), q)
        fit = max(
            float((old - cur).abs().max()) for old, cur in zip((w0, w1, b0, b1), (u, v, l, h))
        )
        assert r0 == 6 and r1 == 5 and fit < 1e-9
        hold = rd(20, 15, 5)
        f = layers(hold, w0, w1, b0, b1)[1]
        e = layers(hold, u, v, l, h)[1]
        test = float((w.normalize(f) - w.normalize(e)).abs().max())
        assert test < 1e-8
        bad = q.clone()
        bad[0, 0, 0] += 1e-5
        try:
            w.write(w.normalize(p), bad)
        except ValueError as err:
            assert str(err) == "inconsistent shared affine constraints"
        else:
            raise AssertionError("unsatisfiable targets")
    return dict(
        directions=len(errors),
        maximum=max(errors),
        diagonal=[float(J.diag().min()), float(J.diag().max())],
        rank=[r0, r1],
        weight=fit,
        unseen=test,
    )


def encoded(msg, x, kind, center):
    t, o, b, r, l, lo, hi, *_ = w.constants()
    code = w.normalize(msg) if center else msg
    z = code.to(kind).double()
    test = w.denormalize(z) if center else z
    # Reject each illegal symbol before reading its inverse.
    R = (test - t.base) / t.slope
    ok = (R > lo) & (R < hi)
    delta = (test - msg).abs()
    changed = torch.where(ok, test, msg)
    # For errors among legal symbols use a full common prefix of legal frames.
    prefix = ok.int().cumprod(-2).bool()
    value = w.inverse(changed)
    diff = (x - value).abs()
    err = float(diff[prefix].max()) if prefix.any() else None
    certified = bool(ok.all())
    return dict(
        rejected=int((~ok).sum()),
        prefix=int(prefix.sum()),
        max_message=float(delta.max()),
        prefix_error=err,
        all_reachable=certified,
    )


def paths(count):
    torch.manual_seed(97381)
    raw = torch.rand(count, 8, dtype=torch.double) * 2 - 1
    batch = torch.cat((raw, 3 * raw, 6 * raw), 1)
    msg, state = w.recurrence(batch)
    y = w.inverse(msg)
    # Compare at same vector width, including reuse of nonzero carry.
    j = count // 3
    first, h = w.recurrence(batch[:j])
    last, s = w.recurrence(batch[j:], carry=h)
    assert torch.equal(msg, torch.cat([first, last]))
    assert all(torch.equal(t, z) for t, z in zip(state, s))
    docs = []
    for a, x, u, q in zip((1, 3, 6), batch.split(8, 1), msg.split(8, 1), y.split(8, 1)):
        err = float((q - x).abs().max())
        assert err < 2e-7
        reports = {
            str(t).split(".")[-1] + ("_z" if c else "_B"): encoded(u, x, t, c)
            for t in (torch.float32, torch.float16, torch.bfloat16)
            for c in (False, True)
        }
        docs.append(dict(bound=a, total=x.numel(), error=err, precision=reports))
    return docs


def renewals(total):
    rng = np.random.default_rng(22773)
    state, op, b, *_ = w.constants()
    x = w.DIST
    h = np.exp(-op.gamma * x)
    assert op.mu < 0
    docs = []
    for d in (-2, -0.5, 0, 0.8):
        a = w.A0 + w.SPAN * np.tanh(d)
        r = scalar(a, b, w.WIDTH)
        price = state.contract(r)
        p = float(participation(a + b * r, w.WIDTH)) * w.PROB
        T = 5.0
        expected_time = sum(
            p**n * op.hit(T - n * w.GAP, x * (n + 1), 0) for n in range(int(T / w.GAP))
        )
        expected = np.array([1 / (1 - p), h / (1 - p * state.discount * h), expected_time])
        active = np.arange(total)
        timing = np.zeros(total)
        obs = np.zeros((3, total))
        while len(active):
            passage = rng.wald(x / (-op.mu), x * x / op.var, size=len(active))
            timing[active] += passage
            obs[0, active] += 1
            obs[1, active] += np.exp(-op.p.r * timing[active])
            obs[2, active] += timing[active] <= T
            # Draw actual costs and the extension event independently.
            budget = rng.uniform(0, w.WIDTH, size=len(active))
            go = (budget < a + b * r) & (rng.random(len(active)) < w.PROB)
            active = active[go]
            timing[active] += w.GAP
        errors = obs.std(1, ddof=1) / np.sqrt(total)
        z = (obs.mean(1) - expected) / errors
        assert abs(z).max() < 6
        docs.append(
            dict(
                d=d,
                boundary=price.B,
                repeat=p,
                expected=expected.tolist(),
                empirical=obs.mean(1).tolist(),
                se=errors.tolist(),
                z=z.tolist(),
                paths=total,
            )
        )
    return docs


def run(full):
    torch.set_num_threads(1)
    ref = json.loads(Path("restart_box.json").read_text())
    box = validate_box(128 if full else 16)
    for term in ("release", "response", "feedback", "lower", "upper", "center", "scale"):
        assert max(abs(np.array(ref[term]) - box[term])) < 1e-13
    if full:
        assert ref == box
    assert ref["lipschitz"][1] < 0.518 and ref["inverse_prefactor"][1] < 20.83
    checks = compare()
    print(checks, flush=True)
    dual = gradients()
    print(dual, flush=True)
    result = paths(4096 if full else 96)
    print(result[:1], flush=True)
    counts = renewals(400000 if full else 30000)
    return dict(reference=checks, gradients=dual, paths=result, counts=counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--full", action="store_true")
    a = parser.parse_args()
    results = run(a.full or a.save)
    path = Path("restart_wire.json")
    if a.save:
        path.write_text(json.dumps(results, allow_nan=False, indent=2) + "\n")
    else:
        old = json.loads(path.read_text())
        assert old["gradients"]["maximum"] < 1e-6 and old["gradients"]["weight"] < 1e-9
        for t in old["paths"]:
            assert t["total"] == 32768 and t["error"] < 2e-7
            for v in t["precision"].values():
                assert v["rejected"] + v["prefix"] <= t["total"]
                assert v["all_reachable"] == (v["rejected"] == 0)
        for r in old["counts"]:
            assert r["paths"] == 400000
            z = (np.array(r["empirical"]) - r["expected"]) / r["se"]
            assert np.allclose(z, r["z"]) and abs(z).max() < 6
        if a.full:
            for v, u in zip(old["paths"], results["paths"]):
                for name, q in v["precision"].items():
                    assert q["rejected"] == u["precision"][name]["rejected"]
