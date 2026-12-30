"""Frozen finite closed-loop qualification; synthetic numerical checks, no fit."""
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
import torch

from . import cases, diagnostics, features, model, reference, rejections

HERE = Path(__file__).resolve().parent
P = json.loads((HERE/"PROTOCOL.json").read_text())


def tensor(value, grad=False):
    return torch.tensor(value, dtype=torch.float64, requires_grad=grad)


def safe(value):
    if isinstance(value, F):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, np.ndarray):
        return safe(value.tolist())
    if isinstance(value, np.generic):
        return safe(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite_failure_value": str(value)}
    if isinstance(value, dict):
        return {key: safe(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [safe(item) for item in value]
    return value


def instrument(counts):
    bindings = [(torch, "matrix_exp", "torch_matrix_exp"),
                (torch.autograd, "grad", "autograd"),
                (model, "trajectory", "torch_trajectory"),
                (model, "_stage", "closed_loop_stage"),
                (model, "direction_metadata", "direction_metadata"),
                (reference, "trajectory", "reference_trajectory"),
                (reference, "expm", "reference_expm"),
                (reference, "expm_frechet", "reference_Frechet"),
                (reference, "flux_audit", "flux_audit"),
                (reference, "flux_expm", "flux_expm"),
                (reference, "continuous_rhs", "continuous_ODE_rhs"),
                (diagnostics, "solve_ivp", "continuous_ODE_solver")]
    originals = []
    def wrap(function, label):
        def counted(*args, **kwargs):
            counts[label+"_calls"] += 1
            answer = function(*args, **kwargs)
            counts[label+"_completed"] += 1
            return answer
        return counted
    def restore():
        for namespace, name, function in reversed(originals):
            setattr(namespace, name, function)
    try:
        for namespace, name, label in bindings:
            counts[label+"_calls"], counts[label+"_completed"] = 0, 0
            function = getattr(namespace, name)
            originals.append((namespace, name, function))
            setattr(namespace, name, wrap(function, label))
    except Exception:
        restore()
        raise
    return restore


def torch_loss(p, q, c):
    return (-p[0, 1].log() - .5*p[1, 1].log()
            + (q.square()*q.new_tensor([.25, 1., 4.])).sum()/64
            + (p@c)[:, 1].sum()/16)


def run_case(case, c, directions, check):
    params = tuple(tensor(case[key], True) for key in ("p", "q", "W", "H"))
    c_t, table = tensor(c), tensor(case["inputs"])
    result = model.trajectory(*params, c_t, table, duration=case["duration"], steps=case["steps"])
    ph, qh = diagnostics.arrays(result)
    Qh, zh = result["Q_history"].detach().numpy(), result["z_history"].detach().numpy()
    state = torch.cat((result["p"].reshape(-1), result["q"].reshape(-1)))
    check("complete_state_graph_retained", state.requires_grad and state.grad_fn is not None, case["name"])
    finite = all(np.isfinite(x).all() for x in (ph, qh, Qh, zh))
    check("finite_complete_trajectory", finite, case["name"])
    if not finite:
        raise ArithmeticError("nonfinite complete trajectory")
    tol = P["invariant_tolerance"]
    check("probability_mass", np.max(np.abs(ph.sum(-1)-1)) <= tol, case["name"])
    check("probability_nonnegative", ph.min() >= -tol, case["name"])
    check("memory_invariant_box", qh.min() >= -tol
          and np.max(qh-np.array([4., 1., .25])) <= tol, case["name"])
    check("generator_conservation", np.max(np.abs(Qh.sum(-1))) <= tol, case["name"])
    variable_rates = Qh[:, :, [0, 0, 1], [1, 2, 0]]
    check("positive_bounded_rates", variable_rates.min() >= 1-tol
          and variable_rates.max() <= 1.25+tol and np.max(np.abs(Qh[:, :, 2, 1]-1)) <= tol, case["name"])
    check("no_undeclared_graph_edges", np.max(np.abs(Qh[:, :, 1, 2])) == 0
          and np.max(np.abs(Qh[:, :, 2, 0])) == 0, case["name"])
    check("proved_logit_domain", np.max(np.abs(zh)) <= 97/128+tol, case["name"])
    jin, jout = result["trigger_flux_history"].detach().numpy(), result["recovery_flux_history"].detach().numpy()
    check("instantaneous_flux_identity", np.max(np.abs(jin-ph[:-1, :, 0]*Qh[:, :, 0, 2])) <= tol
          and np.max(np.abs(jout-ph[:-1, :, 2])) <= tol, case["name"])
    floor_ok = float(ph[-1, :, 1].min()) >= P["loss_probability_floor"]
    check("loss_probability_floor", floor_ok, case["name"])
    if not floor_ok:
        raise ArithmeticError("loss probability floor failed")
    jacobians = [torch.autograd.grad(value, params, retain_graph=True) for value in state]
    loss = torch_loss(result["p"], result["q"], c_t)
    loss_grads = torch.autograd.grad(loss, params)
    finite = bool(torch.isfinite(loss.detach())) and all(bool(torch.isfinite(x).all())
              for gradient in jacobians+[loss_grads] for x in gradient)
    check("finite_complete_BP", finite, case["name"])
    if not finite:
        raise ArithmeticError("nonfinite complete BP or loss")
    row = {key: value for key, value in case.items() if key not in ("p", "q", "W", "H", "inputs")}
    row.update(input={key: case[key] for key in ("p", "q", "W", "H", "inputs")},
               p_history=ph, q_history=qh, Q_history=Qh, z_history=zh,
               instantaneous_in_flux=jin, instantaneous_out_flux=jout,
               loss=float(loss.detach()), directions={})
    observed, loss_observed, first = {}, {}, None
    for name, direction in directions.items():
        vectors = tuple(tensor(direction[key]) for key in ("dp", "dq", "dW", "dH"))
        tangent = np.array([float(sum((g*d).sum() for g, d in zip(gradient, vectors)))
                            for gradient in jacobians])
        loss_tangent = float(sum((g*d).sum() for g, d in zip(loss_grads, vectors)))
        expected = reference.trajectory(case["p"], case["q"], case["W"], case["H"], c,
                                         case["inputs"], duration=case["duration"],
                                         steps=case["steps"], direction=direction)
        if first is None:
            first = expected
        if expected["p"][:, 1].min() < P["loss_probability_floor"]:
            raise ArithmeticError("reference loss probability floor failed")
        expected_tangent = np.r_[expected["sp"].ravel(), expected["sq"].ravel()]
        expected_loss, expected_gradient = cases.loss_numpy(expected["p"], expected["q"], c)
        expected_loss_tangent = float(expected_gradient@expected_tangent)
        state_error = float(np.linalg.norm(tangent-expected_tangent, 1))
        loss_error = abs(loss_tangent-expected_loss_tangent)
        metadata = model.direction_metadata(*params, *vectors)
        label = case["name"]+":"+name
        check("direction_two_sided_in_declared_box", metadata["symmetric_parameter_radius"] > 0
              and metadata["positive_side_locally_feasible"]
              and metadata["negative_side_locally_feasible"], label)
        check("full_BP_state_vs_independent_Frechet", state_error <= P["state_derivative_l1_tolerance"], label)
        check("BP_loss_vs_complete_chain", loss_error <= P["loss_derivative_tolerance"], label)
        check("probability_tangent_mass", np.max(np.abs(tangent[:6].reshape(2, 3).sum(-1))) <= tol, label)
        check("reference_internal_call_counts", expected["counts"] == {
            "expm_calls": 2*case["steps"], "expm_completed": 2*case["steps"],
            "expm_frechet_calls": 2*case["steps"], "expm_frechet_completed": 2*case["steps"]}, label)
        if name != "combined":
            check("declared_direction_is_nontrivial", np.linalg.norm(tangent, 1) > P["nontrivial_direction_minimum"], label)
        row["directions"][name] = {"input_direction": direction, "BP_state_tangent": tangent,
            "reference_state_tangent": expected_tangent, "state_l1_error": state_error,
            "BP_loss_derivative": loss_tangent, "reference_loss_derivative": expected_loss_tangent,
            "loss_derivative_error": loss_error, "feasibility": metadata}
        observed[name], loss_observed[name] = tangent, loss_tangent
    differences = np.c_[np.abs(ph-first["p_history"]).reshape(case["steps"]+1, -1),
                        np.abs(qh-first["q_history"]).reshape(case["steps"]+1, -1)]
    history_error = float(np.max(differences.sum(-1)))
    check("complete_forward_history_vs_reference", history_error <= P["forward_state_l1_tolerance"], case["name"])
    check("generator_history_vs_reference", np.max(np.abs(Qh-first["Q_history"])) <= tol, case["name"])
    expected_loss = cases.loss_numpy(first["p"], first["q"], c)[0]
    check("composite_loss_value", abs(float(loss.detach())-expected_loss) <= P["loss_value_tolerance"], case["name"])
    component_names = [name for name in directions if name != "combined"]
    linearity = float(np.linalg.norm(observed["combined"]-sum(observed[k] for k in component_names), 1))
    check("complete_direction_linearity", linearity <= P["state_derivative_l1_tolerance"], case["name"])
    check("loss_direction_linearity", abs(loss_observed["combined"]-sum(loss_observed[k] for k in component_names))
          <= P["loss_derivative_tolerance"], case["name"])
    cross_paths = {}
    for name in ("initial_p_cell0", "initial_q_cell0"):
        value = float(np.linalg.norm(observed[name][3:6], 1))
        condition = (value > P["cross_cell_minimum"] if case["feedback"] else value <= P["state_derivative_l1_tolerance"])
        check("cross_cell_feedback_path_or_zero_control", condition, case["name"]+":"+name)
        cross_paths[name] = value
    flux = reference.flux_audit(ph, Qh, duration=case["duration"], steps=case["steps"])
    check("integrated_flux_nonnegative", min(min(x["expected_in"], x["expected_out"])
          for x in flux["records"]) >= -tol, case["name"])
    check("integrated_flux_transition", max(x["p_l1_difference"] for x in flux["records"])
          <= P["forward_state_l1_tolerance"], case["name"])
    check("integrated_recovery_step_balance", max(abs(x["recovery_balance_residual"]) for x in flux["records"])
          <= tol, case["name"])
    check("integrated_recovery_total_balance", max(abs(x["recovery_balance_residual"]) for x in flux["per_cell"])
          <= tol, case["name"])
    check("flux_internal_call_counts", flux["counts"] == {"flux_expm_calls": 2*case["steps"],
          "flux_expm_completed": 2*case["steps"]}, case["name"])
    row.update(reference_p_history=first["p_history"], reference_q_history=first["q_history"],
               forward_history_l1_error=history_error, direction_linearity_l1_error=linearity,
               cross_cell_path_magnitudes=cross_paths, integrated_flux=flux)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("exclusive new result path required")
    torch.set_num_threads(1)
    names = ("model.py", "features.py", "reference.py", "cases.py", "diagnostics.py",
             "rejections.py", "qualify.py", "PROTOCOL.json", "README.md")
    paths = {name: HERE/name for name in names}
    paths["frozen_r11_kernel.py"] = features.KERNEL_PATH
    source = {name: path.read_bytes() for name, path in paths.items()}
    counts = {name: 0 for name in features.COUNT_NAMES}
    counts.update(model_training_calls=0, parameter_fitting_calls=0, optimizer_updates=0,
                  training_sample_reads=0, checkpoint_reads=0)
    checks, failures, records, refused = [], [], [], []
    basis_record, stability, convergence, contraction = None, None, None, None
    current, restore = "source_identity", None
    def check(name, condition, detail=None):
        item = {"name": name, "passed": bool(condition), "detail": detail}
        checks.append(item)
        if not condition:
            failures.append(item)
    try:
        identity = all(hashlib.sha256(source[name]).hexdigest() == digest
                       for name, digest in P["source_sha256"].items())
        check("frozen_source_identity", identity)
        check("predeclared_protocol_frozen", P["frozen"] is True)
        if not identity or P["frozen"] is not True:
            raise ValueError("source/protocol not frozen; no numerical qualification")
        restore = instrument(counts)
        current = "fixed_financial_basis"
        c, basis_record = features.build_basis(counts)
        check("stored_financial_readout_domain", bool(np.isfinite(c).all())
              and c.min() >= 0 and c.max() <= 1 and np.array_equal(c[-1], [0., 1.]))
        current = "exact_small_gain"
        stability = model.stability_contract()
        check("exact_complete_state_small_gain", stability["exact_small_gain_passed"])
        check("exact_comparison_row_products", stability["row_products"] == (F(-983, 1024),)*2+(F(-1, 2),)*12)
        check("declared_nonunit_DC_gain", stability["memory_DC_gain"] == F(25, 16))
        check("declared_logit_box", stability["logit_absolute_bound"] == F(97, 128))
        check("declared_continuous_rate", stability["gamma"] == F(1, 8))
        selected, directions = cases.specs(), cases.directions()
        check("predeclared_case_names", [case["name"] for case in selected] == P["case_names"])
        check("predeclared_direction_names", list(directions) == P["direction_names"])
        for case in selected:
            current = case["name"]
            records.append(run_case(case, c, directions, check))
        current = "continuous_time_convergence"
        convergence = diagnostics.run_convergence(c, check, counts, P)
        current = "two_initial_state_contraction"
        contraction = diagnostics.run_contraction(c, check, counts, P)
        bad = rejections.reject_cases(c)
        check("predeclared_rejection_names", [name for name, _ in bad] == P["rejection_names"])
        for name, callback in bad:
            current = name
            try:
                callback()
            except ValueError as error:
                refused.append({"name": name, "reason": str(error)})
                check("reject_invalid_input", True, name)
            else:
                check("reject_invalid_input", False, name)
        for name, expected in P["expected_execution_counts"].items():
            check("actual_predeclared_entry_count", counts[name] == expected, name)
        check("all_ODE_rhs_entries_completed", counts["continuous_ODE_rhs_calls"] == counts["continuous_ODE_rhs_completed"])
    except Exception as error:
        check("qualification_exception", False, {"stage": current,
              "type": type(error).__name__, "message": str(error)})
    finally:
        if restore is not None:
            restore()
    check("source_bytes_unchanged", all(paths[name].read_bytes() == data for name, data in source.items()))
    result = {"schema": "hepta.hcsn.finite-closed-loop-result.v1", "all_passed": not failures,
              "checks": len(checks), "failures": failures, "check_records": checks,
              "fixed_financial_basis": basis_record, "exact_small_gain": stability,
              "BP_cases": records, "time_convergence": convergence, "contraction": contraction,
              "rejections": refused, "execution_counts": counts, "protocol": P,
              "source_sha256": {name: hashlib.sha256(data).hexdigest() for name, data in source.items()},
              "environment": {"python": platform.python_version(), "numpy": np.__version__,
                              "scipy": scipy.__version__, "torch": torch.__version__,
                              "platform": platform.platform(), "device": "cpu", "dtype": "float64",
                              "torch_threads": torch.get_num_threads()},
              "cost": {"wall_seconds_before_result_write": time.perf_counter()-BOOT_WALL,
                       "cpu_seconds_before_result_write": time.process_time()-BOOT_CPU,
                       "process_peak_RSS_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                       "native_kernels_and_scalar_arithmetic_not_separately_counted": True},
              "scope": P["scope"]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(safe(result), handle, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"all_passed": not failures, "checks": len(checks),
                      "failure_count": len(failures), "execution_counts": counts}))
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
