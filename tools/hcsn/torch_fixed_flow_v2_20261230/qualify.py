"""Frozen synthetic qualification of the optional fixed-grid autograd entry.

Independent fixed-product reference: existing SciPy expm_frechet recursion.
Continuous-time DOP853 is used only for two predeclared commuting controls.
No fitting, optimizer, private input, architecture comparison or new dataset.
"""
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import platform
import resource
import time

BOOT_WALL, BOOT_CPU = time.perf_counter(), time.process_time()
import numpy as np
import scipy
from scipy.integrate import solve_ivp
import torch

from tools.hcsn.time_ordered_flow_20261230 import flow, sensitivity
from . import operator, phi_controls
from .operator import direction_metadata, generator_from_rates, propagate

HERE = Path(__file__).resolve().parent
P = json.loads((HERE / "PROTOCOL.json").read_text())


def tensor(value, *, grad=False):
    return torch.tensor(value, dtype=torch.float64, requires_grad=grad)


def exact_vector(values):
    return tuple(F(float(x)) for x in values)


def exact_generator(rates):
    rows = [[F(float(x)) for x in row] for row in rates]
    for i, row in enumerate(rows):
        row[i] = -sum((x for j, x in enumerate(row) if i != j), F())
    return tuple(tuple(row) for row in rows)


def off(values):
    values = np.asarray(values, dtype=np.float64).copy()
    np.fill_diagonal(values, 0.)
    return values


def prior(size):
    denominator = 1 << (size - 1).bit_length()
    result = np.full(size, 1 / denominator)
    result[-1] = 1 - (size - 1) / denominator
    return result


def specs():
    cases = []
    def add(name, q0, q1, r0, r1, p0, s0, steps, counter=False):
        cases.append(dict(name=name, q0=off(q0), q1=off(q1),
                          r0=off(r0), r1=off(r1), p0=np.array(p0, float),
                          s0=np.array(s0, float), steps=steps, counter=counter))
    for n in P["dimensions"]:
        rng = np.random.default_rng(P["seed"] + n)
        q0, q1 = [off(rng.integers(1, 9, (n, n)) / 8) for _ in range(2)]
        r0, r1 = [off(rng.integers(-4, 5, (n, n)) / 16) for _ in range(2)]
        s0 = np.zeros(n)
        s0[:2] = (1 / 8, -1 / 8)
        for count in P["steps"]:
            add(f"random_d{n}_N{count}", q0, q1, r0, r1, prior(n), s0, count)
    a, b = off([[0, 1], [2, 0]]), off([[0, .5], [-.25, 0]])
    zero, half = np.zeros((2, 2)), np.array([.5, .5])
    add("constant_positive", a, a, b, b, half, [.125, -.125], 4)
    add("counter_varying_Q", a, 3*a, b, b, half, [0, 0], 1, True)
    add("counter_varying_R", a, a, zero, b, half, [0, 0], 1, True)
    tiny = off([[0, 2.**-30, 2.**-31], [2.**-29, 0, 2.**-31],
                [2.**-30, 2.**-29, 0]])
    mixed = off([[0, 1/8, -1/16], [1/16, 0, 1/8], [-1/16, 1/16, 0]])
    add("near_zero_rates", tiny, 1.5*tiny, mixed, mixed/2,
        prior(3), [.125, -.125, 0], 3)
    repeated = off(np.full((5, 5), .25))
    perturb = off(np.fromfunction(lambda i, j: ((i+2*j) % 5-2)/16, (5, 5)))
    add("repeated_generator_eigenvalues", repeated, repeated, perturb, perturb/2,
        prior(5), [.125, -.125, 0, 0, 0], 4)
    add("zero_rates_ambient", zero, zero, b, b, half, [0, 0], 1)
    add("prior_boundary", a, a, b, b, [1, 0], [-.125, .125], 3)
    base3, zero3 = off(np.ones((3, 3))/4), np.zeros((3, 3))
    add("zero_direction", base3, 2*base3, zero3, zero3, prior(3), [0, 0, 0], 4)
    return cases


def modes(case):
    z0, zm = np.zeros_like(case["s0"]), np.zeros_like(case["r0"])
    return {
        "combined": (case["s0"], case["r0"], case["r1"]),
        "left_only": (z0, case["r0"], zm),
        "right_only": (z0, zm, case["r1"]),
        "prior_only": (case["s0"], zm, zm),
    }


