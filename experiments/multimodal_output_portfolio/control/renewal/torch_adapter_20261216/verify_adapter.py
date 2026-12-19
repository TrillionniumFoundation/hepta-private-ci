"""Deterministic engineering checks; no RNG, data download, or scientific trial."""
import argparse
import hashlib
import json
import platform
import time
import traceback
from pathlib import Path

import numpy as np
import torch
import adapter as A

PHYSICAL = (.15, .2, .7, .9, .8)


def tensor(x):
    return torch.tensor(x, dtype=torch.float64, device="cpu")


def physical():
    return [tensor(x).requires_grad_() for x in PHYSICAL]


def array(x):
    return x.detach().numpy()


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def rejects(fn, kind):
    try:
        fn()
    except kind:
        return
    raise AssertionError("expected " + kind.__name__)


def fixed_density():
    n, u, p = torch.tensor([0, 1, 3]), tensor([.05, .7, 1.4]), physical()
    ok = torch.autograd.gradcheck(
        lambda *q: A.fixed_gap_log_density(n, u, *q), tuple(p),
        eps=1e-6, atol=2e-6, rtol=2e-5, check_undefined_grad=True)
    require(ok, "density gradcheck failed")
    return {"physical_coordinates": 5, "branches": 2}


def broadcast_density():
    n = torch.tensor([[0], [1], [2]])
    u = tensor([[.08, .32], [1.3, .5], [.45, 1.4]])
    w = tensor([[.7, -.3], [1.2, .5], [-.4, 1.1]])
    p = [tensor(x).requires_grad_() for x in
         ([[-.1, .2]], .25, [.55, .8], .9, [[.7, 1.1]])]
    grads = torch.autograd.grad((A.fixed_gap_log_density(n, u, *p) * w).sum(), p)
    base, errors = [array(x).copy() for x in p], []
    for j, x in enumerate(base):
        numerical = np.zeros_like(x)
        for index in np.ndindex(x.shape):
            plus, minus = [q.copy() for q in base], [q.copy() for q in base]
            plus[j][index] += 1e-6
            minus[j][index] -= 1e-6
            hi = A.reference.gap_log_density_score(array(n), array(u), *plus)["log_density"]
            lo = A.reference.gap_log_density_score(array(n), array(u), *minus)["log_density"]
            numerical[index] = np.sum((hi - lo) * array(w)) / 2e-6
        np.testing.assert_allclose(array(grads[j]), numerical, atol=3e-7, rtol=3e-6)
        errors.append(float(np.max(np.abs(array(grads[j]) - numerical))))
    return {"max_abs_finite_difference_error": max(errors), "broadcast_shapes": [list(x.shape) for x in p]}


def supplied_base_sampling():
    z, e, p = tensor([-1.2, 0., .8]), tensor([.2, 1., 2.5]), physical()
    got = A.sample_fixed_gap_from_base(z, e, *p)
    want = A.reference.sample_from_base(array(z), array(e), *PHYSICAL)
    for key in ("count", "gap"):
        np.testing.assert_array_equal(array(got[key]), want[key])
        require(not got[key].requires_grad, "sample coordinate must be detached")
    voltage = p[3] - got["gap"]
    db = torch.autograd.grad(voltage.sum(), p[3])[0].item()
    require(db == 3., "reconstructed voltage lost dV/db=1")
    return {"fixture_points": 3, "reconstructed_barrier_derivative": db}


def entropic_reference():
    n = torch.tensor([0, 1, 2, 0, 3, 1])
    u = tensor([.1, .5, 1.4, 1.1, .7, 2.2])
    nf = n.to(torch.float64)
    scores = A.reference.gap_log_density_score(array(n), array(u), *PHYSICAL)["score"]
    v = PHYSICAL[3] - array(u)
    a, b = np.exp(-(v-.2)**2), np.exp(-.1*(array(n)-1)**2-.3*(v+.1)**2)
    reward = .55*a + .45*b
    payoff = np.zeros((6, 5))
    payoff[:, 3] = -1.1*(v-.2)*a - .27*(v+.1)*b
    gradient_errors, value_errors = [], []
    for eta in (0., 1e-12, .7, 3.):
        p = physical()
        voltage = p[3] - u
        r = (.55*torch.exp(-(voltage-.2)**2)
             + .45*torch.exp(-.1*(nf-1)**2-.3*(voltage+.1)**2))
        logp = A.fixed_gap_log_density(n, u, *p)
        value = A.entropic_law_value(r, logp, eta, baseline=.25)
        grad = np.array([x.item() for x in torch.autograd.grad(value, p)])
        expected = A.reference.entropic_score_estimate(reward, payoff, scores, eta, baseline=.25)
        np.testing.assert_allclose(grad, expected["gradient"], atol=5e-11, rtol=5e-11)
        np.testing.assert_allclose(value.item(), expected["value"], atol=5e-11, rtol=5e-11)
        gradient_errors.append(float(np.max(np.abs(grad-expected["gradient"]))))
        value_errors.append(abs(value.item()-expected["value"]))
    return {"max_abs_gradient_error": max(gradient_errors), "max_abs_value_error": max(value_errors), "eta_cases": 4}


