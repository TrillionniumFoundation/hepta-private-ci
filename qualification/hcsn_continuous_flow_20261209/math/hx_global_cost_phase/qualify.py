"""Create-only qualification of the scalar global cost phase reference."""
import argparse
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
JOURNAL = {"stage": "not_started", "rows": [], "checks": [],
           "representation_checks": [], "semantic_checks": [],
           "configuration_failures": []}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safe_json(value):
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, dict):
        return {str(k): safe_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe_json(v) for v in value]
    return value


def run(expected_manifest):
    began = time.monotonic()
    JOURNAL.update(stage="manifest", began=began)
    manifest_path = HERE/"SOURCE_MANIFEST.json"
    if digest(manifest_path) != expected_manifest:
        raise ValueError("Unexpected source-manifest identity")
    manifest = json.loads(manifest_path.read_text())
    source_checks = {}
    JOURNAL["source_sha256"] = source_checks
    for name, expected in manifest["source_sha256"].items():
        source_checks[name] = digest(ROOT/name)
        if source_checks[name] != expected:
            raise ValueError("Source identity mismatch: "+name)
    JOURNAL["stage"] = "imports"

    import mpmath as mp
    import numpy as np
    import scipy
    from hx_exact_reference import Parameters
    from hx_global_cost_phase.model import GlobalCostPhase, PhaseDomainError, STATE_NAMES
    from hx_global_cost_phase.oracle import PhaseOracle
    mp.mp.dps = 80
    cases = json.loads((HERE/"cases.json").read_text())
    gates = cases["gates"]
    checks = JOURNAL["checks"]
    semantic_checks = JOURNAL["semantic_checks"]
    representation_checks = JOURNAL["representation_checks"]
    rows = JOURNAL["rows"]
    configurations = []
    JOURNAL["configurations"] = configurations
    smallest = mp.mpf(float.fromhex("0x0.0000000000001p-1022"))

    def packed(value):
        if isinstance(value, mp.mpf):
            return mp.nstr(value, 90)
        if isinstance(value, dict):
            return {str(k): packed(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [packed(v) for v in value]
        return value

    def measure(label, actual, reference, gate, identity):
        reference = mp.mpf(reference)
        if gate == "log_state":
            limits = {"absolute": gates["log_state_absolute"]}
        elif gate == "log_flow":
            limits = {"absolute": gates["log_flow_absolute"]}
        else:
            limits = gates[gate]
        finite = isinstance(actual, (int, float)) and math.isfinite(actual)
        absolute = abs(mp.mpf(actual)-reference) if finite else mp.inf
        normalized = absolute/(1+abs(reference))
        relative = absolute/abs(reference) if reference else None
        primary_absolute = "absolute" in limits
        primary_limit = limits.get("absolute", limits.get("normalized"))
        primary = absolute if primary_absolute else normalized
        extra = "relative" in limits and abs(reference) >= limits["relative_floor"]
        passed = bool(finite and primary <= primary_limit and
                      (not extra or relative <= limits["relative"]))
        row = {
            "label": label, "identity": identity, "gate": gate,
            "actual": actual, "reference_80digit": mp.nstr(reference, 90),
            "absolute_error_80digit": mp.nstr(absolute, 90),
            "normalized_error": float(normalized),
            "relative_error": None if relative is None else float(relative),
            "primary_absolute": primary_absolute, "primary_limit": primary_limit,
            "relative_gate_applied": bool(extra),
            "relative_limit": limits.get("relative"), "passed": passed,
        }
        checks.append(row)
        return len(checks)-1

    def semantic(label, passed, identity, evidence=None):
        semantic_checks.append({"label": label, "identity": identity,
                                "passed": bool(passed), "evidence": evidence})
        return len(semantic_checks)-1

    def representation(label, actual, reference, log_actual, underflow, identity):
        reference = mp.mpf(reference)
        if not reference:
            kind = "exact_zero"
            passed = actual == 0 and log_actual is None and not underflow
        elif abs(reference) >= 16*smallest:
            kind = "nonzero_representable"
            passed = (actual != 0 and math.isfinite(actual)
                      and (actual > 0) == (reference > 0) and not underflow
                      and log_actual is not None and math.isfinite(log_actual))
        elif abs(reference) < smallest/2:
            kind = "natural_underflow"
            passed = (actual == 0 and underflow and log_actual is not None
                      and math.isfinite(log_actual))
        else:
            kind = "subnormal_rounding_band"
            passed = (underflow == (actual == 0) and log_actual is not None
                      and math.isfinite(log_actual)
                      and (actual == 0 or (actual > 0) == (reference > 0)))
        representation_checks.append({
            "label": label, "identity": identity, "classification": kind,
            "actual": actual, "reference_80digit": mp.nstr(reference, 90),
            "candidate_log_abs": log_actual, "candidate_underflow": underflow,
            "passed": bool(passed),
        })
        return len(representation_checks)-1

    models = {}
    oracles = {}
    row_lookup = {}
    for configuration in cases["configurations"]:
        name = configuration["id"]
        config_record = {"id": name, "configuration": configuration}
        configurations.append(config_record)
        JOURNAL.update(stage="configuration", current_configuration=name)
        try:
            arguments = {**cases["base"], **{k: configuration[k] for k in
                         ("r", "delta", "maturity", "liquidity")}}
            parameters = Parameters(**arguments)
            model = GlobalCostPhase(parameters, reset_gap=configuration["reset_gap"],
                                    delay=configuration["delay"])
            config_record["candidate_setup"] = model.setup
            config_record["solve_attempts"] = model.solve_attempts
            models[name] = model
            oracle = PhaseOracle(parameters, reset_gap=configuration["reset_gap"],
                                 delay=configuration["delay"])
            oracles[name] = oracle
            x = float(configuration["reset_gap"]+cases["observation_offset"])
            times = [float(scale*configuration["delay"]) for scale in cases["time_multipliers"]]
            config_record.update(parameters=asdict(parameters), x=x, times=times,
                                 oracle_constants=packed(oracle.constants()))
            constant_checks = []
            for field, ref in oracle.constants().items():
                constant_checks.append(measure("shape constant "+field, model.setup[field],
                                               ref, "constant", {"configuration": name}))
            config_record["constant_checks"] = constant_checks
            semantic("exact registered exponents",
                     model.gamma == configuration["gamma"] == float(oracle.gamma)
                     and model.eta == configuration["eta"] == float(oracle.eta),
                     {"configuration": name})
            semantic("conservative source domain",
                     model.cell.cash_zero < 0 and model.setup["recovery_margin"] > 0
                     and model.kmax > model.k0 > 0,
                     {"configuration": name})
            roster = []
            for prefix, values in (
                ("small", cases["log_costs_small"]),
                ("matched", [model.ell0+offset for offset in cases["matched_offsets"]]),
                ("active", cases["log_costs_active"]),
                ("phase", cases["log_costs_phase_or_inactive"]),
            ):
                roster.extend((prefix+"_"+str(index), float(ell)) for index, ell in enumerate(values))
            config_record["roster"] = [{"case_id": case_id, "ell": ell} for case_id, ell in roster]
        except Exception as exc:
            failure = {"configuration": name, "type": type(exc).__name__,
                       "message": str(exc), "traceback": traceback.format_exc()}
            JOURNAL["configuration_failures"].append(failure)
            config_record["failure"] = failure
            continue

        for case_id, ell in roster:
            identity = {"configuration": name, "case_id": case_id, "ell": ell}
            row = {"identity": identity, "checks": [], "representation_checks": [],
                   "semantic_checks": []}
            rows.append(row)
            row_lookup[(name, case_id)] = row
            JOURNAL.update(stage="case", current_case=identity)
            try:
                actual = model.evaluate(ell, x=x, times=times)
                row["actual"] = actual
                reference = oracle.evaluate(mp.mpf(ell), x=mp.mpf(x), times=times)
                row["reference"] = packed(reference)
                derivative = oracle.derivatives(mp.mpf(ell), x=mp.mpf(x), times=times)
                row["reference_derivative"] = packed(derivative)
                if ell < 0:
                    row["checks"].append(measure("threshold", actual["solution"]["threshold"],
                                                 reference["threshold"], "threshold", identity))
                    solution = actual["solution"]
                    row["semantic_checks"].append(semantic(
                        "active root invariants",
                        solution["threshold"] < model.a < x and solution["rho"] > 0
                        and solution["q_over_y"] > 0 and solution["delta"] > 0
                        and solution["root_residual_normalized"] <= gates["residual_normalized"],
                        identity, {"residual": solution["root_residual_normalized"]}))
                else:
                    row["semantic_checks"].append(semantic(
                        "no finite surrogate threshold", actual["solution"]["threshold"] is None,
                        identity))
                for field in STATE_NAMES:
                    value = actual["values"][field]
                    ref = reference["values"][field]
                    row["checks"].append(measure(field, value, ref, "state", identity))
                    log_value = actual["log_values"][field]
                    row["representation_checks"].append(representation(
                        field, value, ref, log_value, actual["value_underflow"][field], identity))
                    if ref:
                        row["checks"].append(measure(field+" log magnitude", log_value,
                                                     mp.log(abs(ref)), "log_state", identity))
                    dref = derivative["values"][field]
                    dactual = actual["ell_derivatives"][field]
                    expected_undefined = ell == 0 and (field == "boundary" or
                                                       field == "risk" and oracle.gamma <= 1)
                    if expected_undefined:
                        row["semantic_checks"].append(semantic(
                            field+" undefined phase derivative",
                            dref is None and dactual is None
                            and actual["derivative_status"][field] == "undefined_at_phase",
                            identity))
                    else:
                        row["checks"].append(measure(field+" ell derivative", dactual,
                                                     dref, "derivative", identity))
                        log_derivative = actual["log_abs_ell_derivatives"][field]
                        row["representation_checks"].append(representation(
                            field+" ell derivative", dactual, dref, log_derivative,
                            actual["derivative_underflow"][field], identity))
                        if dref:
                            row["checks"].append(measure(field+" derivative log magnitude",
                                                         log_derivative, mp.log(abs(dref)),
                                                         "log_state", identity))
                        expected_status = ("active_implicit" if ell < 0 else
                                           "phase_C1" if ell == 0 else "inactive_constant")
                        row["semantic_checks"].append(semantic(
                            field+" derivative status",
                            actual["derivative_status"][field] == expected_status, identity))
                for index, (item, ref, dref) in enumerate(zip(
                        actual["activity"], reference["density"], derivative["density"])):
                    flow_identity = {**identity, "time_index": index, "time": times[index]}
                    for label, value, target, log_abs, underflow in (
                        ("density", item["density"], ref, item["log_density"], item["density_underflow"]),
                        ("density ell derivative", item["ell_derivative"], dref,
                         item["log_abs_ell_derivative"], item["derivative_underflow"]),
                    ):
                        row["checks"].append(measure(label, value, target, "flow", flow_identity))
                        row["representation_checks"].append(representation(
                            label, value, target, log_abs, underflow, flow_identity))
                        if target:
                            row["checks"].append(measure(label+" log magnitude", log_abs,
                                                         mp.log(abs(target)), "log_flow", flow_identity))
                if ell == 0:
                    traces = oracle.phase_traces(x)
                    row["reference_phase_traces"] = packed(traces)
                    for field, ref in traces.items():
                        left = actual["phase_traces"][field]["left"]
                        if isinstance(ref, str):
                            row["semantic_checks"].append(semantic(
                                field+" infinite left trace", left == ref, identity))
                        else:
                            row["checks"].append(measure(field+" left phase trace", left,
                                                         ref, "derivative", identity))
            except Exception as exc:
                row["failure"] = {"type": type(exc).__name__, "message": str(exc),
                                  "traceback": traceback.format_exc()}
                continue

    JOURNAL["stage"] = "negative_controls"
    negative = {"naive_distance": [], "raw_boundary_derivative": [],
                "raw_risk_derivative": [], "missing_reset_gap": []}
    JOURNAL["negative_controls"] = negative
    for name, model in models.items():
        if name not in oracles:
            continue
        oracle = oracles[name]
        near = row_lookup.get((name, "active_5"))
        if near and "actual" in near:
            solution = near["actual"]["solution"]
            naive = model.kmax-solution["displayed_cost"]
            negative["naive_distance"].append({
                "configuration": name, "ell": near["identity"]["ell"],
                "naive_delta": naive, "stable_delta": solution["delta"],
                "passed": naive == 0 and solution["delta"] > 0})
        phase = row_lookup.get((name, "phase_0"))
        if phase and "reference_phase_traces" in phase:
            traces = phase["reference_phase_traces"]
            negative["raw_boundary_derivative"].append({
                "configuration": name, "wrong_ordinary_derivative": 0.0,
                "reference_left": traces["boundary"],
                "passed": mp.mpf(traces["boundary"]) != 0
                          and phase["actual"]["ell_derivatives"]["boundary"] is None})
            if model.gamma <= 1:
                negative["raw_risk_derivative"].append({
                    "configuration": name, "wrong_C1_zero_claim": True,
                    "reference_left": traces["risk"],
                    "passed": traces["risk"] == "-infinity"
                              or mp.mpf(traces["risk"]) != 0})
        for case_id in cases["negative_control_flow_case_ids"]:
            row = row_lookup.get((name, case_id))
            if not row or "reference_derivative" not in row:
                continue
            ref = mp.mpf(row["reference_derivative"]["density"][-1])
            correct = row["actual"]["activity"][-1]["ell_derivative"]
            wrong = row["actual"]["activity"][-1]["wrong_without_reset"]
            gap = abs(mp.mpf(wrong)-ref)/abs(ref) if ref else None
            eligible = abs(ref) >= cases["negative_control_flow_reference_floor"]
            negative["missing_reset_gap"].append({
                "configuration": name, "case_id": case_id,
                "correct": correct, "wrong": wrong, "reference_80digit": mp.nstr(ref, 90),
                "relative_gap": None if gap is None else float(gap),
                "eligible": bool(eligible),
                "separated": bool(eligible and gap > cases["negative_control_flow_relative_gap"]),
            })

    JOURNAL["stage"] = "refusals"
    refusals = []
    JOURNAL["refusals"] = refusals
    if models:
        model = next(iter(models.values()))
        x = model.a+cases["observation_offset"]
        valid_time = model.tau
        semantic("positive-elapsed generation endpoint",
                 model.positive_generation_count(256*model.tau) == 256,
                 {"time": 256*model.tau, "delay": model.tau})
        invalids = [
            ("nan_ell", {"ell": math.nan, "x": x, "times": [valid_time]}),
            ("infinite_ell", {"ell": math.inf, "x": x, "times": [valid_time]}),
            ("below_log_range", {"ell": -41., "x": x, "times": [valid_time]}),
            ("above_log_range", {"ell": 5., "x": x, "times": [valid_time]}),
            ("below_active_distance_floor", {"ell": -1e-201, "x": x, "times": [valid_time]}),
            ("initial_stopping_branch", {"ell": -.5, "x": model.a, "times": [valid_time]}),
            ("nonfinite_state", {"ell": -.5, "x": math.nan, "times": [valid_time]}),
            ("zero_time", {"ell": -.5, "x": x, "times": [0.]}),
            ("negative_time", {"ell": -.5, "x": x, "times": [-1.]}),
            ("infinite_time", {"ell": -.5, "x": x, "times": [math.inf]}),
            ("empty_times", {"ell": -.5, "x": x, "times": []}),
            ("too_many_generations", {"ell": -.5, "x": x, "times": [257*model.tau]}),
            ("finite_time_ratio_overflow", {"ell": -.5, "x": x, "times": [1e308]}),
        ]
        for label, kwargs in invalids:
            try:
                model.evaluate(**kwargs)
                refusals.append({"label": label, "passed": False, "exception": None})
            except Exception as exc:
                refusals.append({"label": label, "passed": isinstance(exc, PhaseDomainError),
                                 "exception": {"type": type(exc).__name__, "message": str(exc)}})

    failed_numeric = [i for i, item in enumerate(checks) if not item["passed"]]
    failed_representation = [i for i, item in enumerate(representation_checks) if not item["passed"]]
    failed_semantics = [i for i, item in enumerate(semantic_checks) if not item["passed"]]
    negative_passed = (
        len(negative["naive_distance"]) == 3
        and all(v["passed"] for v in negative["naive_distance"])
        and len(negative["raw_boundary_derivative"]) == 3
        and all(v["passed"] for v in negative["raw_boundary_derivative"])
        and len(negative["raw_risk_derivative"]) == 2
        and all(v["passed"] for v in negative["raw_risk_derivative"])
        and len(negative["missing_reset_gap"]) == 6
        and any(v["separated"] for v in negative["missing_reset_gap"])
    )
    result = {
        "schema": "hepta.hcsn.global-cost-phase.qualification.v1",
        "expected_manifest_sha256": expected_manifest, "source_sha256": source_checks,
        "versions": {"python": sys.version, "numpy": np.__version__,
                     "scipy": scipy.__version__, "mpmath": mp.__version__},
        "precision_digits": mp.mp.dps, "configurations": configurations,
        "configuration_failures": JOURNAL["configuration_failures"],
        "rows": rows, "checks": checks, "representation_checks": representation_checks,
        "semantic_checks": semantic_checks, "failed_numeric_indices": failed_numeric,
        "failed_representation_indices": failed_representation,
        "failed_semantic_indices": failed_semantics,
        "negative_controls": negative, "negative_controls_passed": negative_passed,
        "refusals": refusals, "wall_seconds": time.monotonic()-began,
        "scope": "fixed-shape scalar ell coordinate; finite registered domain; no neural training",
        "raw_boundary_C1_at_phase": False, "uniform_floating_error_proof": False,
        "physical_parameter_gradients_implemented": False,
        "previous_torch_network_extended_to_phase": False,
    }
    result["passed"] = (len(rows) == cases["expected_case_count"]
                        and not result["configuration_failures"]
                        and not any("failure" in row for row in rows)
                        and not failed_numeric and not failed_representation and not failed_semantics
                        and negative_passed and len(refusals) == cases["expected_refusal_count"]
                        and all(v["passed"] for v in refusals))
    maxima = {}
    for gate in sorted({item["gate"] for item in checks}):
        selected = [item for item in checks if item["gate"] == gate]
        maxima[gate] = {
            "normalized": max(item["normalized_error"] for item in selected),
            "absolute": max(float(mp.mpf(item["absolute_error_80digit"])) for item in selected),
            "relative_including_below_floor": max(
                (item["relative_error"] for item in selected if item["relative_error"] is not None),
                default=0),
            "gated_relative": max(
                (item["relative_error"] for item in selected if item["relative_gate_applied"]), default=0),
        }
    result["summary"] = {
        "passed": result["passed"], "configuration_count": len(configurations),
        "case_count": len(rows), "failed_cases": sum("failure" in row for row in rows),
        "numeric_checks": len(checks), "failed_numeric_checks": len(failed_numeric),
        "representation_checks": len(representation_checks),
        "failed_representation_checks": len(failed_representation),
        "semantic_checks": len(semantic_checks), "failed_semantic_checks": len(failed_semantics),
        "natural_underflows": sum(item["classification"] == "natural_underflow"
                                  for item in representation_checks),
        "negative_controls_passed": negative_passed, "refusals_passed": sum(v["passed"] for v in refusals),
        "maxima_by_gate": maxima, "wall_seconds": result["wall_seconds"],
    }
    JOURNAL["stage"] = "completed"
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-manifest-sha", required=True)
    parser.add_argument("--out", type=Path, default=HERE/"result_v1.json")
    args = parser.parse_args()
    summary_path = args.out.with_name(args.out.stem+"_summary.json")
    if args.out.exists() or summary_path.exists():
        raise FileExistsError("Create-only global-phase result already exists")
    try:
        result = run(args.expected_manifest_sha)
    except Exception as exc:
        result = {
            "schema": "hepta.hcsn.global-cost-phase.qualification.v1", "passed": False,
            "expected_manifest_sha256": args.expected_manifest_sha,
            "fatal_failure": {"stage": JOURNAL["stage"], "type": type(exc).__name__,
                              "message": str(exc), "traceback": traceback.format_exc()},
            "partial_journal": JOURNAL,
            "summary": {"passed": False, "fatal_stage": JOURNAL["stage"],
                        "fatal_type": type(exc).__name__, "fatal_message": str(exc),
                        "wall_seconds": time.monotonic()-JOURNAL.get("began", time.monotonic())},
        }
    result = safe_json(result)
    with args.out.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    summary = {**result["summary"], "result_sha256": digest(args.out),
               "manifest_sha256": args.expected_manifest_sha}
    with summary_path.open("x") as handle:
        json.dump(summary, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps(summary, indent=2))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()