def loss_numpy(p):
    loss = -np.log(p[-1]) + .125*np.dot(p, p) + .03125*np.dot(np.arange(1, len(p)+1), p)
    gradient = .25*p + .03125*np.arange(1, len(p)+1)
    gradient[-1] -= 1/p[-1]
    return float(loss), gradient


def packed(metadata):
    return {k: {"numerator": str(v.numerator), "denominator": str(v.denominator)}
            if type(v) is F else v for k, v in metadata.items()}


def counted_calls(counts):
    originals = []
    def wrap(function, attempted, completed):
        def counted(*args, **kwargs):
            counts[attempted] += 1
            result = function(*args, **kwargs)
            counts[completed] += 1
            return result
        return counted
    def restore():
        for namespace, name, original in reversed(originals):
            setattr(namespace, name, original)
    bindings = [
        (operator, "_two_state_transition", "torch_two_state_forward_calls", "torch_two_state_forward_completed"),
        (operator, "_phi", "torch_phi_calls", "torch_phi_completed"),
        (phi_controls, "decimal_reference", "decimal_phi_reference_calls", "decimal_phi_reference_completed"),
        (torch, "matrix_exp", "torch_matrix_exp_forward_calls", "torch_matrix_exp_forward_completed"),
        (torch.autograd, "grad", "autograd_backward_calls", "autograd_backward_completed"),
        (flow, "expm", "frozen_scipy_expm_calls", "frozen_scipy_expm_completed"),
        (sensitivity, "expm_frechet", "frozen_scipy_frechet_calls", "frozen_scipy_frechet_completed"),
    ]
    try:
        for namespace, name, attempted, completed in bindings:
            original = getattr(namespace, name)
            originals.append((namespace, name, original))
            setattr(namespace, name, wrap(original, attempted, completed))
    except Exception:
        restore()
        raise
    return restore


