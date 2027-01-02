"""Create-only independent qualification of the local HX cost-boundary operator."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import traceback


ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
RUN_JOURNAL = {"stage": "not_started"}


def json_safe(value):
    """Preserve failed nonfinite observations without invalid JSON tokens."""
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return repr(value)
    return value


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_manifest(expected):
    path = HERE/"SOURCE_MANIFEST.json"
    if sha256(path) != expected:
        raise RuntimeError("Manifest identity mismatch before numerical imports")
    manifest = json.loads(path.read_text())
    for name, digest in manifest["source_sha256"].items():
        if sha256(ROOT/name) != digest:
            raise RuntimeError("Source identity changed: "+name)
    return manifest


def run(expected_manifest_sha):
    RUN_JOURNAL.update(stage="verify_sources", began_monotonic=time.monotonic())
    manifest = verify_manifest(expected_manifest_sha)
    RUN_JOURNAL.update(stage="import_numerical_modules",
                       source_sha256=manifest["source_sha256"])
    sys.path.insert(0, str(ROOT))
    import math
    import mpmath as mp
    import numpy as np
    import scipy
    from dataclasses import replace
    from hx_exact_reference import Parameters
    from hx_cost_boundary.cost_boundary import FrozenCostCell, LocalDomainError
    from hx_cost_boundary.oracle import CostOracle

    mp.mp.dps = 80
    began = time.monotonic()
    roster = json.loads((HERE/"cases.json").read_text())
    gates = {
        "b0": (2e-12, 2e-12, 1e-12, False),
        "threshold": (3e-11, None, None, True),
        "boundary": (2e-9, 2e-8, 1e-12, False),
        "residual": (2e-11, None, None, False),
        "value": (2e-9, 2e-7, 1e-7, False),
        "matching": (2e-9, None, None, False),
        "gradient": (2e-9, 2e-8, 1e-12, False),
        "risk": (2e-10, 2e-9, 1e-12, False),
        "flow": (3e-9, 3e-7, 1e-9, False),
        "flow_gradient": (3e-8, 3e-6, 1e-9, False),
    }
    checks, inverses, states, activity = [], [], [], []
    exceptions, negative_controls, refusals, configuration_rows = [], [], [], []
    RUN_JOURNAL.update(
        checks=checks, inverse_rows=inverses, state_rows=states, activity_rows=activity,
        exceptions=exceptions, negative_controls=negative_controls,
        rejection_checks=refusals, configuration_rows=configuration_rows,
    )

    def measure(label, actual, reference, gate, identity):
        normalized_limit, relative_limit, floor, absolute_gate = gates[gate]
        a, ref = mp.mpf(actual), mp.mpf(reference)
        absolute = abs(a-ref)
        normalized = absolute/(1+abs(ref))
        relative = None if ref == 0 else absolute/abs(ref)
        extra = relative_limit is not None and abs(ref) >= floor
        primary = absolute if absolute_gate else normalized
        passed = bool(mp.isfinite(a) and mp.isfinite(ref)
                      and primary <= normalized_limit
                      and (not extra or relative <= relative_limit))
        row = {
            "label": label, "identity": identity, "gate": gate,
            "actual": float(a), "reference_80digit": mp.nstr(ref, 78),
            "absolute_error": float(absolute), "normalized_error": float(normalized),
            "relative_error": None if relative is None else float(relative),
            "primary_uses_absolute_error": absolute_gate,
            "primary_limit": normalized_limit, "relative_limit": relative_limit,
            "relative_gate_applied": bool(extra), "passed": passed,
        }
        checks.append(row)
        return len(checks)-1

    built = []
    for config in roster["configurations"]:
        RUN_JOURNAL.update(stage="construct_configuration", configuration=config["name"])
        configuration_began = time.monotonic()
        p = Parameters(**roster["base_parameters"],
                       maturity=config["maturity"], liquidity=config["liquidity"])
        options = {k: config[k] for k in ("reset_gap", "delay", "span")}
        cell = FrozenCostCell(p, **options)
        oracle = CostOracle(p, **options)
        built.append((config, p, cell, oracle))
        base_identity = {"configuration": config["name"]}
        boundary_check = measure("original financial b0", cell.boundary, oracle.b, "b0", base_identity)
        next_input = float(oracle.reset_equity)
        times = [0., config["delay"]/2, config["delay"], 1.5*config["delay"], .75, 2., 5., 8.]
        configuration_rows.append({
            "configuration": config, "parameters": vars(p),
            "financial_boundary": cell.boundary, "boundary_check": boundary_check,
            "matched_cost": cell.matched_cost,
            "stationary_cost_interval": [
                cell.upper_curve["stationary_cost"], cell.lower_curve["stationary_cost"]],
            "current_next_continuation_input": next_input,
            "boundary_precision_identity": cell.boundary_identity,
        })
        for fraction in roster["threshold_fractions"]:
            target = mp.mpf(float(fraction))*mp.mpf(float(config["span"]))
            for semantic in ("stationary", "current_episode_only"):
                identity = {"configuration": config["name"], "threshold_fraction": fraction,
                            "semantic": semantic}
                RUN_JOURNAL.update(stage="qualify_case", current_case=identity)
                try:
                    next_hp = mp.mpf(next_input) if semantic != "stationary" else None
                    cost = float(oracle.cost(target, semantic, next_hp))
                    cost_hp = mp.mpf(cost)
                    c_ref = oracle.solve(cost_hp, semantic, guess=target,
                                         next_continuation=next_hp)
                    step = mp.mpf("1e-18")*max(mp.mpf(1), abs(cost_hp))
                    c_plus = oracle.solve(cost_hp+step, semantic, guess=c_ref,
                                          next_continuation=next_hp)
                    c_minus = oracle.solve(cost_hp-step, semantic, guess=c_ref,
                                           next_continuation=next_hp)
                    dc_ref = (c_plus-c_minus)/(2*step)
                    if semantic == "stationary":
                        solution = cell.solve_stationary(cost)
                        q_step = q_plus = q_minus = dc_next_ref = None
                    else:
                        solution = cell.solve_current(cost, next_input)
                        q_step = mp.mpf("1e-18")*max(mp.mpf(1), abs(next_hp))
                        q_plus = oracle.solve(cost_hp, semantic, guess=c_ref,
                                              next_continuation=next_hp+q_step)
                        q_minus = oracle.solve(cost_hp, semantic, guess=c_ref,
                                               next_continuation=next_hp-q_step)
                        dc_next_ref = (q_plus-q_minus)/(2*q_step)
                    c_actual = mp.mpf(solution.threshold)
                    neural_ref = oracle.b*mp.exp(c_ref)
                    inverse_checks = [
                        measure("inverse threshold", solution.threshold, c_ref, "threshold", identity),
                        measure("physical neural boundary", solution.physical_boundary,
                                neural_ref, "boundary", identity),
                        measure("dc/dK", solution.dc_dcost, dc_ref, "gradient", identity),
                        measure("d physical boundary/dK", solution.db_dcost,
                                neural_ref*dc_ref, "gradient", identity),
                        measure("stop value", solution.boundary_value,
                                oracle.boundary_value(c_ref), "value", identity),
                        measure("candidate inverse residual", solution.residual_normalized,
                                mp.mpf(0), "residual", identity),
                        measure("independent inverse residual",
                                abs(oracle.cost(c_actual, semantic, next_hp)-cost_hp)/(1+abs(cost_hp)),
                                mp.mpf(0), "residual", identity),
                    ]
                    raw_at_c = oracle.raw_candidate_value(c_actual, solution.coefficient, c_actual)
                    raw_at_a = oracle.raw_candidate_value(c_actual, solution.coefficient, oracle.a)
                    matching = (raw_at_c+cost_hp-oracle.s*(raw_at_a if semantic == "stationary"
                                                          else next_hp))
                    smooth = (oracle.derivative(c_actual)-oracle.gamma
                              *mp.mpf(solution.coefficient)*mp.exp(-oracle.gamma*c_actual))
                    inverse_checks.extend((
                        measure("independent value matching", matching, mp.mpf(0), "matching", identity),
                        measure("independent smooth fit", smooth, mp.mpf(0), "matching", identity),
                    ))
                    if semantic != "stationary":
                        inverse_checks.extend((
                            measure("dc/dQ_next", solution.dc_dnext, dc_next_ref, "gradient", identity),
                            measure("d physical boundary/dQ_next", solution.db_dnext,
                                    neural_ref*dc_next_ref, "gradient", identity),
                        ))
                        wrong = -cell.gamma/(solution.rho*solution.q_derivative)
                        separation = abs(mp.mpf(wrong)-dc_ref)/(1+abs(dc_ref))
                        negative_controls.append({
                            "type": "wrong_stationary_rho_for_current_only", **identity,
                            "wrong_derivative": wrong, "reference": mp.nstr(dc_ref, 78),
                            "normalized_separation": float(separation),
                        })
                    inverses.append({
                        **identity, "target_threshold_80digit": mp.nstr(target, 78),
                        "cost_input": cost, "cost_exact_binary_80digit": mp.nstr(cost_hp, 78),
                        "next_continuation_input": next_input if next_hp is not None else None,
                        "oracle_threshold_80digit": mp.nstr(c_ref, 78),
                        "oracle_cost_fd_step": mp.nstr(step, 30),
                        "solution": vars(solution), "checks": inverse_checks,
                    })

                    for x in roster["state_inputs"]:
                        state_identity = {**identity, "x": x}
                        actual = (cell.stationary(cost, x=x) if semantic == "stationary" else
                                  cell.current_episode(cost, next_continuation=next_input, x=x))
                        x_hp = mp.mpf(float(x))
                        value_ref = oracle.value(c_ref, x_hp)
                        dv_ref = (oracle.value(c_plus, x_hp)-oracle.value(c_minus, x_hp))/(2*step)
                        risk_ref = oracle.risk(c_ref, x_hp, semantic)
                        row_checks = [
                            measure("optimal value", actual["value"], value_ref, "value", state_identity),
                            measure("optimal value d/dK", actual["value_cost_derivative"],
                                    dv_ref, "gradient", state_identity),
                            measure("event discount/count", actual["risk"], risk_ref, "risk", state_identity),
                        ]
                        trace_checks = []
                        expected_trace = abs(float(x)-float(actual["solution"]["threshold"])) <= roster["risk_trace_collar"]
                        expected_status = ("boundary_trace_refusal" if expected_trace else
                                           ("continuation" if x > actual["solution"]["threshold"]
                                            else "immediate_intervention"))
                        row_checks.append(measure(
                            "risk status independently matches declared collar",
                            int(actual["risk_derivative_status"] == expected_status), 1,
                            "matching", state_identity))
                        if expected_trace:
                            row_checks.append(measure(
                                "risk trace refuses a two-sided derivative",
                                int(actual["risk_cost_derivative"] is None), 1,
                                "matching", state_identity))
                            for side, direction in (("active_at_boundary", 1), ("stop_at_boundary", -1)):
                                x_side = c_ref+direction*mp.mpf("1e-12")
                                side_ref = (oracle.risk(c_plus, x_side, semantic)
                                            -oracle.risk(c_minus, x_side, semantic))/(2*step)
                                trace_checks.append(measure(
                                    "risk cost derivative one-sided trace "+side,
                                    actual["risk_cost_one_sided"][side], side_ref,
                                    "gradient", state_identity))
                        else:
                            drisk_ref = (oracle.risk(c_plus, x_hp, semantic)
                                         -oracle.risk(c_minus, x_hp, semantic))/(2*step)
                            row_checks.append(measure("risk cost derivative",
                                actual["risk_cost_derivative"], drisk_ref, "gradient", state_identity))
                        if semantic != "stationary":
                            dv_next = (oracle.value(q_plus, x_hp)-oracle.value(q_minus, x_hp))/(2*q_step)
                            row_checks.append(measure("optimal value d/dQ_next",
                                actual["value_next_derivative"], dv_next, "gradient", state_identity))
                        states.append({**state_identity, "actual": actual, "checks": row_checks,
                                       "risk_trace_one_sided_checks": trace_checks,
                                       "two_sided_risk_derivative_claimed": not expected_trace})

                    if semantic == "stationary":
                        for x in roster["activity_inputs"]:
                            actual = cell.stationary(cost, x=x, times=times)["activity"]
                            for index, t in enumerate(times):
                                flow_identity = {**identity, "x": x, "time": t}
                                ref = oracle.flow(c_ref, mp.mpf(x), mp.mpf(t))
                                plus = oracle.flow(c_plus, mp.mpf(x), mp.mpf(t))
                                minus = oracle.flow(c_minus, mp.mpf(x), mp.mpf(t))
                                derivatives = tuple((u-v)/(2*step) for u, v in zip(plus, minus))
                                row_checks = [
                                    measure("stationary density", actual["density"][index],
                                            ref[0], "flow", flow_identity),
                                    measure("stationary count", actual["count"][index],
                                            ref[1], "flow", flow_identity),
                                    measure("stationary density d/dK",
                                            actual["density_cost_derivative"][index],
                                            derivatives[0], "flow_gradient", flow_identity),
                                    measure("stationary count d/dK",
                                            actual["count_cost_derivative"][index],
                                            derivatives[1], "flow_gradient", flow_identity),
                                ]
                                activity.append({**flow_identity, "checks": row_checks,
                                                 "generations_evaluated": actual["generations_evaluated"]})
                                if t == 8.:
                                    for field, reference in zip(("density", "count"), derivatives):
                                        omitted = (-solution.dc_dcost
                                            *actual["chain_partials"][field+"_initial"][index])
                                        separation = abs(mp.mpf(omitted)-reference)/(1+abs(reference))
                                        negative_controls.append({
                                            "type": "omitted_reset_gap_cost_chain", **flow_identity,
                                            "quantity": field, "wrong_derivative": omitted,
                                            "reference": mp.nstr(reference, 78),
                                            "normalized_separation": float(separation),
                                        })
                except Exception as exc:
                    exceptions.append({**identity, "type": type(exc).__name__,
                                       "message": str(exc), "traceback": traceback.format_exc()})
        print("completed configuration "+config["name"]+"; elapsed %.3fs" %
              (time.monotonic()-began), flush=True)
        configuration_rows[-1]["elapsed_seconds"] = time.monotonic()-configuration_began

    RUN_JOURNAL.update(stage="prepare_domain_rejections")
    config, p, cell, oracle = built[1]
    q_next = float(oracle.reset_equity)
    cost = cell.matched_cost
    solution = cell.solve_stationary(cost)
    current_low = cell.s*q_next-cell.upper_curve["boundary_value"]
    current_high = cell.s*q_next-cell.lower_curve["boundary_value"]
    rejection_calls = [
        ("invalid financial recovery domain", lambda: FrozenCostCell(
            replace(p, maturity=.02, liquidity=.2), reset_gap=.2, delay=.1, span=.02)),
        ("span at or above reset", lambda: FrozenCostCell(p, reset_gap=.01, delay=.1, span=.02)),
        ("span above local cap", lambda: FrozenCostCell(p, reset_gap=.2, delay=.1, span=.03)),
        ("nonpositive cost", lambda: cell.stationary(0, x=.1)),
        ("negative cost", lambda: cell.stationary(-1, x=.1)),
        ("NaN cost", lambda: cell.stationary(float("nan"), x=.1)),
        ("infinite cost", lambda: cell.stationary(float("inf"), x=.1)),
        ("stationary lower cost endpoint", lambda: cell.stationary(
            cell.upper_curve["stationary_cost"], x=.1)),
        ("stationary upper cost endpoint", lambda: cell.stationary(
            cell.lower_curve["stationary_cost"], x=.1)),
        ("stationary below local interval", lambda: cell.stationary(
            cell.upper_curve["stationary_cost"]-.1, x=.1)),
        ("stationary above local interval", lambda: cell.stationary(
            cell.lower_curve["stationary_cost"]+.1, x=.1)),
        ("current lower cost endpoint", lambda: cell.current_episode(
            current_low, next_continuation=q_next, x=.1)),
        ("current upper cost endpoint", lambda: cell.current_episode(
            current_high, next_continuation=q_next, x=.1)),
        ("nonpositive next continuation", lambda: cell.current_episode(cost, next_continuation=0, x=.1)),
        ("infinite next continuation", lambda: cell.current_episode(
            cost, next_continuation=float("inf"), x=.1)),
        ("NaN state", lambda: cell.stationary(cost, x=float("nan"))),
        ("state outside numerical range", lambda: cell.stationary(cost, x=2)),
        ("current-only future activity", lambda: cell.current_episode(
            cost, next_continuation=q_next, x=.1, times=[1.])),
        ("zero initial activity gap", lambda: cell.stationary(
            cost, x=solution.threshold, times=[1.])),
        ("too many activity generations", lambda: cell.stationary(
            cost, x=.1, times=[cell.tau*256])),
    ]
    for label, operation in rejection_calls:
        RUN_JOURNAL.update(stage="check_domain_rejection", rejection=label)
        try:
            operation()
            refusals.append({"label": label, "passed": False, "reason": "input was accepted"})
        except LocalDomainError as exc:
            refusals.append({"label": label, "passed": True, "reason": str(exc)})
        except Exception as exc:
            refusals.append({"label": label, "passed": False, "reason":
                             "unexpected exception "+type(exc).__name__+": "+str(exc)})

    RUN_JOURNAL.update(stage="summarize")
    negative_summary = []
    for config in roster["configurations"]:
        for kind, threshold in (("wrong_stationary_rho_for_current_only", 1e-3),
                                ("omitted_reset_gap_cost_chain", 1e-4)):
            rows = [r for r in negative_controls
                    if r["configuration"] == config["name"] and r["type"] == kind]
            maximum = max((r["normalized_separation"] for r in rows), default=0)
            negative_summary.append({"configuration": config["name"], "type": kind,
                "maximum_normalized_separation": maximum, "required_above": threshold,
                "passed": maximum > threshold})

    expected_rows = {"inverse": 42, "states": 210, "activity": 336}
    actual_rows = {"inverse": len(inverses), "states": len(states), "activity": len(activity)}
    failed = [index for index, row in enumerate(checks) if not row["passed"]]
    result = {
        "schema": "hepta.hcsn.hx-cost-boundary.qualification.v1",
        "protocol": "pre-execution frozen local roster and gates",
        "expected_manifest_sha256": expected_manifest_sha,
        "source_sha256": manifest["source_sha256"],
        "precision_digits": 80,
        "oracle_input_rule": "all float inputs mapped by mp.mpf(float)",
        "oracle_derivatives": "independent 80-digit central differences through re-solved costs",
        "candidate_derivatives": "analytic implicit and same-generator renewal chain",
        "financial_parameter_gradients": False,
        "current_only_future_activity_defined": False,
        "global_external_cost_phase_numerically_qualified": False,
        "expected_rows": expected_rows, "actual_rows": actual_rows,
        "configuration_rows": configuration_rows,
        "inverse_rows": inverses, "state_rows": states, "activity_rows": activity,
        "checks": checks, "failed_check_indices": failed, "exceptions": exceptions,
        "negative_controls": negative_controls, "negative_control_summary": negative_summary,
        "rejection_checks": refusals,
        "risk_trace_rows": sum(not row["two_sided_risk_derivative_claimed"] for row in states),
        "wall_seconds": time.monotonic()-began,
        "versions": {"python": sys.version, "mpmath": mp.__version__,
                     "numpy": np.__version__, "scipy": scipy.__version__},
    }
    result["passed"] = (not failed and not exceptions and actual_rows == expected_rows
                        and all(r["passed"] for r in negative_summary)
                        and all(r["passed"] for r in refusals))
    result["summary"] = {
        "passed": result["passed"], "expected_rows": expected_rows, "actual_rows": actual_rows,
        "checks": len(checks), "failed_checks": len(failed), "exceptions": len(exceptions),
        "rejections_passed": sum(r["passed"] for r in refusals), "rejections": len(refusals),
        "risk_trace_rows": result["risk_trace_rows"], "wall_seconds": result["wall_seconds"],
        "max_normalized_error_by_gate": {
            gate: max((r["normalized_error"] for r in checks if r["gate"] == gate), default=0)
            for gate in gates},
        "max_gated_relative_error_by_gate": {
            gate: max((r["relative_error"] for r in checks
                       if r["gate"] == gate and r["relative_gate_applied"]), default=0)
            for gate in gates},
        "negative_controls": negative_summary,
    }
    RUN_JOURNAL.update(stage="completed")
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-manifest-sha", required=True)
    parser.add_argument("--out", type=Path, default=HERE/"result_v1.json")
    args = parser.parse_args()
    if args.out.exists() or args.out.with_name(args.out.stem+"_summary.json").exists():
        raise FileExistsError("Create-only result already exists; use a new versioned identity")
    try:
        result = run(args.expected_manifest_sha)
    except Exception as exc:
        fatal = {"stage": RUN_JOURNAL.get("stage"), "type": type(exc).__name__,
                 "message": str(exc), "traceback": traceback.format_exc()}
        partial_checks = RUN_JOURNAL.get("checks", [])
        result = {
            "schema": "hepta.hcsn.hx-cost-boundary.qualification.v1",
            "passed": False, "expected_manifest_sha256": args.expected_manifest_sha,
            "fatal_failure": fatal, "partial_journal": RUN_JOURNAL,
            "summary": {
                "passed": False, "fatal_stage": fatal["stage"],
                "fatal_type": fatal["type"], "fatal_message": fatal["message"],
                "checks": len(partial_checks),
                "failed_checks": sum(not item["passed"] for item in partial_checks),
                "actual_rows": {
                    "inverse": len(RUN_JOURNAL.get("inverse_rows", [])),
                    "states": len(RUN_JOURNAL.get("state_rows", [])),
                    "activity": len(RUN_JOURNAL.get("activity_rows", [])),
                },
                "wall_seconds": time.monotonic()-RUN_JOURNAL.get("began_monotonic", time.monotonic()),
            },
        }
    result = json_safe(result)
    with args.out.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    summary = {
        **result["summary"], "result_sha256": sha256(args.out),
        "manifest_sha256": args.expected_manifest_sha,
    }
    with args.out.with_name(args.out.stem+"_summary.json").open("x") as handle:
        json.dump(summary, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps(summary, indent=2))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()

