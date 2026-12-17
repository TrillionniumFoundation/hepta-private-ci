"""Deterministic cotangent checks; --numpy-only does not execute Torch checks."""
import argparse
from fractions import Fraction as F
import hashlib
import importlib.util
import itertools
import json
import math
from pathlib import Path
import platform
import time
import traceback

import numpy as np
import polynomial_cotangent as C

HERE = Path(__file__).resolve().parent
KERNEL_SHA = "595bf4a3f6d09cef24ec295e36cfeb5197b1177453630bfd537ec04fc26a29aa"
RESET_BLOB = "967abe62c1694a3c8deb4da3a173e0490dcb8a8f"
OLD = A = RESET = torch = None


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def need(condition, message):
    if not condition:
        raise AssertionError(message)


def close(actual, expected, atol=3e-13, rtol=3e-13):
    np.testing.assert_allclose(actual, np.asarray(expected, dtype=np.float64), atol=atol, rtol=rtol)


def rejects(fn, kind):
    try:
        fn()
    except kind:
        return
    raise AssertionError("expected " + kind.__name__)


def core_oracle():
    y = [F(-3, 4), F(0), F(1, 2), F(5, 4), F(3, 4)]
    c = [F(1, 5), F(-3, 10), F(2, 5), F(1, 10)]
    moments, weights = [], []
    for k in range(len(c)):
        moments.append(sum((math.prod(y[j] for j in indices)
                            for indices in itertools.combinations(range(5), k)), F(0))/math.comb(5, k))
    for i in range(5):
        others = [j for j in range(5) if j != i]
        weights.append(sum((c[k]*sum((math.prod(y[j] for j in indices)
            for indices in itertools.combinations(others, k-1)), F(0))/math.comb(5, k)
            for k in range(1, len(c))), F(0)))
    yf, cf = list(map(float, y)), list(map(float, c))
    actual = C.polynomial_mean_cotangents(yf, cf)
    close(actual["moments"], moments)
    close(actual["weights"], weights)
    close(actual["value"], sum(a*b for a, b in zip(c, moments)))
    g = np.array([[.1*i, (-1)**i*.2, 1.] for i in range(5)])
    reference = OLD.polynomial_mean_estimate(yf, g, cf)
    contracted = np.sum(actual["weights"][:, None]*g, axis=0)
    close(contracted, reference["gradient"])
    order = [4, 2, 0, 3, 1]
    permuted = C.polynomial_mean_cotangents(np.array(yf)[order], cf)
    close(permuted["weights"], actual["weights"][order])
    close(permuted["value"], actual["value"])
    return {"parameters_in_reference_only": 3, "max_contraction_error":
            float(np.max(np.abs(contracted-reference["gradient"])))}


def core_pathwise_difference():
    y, c = np.array([-.75, 0., .5, 1.25, .75]), [.2, -.3, .4, .1]
    actual = C.polynomial_mean_cotangents(y, c)
    numerical = np.empty(len(y))
    for i in range(len(y)):
        plus, minus = y.copy(), y.copy()
        plus[i] += 1e-6
        minus[i] -= 1e-6
        numerical[i] = (C.polynomial_mean_cotangents(plus, c)["value"]
                        - C.polynomial_mean_cotangents(minus, c)["value"])/2e-6
    close(numerical, actual["weights"], atol=2e-9, rtol=2e-8)
    return {"max_abs_finite_difference_error": float(np.max(np.abs(numerical-actual["weights"])))}


def core_own_sample_and_baseline():
    y, c = np.array([0., 1., 1., 0.]), [0., .4, 0., .1]
    result = C.polynomial_mean_cotangents(y, c)
    for i in range(len(y)):
        changed = y.copy()
        changed[i] += .37
        other = C.polynomial_mean_cotangents(changed, c)
        need(other["weights"][i] == result["weights"][i], "w_i must exclude its own sample")
    theta, baseline = .25, .75
    score = (y-theta)/(theta*(1-theta))
    close((y-baseline)*score, np.ones_like(y))
    law = np.sum(result["weights"]*(y-baseline)*score)
    reference = OLD.polynomial_mean_estimate(y, np.ones_like(y), c)
    close(law, reference["gradient"][0])
    return {"own_sample_invariance_cases": 4, "nonzero_baseline": baseline, "law_gradient": float(law)}