def json_safe(value):
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite_failure_value": str(value)}
    if isinstance(value, dict):
        return {k: json_safe(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [json_safe(v) for v in value]
    return value


def ode_reference(case, counts):
    a, b, ra, rb = [np.array(exact_generator(case[k]), float)
                   for k in ("q0", "q1", "r0", "r1")]
    n, duration = len(case["p0"]), P["duration"]
    def rhs(t, value):
        counts["continuous_ODE_rhs_calls"] += 1
        q, r = a + (b-a)*(t/duration), ra + (rb-ra)*(t/duration)
        p, s = value[:n], value[n:]
        return np.r_[p @ q, s @ q + p @ r]
    answer = solve_ivp(rhs, (0., duration), np.r_[case["p0"], case["s0"]],
                       method="DOP853", rtol=P["ode_rtol"], atol=P["ode_atol"])
    if not answer.success:
        raise ArithmeticError(answer.message)
    return answer.y[:n, -1], answer.y[n:, -1], answer.nfev


def run_case(case, check, counts):
    n = len(case["p0"])
    params = tuple(tensor(case[k], grad=True) for k in ("p0", "q0", "q1"))
    p, q0, q1 = params
    actual = propagate(p, q0, q1, duration=P["duration"], steps=case["steps"])
    state = actual.detach().numpy()
    check("autograd_graph_retained", actual.requires_grad and actual.grad_fn is not None, case["name"])
    jacobians = []
    for j in range(n):
        jacobians.append(torch.autograd.grad(actual[j], params, retain_graph=True))
    probability_ok = state[-1] >= P["loss_probability_floor"]
    check("loss_probability_floor", probability_ok, case["name"])
    if not probability_ok:
        raise ArithmeticError("composite loss probability floor failed")
    loss = -actual[-1].log() + .125*actual.square().sum()
    loss = loss + .03125*(torch.arange(1, n+1, dtype=torch.float64)*actual).sum()
    loss_grads = torch.autograd.grad(loss, params)
    finite = bool(torch.isfinite(loss.detach())) and all(bool(torch.isfinite(g).all())
                  for gs in jacobians+[loss_grads] for g in gs)
    check("finite_BP_gradients_and_loss", finite, case["name"])
    if not finite:
        raise ArithmeticError("nonfinite BP gradient or composite loss")
    schedule = flow.plan(case["q0"], case["q1"], P["duration"], 1e-8,
                         fixed_steps=case["steps"], max_steps=128)
    forward = flow.propagate(schedule, case["p0"])
    f_error = float(np.linalg.norm(state-forward, 1))
    check("forward_vs_frozen_midpoint", f_error <= P["state_l1_tolerance"], case["name"])
    check("state_mass", abs(float(state.sum()-1)) <= P["mass_tolerance"], case["name"])
    check("state_nonnegative_with_numeric_allowance", float(state.min()) >= -P["mass_tolerance"], case["name"])
    g0 = generator_from_rates(q0)
    check("generator_graph_and_row_mass", g0.requires_grad
          and float(g0.detach().sum(1).abs().max()) <= P["mass_tolerance"], case["name"])
    row = {"name": case["name"], "steps": case["steps"], "dimension": n,
           "input": {k: case[k].tolist() for k in ("p0", "q0", "q1", "s0", "r0", "r1")},
           "state": state.tolist(), "frozen_midpoint_state": forward.tolist(),
           "forward_l1_error": f_error, "state_mass_residual": float(state.sum()-1),
           "composite_loss": float(loss.detach()), "directions": {}}
    observed = {}
    for name, direction in modes(case).items():
        direction_t = tuple(tensor(v) for v in direction)
        tangent = np.array([float(sum((g*d).sum() for g, d in zip(gs, direction_t)))
                            for gs in jacobians])
        loss_tangent = float(sum((g*d).sum() for g, d in zip(loss_grads, direction_t)))
        original = sensitivity.prepare(
            exact_generator(case["q0"]), exact_generator(case["q1"]),
            exact_generator(direction[1]), exact_generator(direction[2]),
            F(P["duration"]), case["steps"])
        reference = sensitivity.evaluate(original, exact_vector(case["p0"]),
                                          exact_vector(direction[0]))
        if reference["state"][-1] < P["loss_probability_floor"]:
            raise ArithmeticError("reference composite loss probability floor failed")
        expected_loss, expected_grad = loss_numpy(reference["state"])
        expected_loss_tangent = float(expected_grad @ reference["tangent"])
        error = float(np.linalg.norm(tangent-reference["tangent"], 1))
        loss_error = abs(loss_tangent-expected_loss_tangent)
        metadata = direction_metadata(p, q0, q1, *direction_t,
                                      duration=P["duration"], steps=case["steps"])
        label = case["name"] + ":" + name
        check("BP_state_direction_vs_frozen_Frechet", error <= P["tangent_l1_tolerance"], label)
        check("BP_composite_loss_vs_Frechet_chain", loss_error <= P["loss_derivative_tolerance"], label)
        check("composite_loss_value", abs(float(loss.detach())-expected_loss) <= P["loss_value_tolerance"], label)
        check("tangent_mass_zero", abs(float(tangent.sum())) <= P["mass_tolerance"], label)
        check("exact_direction_radius_matches_frozen", metadata["symmetric_parameter_radius"]
              == reference["budget"]["symmetric_parameter_radius"], label)
        row["directions"][name] = {
            "BP_tangent": tangent.tolist(), "Frechet_tangent": reference["tangent"].tolist(),
            "tangent_l1_error": error, "BP_loss_derivative": loss_tangent,
            "Frechet_loss_derivative": expected_loss_tangent, "loss_derivative_error": loss_error,
            "feasibility": packed(metadata)}
        observed[name] = tangent
    linearity = np.linalg.norm(observed["combined"]-sum(
        observed[k] for k in ("left_only", "right_only", "prior_only")), 1)
    check("combined_direction_is_sum", linearity <= P["tangent_l1_tolerance"], case["name"])
    if case["name"] == "zero_rates_ambient":
        meta = row["directions"]["combined"]["feasibility"]
        check("mixed_zero_rate_direction_has_no_feasible_side",
              meta["symmetric_parameter_radius"]["numerator"] == "0"
              and not meta["positive_side_locally_feasible"]
              and not meta["negative_side_locally_feasible"])
    if case["name"] == "prior_boundary":
        meta = row["directions"]["combined"]["feasibility"]
        check("prior_boundary_only_positive_side",
              meta["symmetric_parameter_radius"]["numerator"] == "0"
              and meta["positive_side_locally_feasible"]
              and not meta["negative_side_locally_feasible"])
    if case["counter"]:
        calls_before = counts["continuous_ODE_rhs_calls"]
        op, os, evaluations = ode_reference(case, counts)
        check("ODE_rhs_call_accounting", counts["continuous_ODE_rhs_calls"]-calls_before
              == evaluations, case["name"])
        forward_error = float(np.linalg.norm(state-op, 1))
        tangent_error = float(np.linalg.norm(observed["combined"]-os, 1))
        check("commuting_forward_zero_is_not_a_gradient_bound",
              schedule.bound == 0 and forward_error <= P["state_l1_tolerance"]
              and tangent_error > P["counterexample_tangent_error_minimum"], case["name"])
        row["continuous_counterexample"] = {
            "ODE_state": op.tolist(), "ODE_tangent": os.tolist(),
            "state_l1_difference": forward_error, "tangent_l1_difference": tangent_error,
            "frozen_forward_bound_exact": str(schedule.bound), "ODE_rhs_calls": evaluations}
    return row


def reject_cases():
    p, a, b = tensor([.5, .5]), tensor([[0, 1], [2, 0]]), tensor([[0, .5], [-.25, 0]])
    dp = tensor([.125, -.125])
    def call(pr=p, left=a, right=a, duration=.75, steps=1):
        return propagate(pr, left, right, duration=duration, steps=steps)
    def changed(i, j, value):
        x = a.clone()
        x[i, j] = value
        return x
    def direction(s=dp, dl=b, dr=b, duration=.75):
        return direction_metadata(p, a, a, s, dl, dr, duration=duration, steps=1)
    bad = [
        ("rate_not_tensor", lambda: call(left=[[0, 1], [2, 0]])),
        ("rate_float32", lambda: call(left=a.float())),
        ("rate_complex", lambda: call(left=a.to(torch.complex128))),
        ("rate_meta_device", lambda: call(left=torch.empty((2, 2), dtype=torch.float64, device="meta"))),
        ("rate_sparse_layout", lambda: call(left=a.to_sparse())),
        ("dimension_one", lambda: call(left=torch.zeros((1, 1), dtype=torch.float64))),
        ("dimension_seventeen", lambda: call(left=torch.zeros((17, 17), dtype=torch.float64))),
        ("nonsquare_rates", lambda: call(left=torch.zeros((2, 3), dtype=torch.float64))),
        ("endpoint_dimension_mismatch", lambda: call(right=torch.zeros((3, 3), dtype=torch.float64))),
        ("negative_rate", lambda: call(left=changed(0, 1, -.25))),
        ("nonzero_rate_diagonal", lambda: call(left=changed(0, 0, .25))),
        ("rate_nan", lambda: call(left=changed(0, 1, float("nan")))),
        ("rate_infinite", lambda: call(left=changed(0, 1, float("inf")))),
        ("rate_fraction_profile", lambda: call(left=changed(0, 1, 2.**-129))),
        ("scaled_endpoint_norm", lambda: call(left=a*1000)),
        ("prior_float32", lambda: call(pr=p.float())),
        ("prior_shape", lambda: call(pr=tensor([.5, .25, .25]))),
        ("negative_prior", lambda: call(pr=tensor([-.25, 1.25]))),
        ("prior_bad_mass", lambda: call(pr=tensor([.5, .25]))),
        ("prior_binary64_inexact_mass", lambda: call(pr=tensor([.1, .9]))),
        ("prior_nan", lambda: call(pr=tensor([float("nan"), .5]))),
        ("duration_tensor_constant", lambda: call(duration=tensor(.75))),
        ("duration_tensor_grad", lambda: call(duration=tensor(.75, grad=True))),
        ("duration_boolean", lambda: call(duration=True)),
        ("duration_zero", lambda: call(duration=0.)),
        ("duration_negative", lambda: call(duration=-.75)),
        ("duration_nan", lambda: call(duration=float("nan"))),
        ("duration_infinite", lambda: call(duration=float("inf"))),
        ("steps_boolean", lambda: call(steps=True)),
        ("steps_zero", lambda: call(steps=0)),
        ("steps_129", lambda: call(steps=129)),
        ("steps_float", lambda: call(steps=1.)),
        ("direction_nonzero_sum", lambda: direction(s=tensor([.125, .125]))),
        ("direction_nonzero_diagonal", lambda: direction(dl=changed(0, 0, 1.))),
        ("direction_shape", lambda: direction(dl=torch.zeros((3, 3), dtype=torch.float64))),
        ("direction_nonfinite", lambda: direction(dl=changed(0, 1, float("nan")))),
        ("direction_scaled_norm", lambda: direction(dl=a*1000)),
        ("direction_float32", lambda: direction(dl=b.float())),
        ("duration_fraction_profile", lambda: call(duration=2.**-129)),
        ("rate_integer_dtype", lambda: call(left=a.to(torch.int64))),
        ("prior_meta_device", lambda: call(pr=torch.empty(2, dtype=torch.float64, device="meta"))),
    ]
    return bad


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("exclusive new result path required")
    torch.set_num_threads(1)
    files = {
        "operator.py": HERE / "operator.py", "qualify.py": Path(__file__),
        "phi_controls.py": HERE / "phi_controls.py",
        "PROTOCOL.json": HERE / "PROTOCOL.json",
        "frozen_flow.py": Path(flow.__file__),
        "frozen_sensitivity.py": Path(sensitivity.__file__),
    }
    sources = {name: path.read_bytes() for name, path in files.items()}
    checks, failures, records, rejections, phi_records = [], [], [], [], []
    counts = dict(torch_two_state_forward_calls=0, torch_two_state_forward_completed=0,
                  torch_phi_calls=0, torch_phi_completed=0,
                  decimal_phi_reference_calls=0, decimal_phi_reference_completed=0,
                  torch_matrix_exp_forward_calls=0, torch_matrix_exp_forward_completed=0,
                  autograd_backward_calls=0, autograd_backward_completed=0,
                  frozen_scipy_expm_calls=0, frozen_scipy_expm_completed=0,
                  frozen_scipy_frechet_calls=0, frozen_scipy_frechet_completed=0,
                  continuous_ODE_rhs_calls=0, optimizer_updates=0,
                  private_data_reads=0, model_training_calls=0)
    def check(name, condition, detail=None):
        row = {"name": name, "passed": bool(condition), "detail": detail}
        checks.append(row)
        if not condition:
            failures.append(row)
    current = "source_identity"
    restore = None
    try:
        identity_ok = all(hashlib.sha256(sources[name]).hexdigest() == digest
                          for name, digest in P["source_sha256"].items())
        check("frozen_source_identity", identity_ok)
        if not identity_ok:
            raise ValueError("source identity mismatch; no numerical execution")
        check("actual_requested_torch_environment", torch.__version__ == P["torch_version"])
        if torch.__version__ != P["torch_version"]:
            raise ValueError("qualification requires the predeclared Torch environment")
        restore = counted_calls(counts)
        cases = specs()
        check("predeclared_case_count", len(cases) == P["expected_cases"])
        for case in cases:
            current = case["name"]
            records.append(run_case(case, check, counts))
        invalid = reject_cases()
        check("predeclared_rejection_names", [name for name, _ in invalid] == P["rejection_names"])
        for name, callback in invalid:
            current = name
            try:
                callback()
            except ValueError as error:
                rejections.append({"name": name, "reason": str(error)})
                check("reject_invalid_input", True, name)
            else:
                check("reject_invalid_input", False, name)
        current = "scalar_phi_controls"
        phi_records = phi_controls.run(check, P)
        for name, value in P["expected_execution_counts"].items():
            check("predeclared_execution_count", counts[name] == value, name)
    except Exception as error:
        check("qualification_exception", False, {
            "case": current, "type": type(error).__name__, "message": str(error)})
    finally:
        if restore is not None:
            restore()
    check("sources_unchanged", all(files[name].read_bytes() == data
                                  for name, data in sources.items()))
    result = {
        "schema": "hepta.hcsn.torch-fixed-flow-result.v2",
        "all_passed": not failures, "checks": len(checks),
        "failures": failures, "check_records": checks, "cases": records,
        "rejections": rejections, "phi_controls": phi_records, "execution_counts": counts,
        "protocol": P, "source_sha256": {name: hashlib.sha256(data).hexdigest()
                                       for name, data in sources.items()},
        "environment": {"python": platform.python_version(), "numpy": np.__version__,
                        "scipy": scipy.__version__, "torch": torch.__version__,
                        "platform": platform.platform(), "device": "cpu", "dtype": "float64",
                        "torch_threads": torch.get_num_threads()},
        "cost": {"wall_seconds_before_result_write": time.perf_counter()-BOOT_WALL,
                 "cpu_seconds_before_result_write": time.process_time()-BOOT_CPU,
                 "process_peak_RSS_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                 "backward_internal_kernels_not_separately_instrumented": True},
        "scope": P["scope"],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(json_safe(result), handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"all_passed": not failures, "checks": len(checks),
                      "failure_count": len(failures), "execution_counts": counts}))
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