def missing_barrier_payoff_control():
    n, u = torch.tensor([0, 1, 2, 0, 3, 1]), tensor([.1, .5, 1.4, 1.1, .7, 2.2])
    nf = n.to(torch.float64)
    differences = []
    for eta in (0., .7):
        grads = []
        for omit in (False, True):
            p = physical()
            barrier = p[3].detach() if omit else p[3]
            reward = .35*nf + .4*(barrier-u)
            value = A.entropic_law_value(
                reward, A.fixed_gap_log_density(n, u, *p), eta, baseline=.25)
            grads.append(torch.autograd.grad(value, p[3])[0].item())
        differences.append(grads[0]-grads[1])
    np.testing.assert_allclose(differences, [.4, .4], atol=1e-12, rtol=1e-12)
    return {"missing_dV_db_gradient_error": differences}


def batched_ce_axis():
    r = tensor([[.1, .8, -.2], [.5, -.1, .3]]).requires_grad_()
    logp = tensor([[-.2, -.4, -.7], [-.8, -.1, -.6]]).requires_grad_()
    upstream = tensor([1.3, -.4])
    values = A.entropic_law_value(r, logp, .7, baseline=.25, sample_dim=-1)
    dr, dl = torch.autograd.grad((values*upstream).sum(), (r, logp))
    max_error = 0.
    for i in range(2):
        payoff = A.reference.entropic_score_estimate(array(r[i]), np.eye(3), np.zeros((3, 3)), .7, baseline=.25)
        law = A.reference.entropic_score_estimate(array(r[i]), np.zeros((3, 3)), np.eye(3), .7, baseline=.25)
        for actual, expected in ((array(dr[i]), payoff["gradient"]*upstream[i].item()),
                                 (array(dl[i]), law["gradient"]*upstream[i].item())):
            np.testing.assert_allclose(actual, expected, atol=1e-12, rtol=1e-12)
            max_error = max(max_error, float(np.max(np.abs(actual-expected))))
        np.testing.assert_allclose(values[i].item(), payoff["value"], atol=1e-12, rtol=1e-12)
    return {"sample_dim": -1, "batch_rows": 2, "max_abs_gradient_error": max_error}


def higher_order_rejection():
    n, u, p = torch.tensor([0, 1]), tensor([.1, 1.2]), physical()
    value = A.fixed_gap_log_density(n, u, *p).sum()
    rejects(lambda: torch.autograd.grad(value, p, create_graph=True), RuntimeError)
    r, logp = tensor([.1, .3]).requires_grad_(), tensor([-.2, -.8]).requires_grad_()
    value = A.entropic_law_value(r**2, logp, .7)
    rejects(lambda: torch.autograd.grad(value, (r, logp), create_graph=True), RuntimeError)
    return {"explicit_create_graph_rejections": 2}


def domain_rejections():
    p, n, u = physical(), torch.tensor([0, 1]), tensor([.1, 1.2])
    density = lambda count, gap, q=p: A.fixed_gap_log_density(count, gap, *q)
    bad = []
    bad.extend([(lambda: density(n.to(torch.float64), u), TypeError),
                (lambda: density(n, u.float()), TypeError),
                (lambda: density(n, u.clone().requires_grad_()), ValueError),
                (lambda: density(torch.tensor([-1, 1]), u), ValueError),
                (lambda: density(n, tensor([0., 1.2])), ValueError),
                (lambda: density(n, tensor([.1, PHYSICAL[3]])), ValueError),
                (lambda: density(n, tensor([.1, float("nan")])), ValueError)])
    for index, replacement in ((0, .9), (2, 0.), (3, 0.), (4, 0.)):
        q = p.copy()
        q[index] = tensor(replacement)
        bad.append((lambda q=q: density(n, u, q), ValueError))
    r, logp = tensor([.1, .2]), tensor([-.2, -.3])
    bad.extend([(lambda: A.entropic_law_value(r, logp, -.1), ValueError),
                (lambda: A.entropic_law_value(r, logp, tensor(.1)), TypeError),
                (lambda: A.entropic_law_value(r, logp, .1, baseline=tensor(0.)), TypeError),
                (lambda: A.entropic_law_value(r, logp, .1, sample_dim=1), ValueError),
                (lambda: A.entropic_law_value(tensor([.1, .3]), logp,
                     float.fromhex("0x0.0000000000001p-1022")), ArithmeticError),
                (lambda: A.entropic_law_value(tensor([1e-200, 3e-200]), logp, 1e-200), ArithmeticError),
                (lambda: A.sample_fixed_gap_from_base(r.requires_grad_(), tensor([1., 2.]), *p), ValueError)])
    for fn, kind in bad:
        rejects(fn, kind)
    return {"invalid_inputs_rejected": len(bad)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(1)
    started, checks = time.perf_counter(), []
    for fn in (fixed_density, broadcast_density, supplied_base_sampling, entropic_reference,
               missing_barrier_payoff_control, batched_ce_axis, higher_order_rejection, domain_rejections):
        try:
            checks.append({"name": fn.__name__, "status": "passed", "metrics": fn()})
        except Exception:
            checks.append({"name": fn.__name__, "status": "failed", "traceback": traceback.format_exc()})
    paths = [Path(__file__), Path(A.__file__), A._REFERENCE_PATH]
    bindings = {str(x.name): hashlib.sha256(x.read_bytes()).hexdigest() for x in paths}
    ok = all(x["status"] == "passed" for x in checks)
    report = dict(status="passed" if ok else "failed", scope="deterministic CPU/F64 engineering fixtures",
                  scientific_trial=False, training_updates=0, gpu_used=False, reference_git_blob=A.REFERENCE_BLOB,
                  python=platform.python_version(), numpy=np.__version__, torch=torch.__version__,
                  wall_seconds=time.perf_counter()-started, sha256=bindings, checks=checks)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    rendered = json.dumps(report, indent=2, allow_nan=False) + "\n"
    args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