def core_domain_and_edges():
    close(C.polynomial_mean_cotangents([2.], [1., 3.])["weights"], [3.])
    close(C.polynomial_mean_cotangents([1., 2.], [3.])["weights"], [0., 0.])
    cases = [([], [1.]), ([[1., 2.]], [1.]), ([1.], []), ([1.], [[1.]]),
             ([1.], [1., 2., 3.]), ([float("nan")], [1.]), ([1.], [float("inf")])]
    for y, c in cases:
        rejects(lambda y=y, c=c: C.polynomial_mean_cotangents(y, c), ValueError)
    rejects(lambda: C.polynomial_mean_cotangents([1j], [1.]), TypeError)
    for y in ([1e308, 1e308], [1e-200, 1e-200]):
        rejects(lambda y=y: C.polynomial_mean_cotangents(y, [0., 0., 1.]), ArithmeticError)
    return {"invalid_cases": len(cases)+3, "constant_and_affine": "passed"}


def tensor(x, grad=False):
    return torch.tensor(x, dtype=torch.float64, device="cpu", requires_grad=grad)


def torch_pathwise_gradcheck():
    r = tensor([-.75, 0., .5, 1.25, .75], True)
    logp = torch.zeros_like(r)
    ok = torch.autograd.gradcheck(
        lambda reward: A.polynomial_law_value(reward, logp, [.2, -.3, .4, .1], .17),
        (r,), eps=1e-6, atol=2e-7, rtol=2e-6)
    need(ok, "ordinary reward-only gradcheck")
    return {"reward_only_gradcheck": True, "log_density_is_not_fixed_data_derivative": True}


def torch_exact_law():
    rows = []
    for p in (F(1, 4), F(2, 5)):
        total_value, total_grad = F(0), [F(0)]*3
        for xs in itertools.product((0, 1), repeat=4):
            theta, scale, shift = tensor(float(p), True), tensor(1.5, True), tensor(-.2, True)
            x = tensor(xs)
            reward = shift+scale*x
            logp = x*torch.log(theta)+(1-x)*torch.log1p(-theta)
            value = A.polynomial_law_value(reward, logp, [0., .4, 0., .1], .17)
            gradients = torch.autograd.grad(value, (theta, scale, shift))
            probability = p**sum(xs)*(1-p)**(4-sum(xs))
            total_value += probability*F.from_float(value.item())
            total_grad = [old+probability*F.from_float(g.item()) for old, g in zip(total_grad, gradients)]
        mean = F(-1, 5)+F(3, 2)*p
        slope = F(2, 5)+F(3, 10)*mean**2
        truth = F(2, 5)*mean+F(1, 10)*mean**3
        expected = [slope*F(3, 2), slope*p, slope]
        close(float(total_value), truth)
        close(list(map(float, total_grad)), expected)
        rows.append({"theta_exact": str(p), "worlds": 16, "max_gradient_error":
                     max(float(abs(a-b)) for a, b in zip(total_grad, expected))})
    return {"cases": rows, "baseline": .17}


def torch_fixed_gap_bridge():
    physical = (.15, .2, .7, .9, .8)
    p = [tensor(x, True) for x in physical]
    count = torch.tensor([0, 1, 2, 0, 3, 1], dtype=torch.int64)
    gap, nf = tensor([.1, .5, 1.4, 1.1, .7, 2.2]), count.to(torch.float64)
    voltage = p[3]-gap
    reward = (.55*torch.exp(-(voltage-.2)**2)
              + .45*torch.exp(-.1*(nf-1)**2-.3*(voltage+.1)**2))
    logp = RESET.fixed_gap_log_density(count, gap, *p)
    coefficients, baseline = [0., .4, 0., .1], .17
    value = A.polynomial_law_value(reward, logp, coefficients, baseline)
    actual = np.array([x.item() for x in torch.autograd.grad(value, p)])
    n, u = count.numpy(), gap.numpy()
    v = physical[3]-u
    first, second = np.exp(-(v-.2)**2), np.exp(-.1*(n-1)**2-.3*(v+.1)**2)
    r = .55*first+.45*second
    payoff = np.zeros((len(n), 5))
    payoff[:, 3] = -1.1*(v-.2)*first-.27*(v+.1)*second
    scores = RESET.reference.gap_log_density_score(n, u, *physical)["score"]
    sample_g = payoff+(r-baseline)[:, None]*scores
    expected = OLD.polynomial_mean_estimate(r, sample_g, coefficients)
    close(actual, expected["gradient"], atol=3e-12, rtol=3e-12)
    close(value.item(), expected["value"])
    need(abs(np.sum(C.polynomial_mean_cotangents(r, coefficients)["weights"]*payoff[:, 3])) > 1e-6,
         "fixture must distinguish missing dV/db")
    return {"physical_coordinates": 5, "max_gradient_error": float(np.max(np.abs(actual-expected["gradient"]))),
            "fixed_gap_and_dV_db": "verified"}


def torch_batch_axis():
    raw = np.array([[.1, .8, -.2, .4], [.5, -.1, .3, .9]])
    coefficients, baseline, errors = [.2, -.3, .4, .1], .17, []
    for transpose in (False, True):
        r, logp = tensor(raw, True), tensor(np.zeros_like(raw), True)
        rr, ll = (r.T, logp.T) if transpose else (r, logp)
        values = A.polynomial_law_value(rr, ll, coefficients, baseline, sample_dim=0 if transpose else -1)
        upstream = tensor([1.3, -.4])
        dr, dl = torch.autograd.grad((values*upstream).sum(), (r, logp))
        for i in range(2):
            result = C.polynomial_mean_cotangents(raw[i], coefficients)
            want_r = upstream[i].item()*result["weights"]
            want_l = want_r*(raw[i]-baseline)
            close(values[i].item(), result["value"])
            for actual, expected in ((dr[i].numpy(), want_r), (dl[i].numpy(), want_l)):
                close(actual, expected)
                errors.append(float(np.max(np.abs(actual-expected))))
    return {"noncontiguous_and_negative_axis": True, "max_vjp_error": max(errors)}


def torch_rejections():
    r, lp = tensor([.1, .3, .5, .7], True), tensor([-.2, -.4, -.3, -.7], True)
    value = A.polynomial_law_value(r**2, lp, [0., .4, 0., .1])
    rejects(lambda: torch.autograd.grad(value, (r, lp), create_graph=True), RuntimeError)
    cases = [(lambda: A.polynomial_law_value(r.float(), lp, [1.]), TypeError),
             (lambda: A.polynomial_law_value(r, lp[:2], [1.]), ValueError),
             (lambda: A.polynomial_law_value(r, lp, tensor([1.], True)), ValueError),
             (lambda: A.polynomial_law_value(r, lp, [1.], tensor(.1)), TypeError),
             (lambda: A.polynomial_law_value(r, lp, [1.], float("nan")), ValueError),
             (lambda: A.polynomial_law_value(r, lp, [1.], sample_dim=1), ValueError),
             (lambda: A.polynomial_law_value(r, lp, []), ValueError),
             (lambda: A.polynomial_law_value(r, lp, [1.]*6), ValueError),
             (lambda: A.polynomial_law_value(tensor([]), tensor([]), [1.]), ValueError)]
    for fn, kind in cases:
        rejects(fn, kind)
    return {"higher_order_rejected": True, "invalid_inputs_rejected": len(cases)}


def main():
    global OLD, A, RESET, torch
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--numpy-only", action="store_true")
    parser.add_argument("--reference-kernel", type=Path, default=HERE.parent/"polynomial_moments"/"polynomial_moments.py")
    parser.add_argument("--reset-adapter", type=Path, default=HERE.parent.parent/"renewal"/"torch_adapter_20261216"/"adapter.py")
    args = parser.parse_args()
    started, checks = time.perf_counter(), []
    paths = [Path(__file__), Path(C.__file__), HERE/"torch_polynomial.py", args.reference_kernel]
    failure = None
    try:
        need(hashlib.sha256(args.reference_kernel.read_bytes()).hexdigest() == KERNEL_SHA, "frozen kernel hash")
        OLD = load_module(args.reference_kernel, "_frozen_polynomial_reference")
        functions = [core_oracle, core_pathwise_difference, core_own_sample_and_baseline, core_domain_and_edges]
        if not args.numpy_only:
            import torch
            import torch_polynomial as A
            torch.set_num_threads(1)
            raw = args.reset_adapter.read_bytes()
            need(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest() == RESET_BLOB, "frozen reset adapter hash")
            RESET = load_module(args.reset_adapter, "_frozen_reset_torch_reference")
            paths += [args.reset_adapter, RESET._REFERENCE_PATH]
            functions += [torch_pathwise_gradcheck, torch_exact_law, torch_fixed_gap_bridge, torch_batch_axis, torch_rejections]
        for fn in functions:
            try:
                checks.append({"name": fn.__name__, "status": "passed", "metrics": fn()})
            except Exception:
                checks.append({"name": fn.__name__, "status": "failed", "traceback": traceback.format_exc()})
    except Exception:
        failure = traceback.format_exc()
    ok = failure is None and bool(checks) and all(row["status"] == "passed" for row in checks)
    report = {"status": "passed" if ok else "failed", "scope": "deterministic polynomial cotangent engineering",
              "torch_executed": not args.numpy_only and torch is not None and failure is None,
              "scientific_trial": False, "training_updates": 0, "random_draws": 0,
              "python": platform.python_version(), "numpy": np.__version__, "torch": getattr(torch, "__version__", None),
              "wall_seconds": time.perf_counter()-started, "failure": failure,
              "source_sha256": {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths if p.is_file()},
              "checks": checks}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
