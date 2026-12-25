"""One frozen U11/L11 experiment; import-only preparation does not run this file."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
import warnings

for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_name] = "1"
sys.dont_write_bytecode = True


def load_source(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def finite_array(value, np):
    return np.asarray([] if value is None else value, dtype=np.float64)


def solver_record(answer, error, elapsed_cpu, elapsed_wall):
    if answer is None:
        return {"returned": False, "exception": error, "CPU_seconds": elapsed_cpu, "wall_seconds": elapsed_wall}
    objective = getattr(answer, "fun", None)
    finite_objective = objective is not None and math.isfinite(float(objective))
    return {"returned": True, "status": int(answer.status), "success": bool(answer.success),
            "message": str(answer.message), "iterations": int(getattr(answer, "nit", 0)),
            "numerical_tau": -float(objective) if finite_objective else None,
            "numerical_value_is_not_a_verified_bound": True,
            "CPU_seconds": elapsed_cpu, "wall_seconds": elapsed_wall}


def execute(args, protocol, protocol_raw, common, joint, source_root):
    output = Path(args.output)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    begin_wall, begin_cpu = time.monotonic(), time.process_time()
    result = {"schema": "hepta-two-law-fixed-eta1-result-v1", "experiment_completed": False,
              "protocol": common.pin(protocol_raw), "eta_pair": [1, 1], "phases": [],
              "new_worlds": 0, "new_Actor_calls": 0, "model_forwards": 0, "gradient_calls": 0,
              "new_probability_law_fits": 0, "new_probability_closure_builds": 0,
              "native_calls": 0, "checkpoint_updates": 0, "old_policy_parameters_changed": False,
              "synthetic_backend_LP_dispatches": 0, "all_eta_optimality_claim": False,
              "parameter159_realizability_claim": False, "population_quality_claim": False,
              "secondary_is_new_holdout": False, "production_adoption": False,
              "physical_compute_price": "unknown", "candidate": None, "solver_runs": []}
    legacy = None

    def counts():
        return {"this_experiment": dict(common.COUNTS),
                "reused_probability_module": dict(legacy.COUNTS) if legacy is not None else {}}

    def phase(label):
        row = {"ordinal": len(result["phases"]), "label": label,
               "CPU_seconds": time.process_time() - begin_cpu,
               "wall_seconds": time.monotonic() - begin_wall, "counts": counts()}
        result["phases"].append(row)
        common.write(output / ("PHASE_%02d.json" % row["ordinal"]), row)

    def timeout(signum, frame):
        raise TimeoutError("frozen two-law experiment resource limit")

    def write_pmf(prefix, pmf):
        extent = sum(path.stat().st_size for path in output.iterdir() if path.is_file())
        common.need(extent + 4 * 2500000 <= common.MAX_TOTAL, "reserve maximum four-part PMF output")
        return legacy.write_pmf(prefix, pmf, output)

    try:
        common.need(not sys.flags.optimize, "normal Python assertions required")
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        resource.setrlimit(resource.RLIMIT_CPU, (protocol["resources"]["CPU_soft_seconds"], protocol["resources"]["CPU_hard_seconds"]))
        resource.setrlimit(resource.RLIMIT_AS, (protocol["resources"]["address_space_bytes"], protocol["resources"]["address_space_bytes"]))
        resource.setrlimit(resource.RLIMIT_FSIZE, (common.MAX_FILE, common.MAX_FILE))
        signal.signal(signal.SIGXCPU, timeout)
        signal.signal(signal.SIGALRM, timeout)
        signal.alarm(protocol["resources"]["wall_seconds"])
        common.write(output / "PROTOCOL.json", protocol_raw, binary=True)
        phase("bind_frozen_original_inputs_and_probability_module")
        legacy = common.load_legacy(source_root / "reference/legacy_probability.py", protocol["sources"]["reference/legacy_probability.py"])
        files, source_pin = legacy.archive_read(args.input_archive, protocol["inputs"]["support_archive"])
        saved = common.load_saved_zip(args.potential_archive, protocol["inputs"]["potential_archive"], protocol["inputs"]["potential_members"])
        inherited = json.loads(common.pinned(args.inherited_result, protocol["inputs"]["inherited_primary_result"]))
        common.need(inherited["optimization_bounds"]["upper"]["Q64"][1] == protocol["inherited_primary_upper_Q64"], "inherited primary upper identity")
        nodes, rho, defects, correction = joint.load_inputs(legacy, files, saved)
        budgets, roots, root_pmfs = joint.baselines(legacy, files, nodes)
        for law, key in enumerate(("primary_baselines", "secondary_baselines")):
            old = inherited[key]["support_safe"]
            old_metrics = old["metrics"] if law == 0 else old
            for metric in ("mean", "CVaR", "calls", "J"):
                common.need(legacy.record(roots[law][metric])["sha256"] == old_metrics[metric]["sha256"], "own-law immediate terminal reference binding")
        inherited_upper = common.checked(F(protocol["inherited_primary_upper_Q64"], 1 << 64) - roots[0]["J"])
        common.need(inherited_upper >= 0, "inherited upper covers the feasible zero-gain baseline")
        result["input_identities"] = {"source": source_pin, "potential": protocol["inputs"]["potential_archive"],
                                      "primary_global_result": protocol["inputs"]["inherited_primary_result"]}
        result["secondary_row_normalization_correction"] = common.rec(correction)
        result["baselines"] = [{"law": law, "E6_budgets": {key: common.rec(q) for key, q in budgets[law].items()},
                                "root_SUBMIT0": {key: common.rec(q) for key, q in roots[law].items()}} for law in range(2)]
        result["inherited_primary_gain_upper"] = common.rec(inherited_upper)
        result["inherited_upper_scope"] = "minimax gain is at most the earlier primary all-eta upper minus its own immediate SUBMIT0 J"
        phase("import_and_verify_frozen_numerical_environment")
        import numpy as np
        import scipy
        from scipy import sparse
        from scipy.optimize import linprog
        from scipy.optimize._highspy import _core
        highs = ".".join(str(getattr(_core, "HIGHS_VERSION_" + part)) for part in ("MAJOR", "MINOR", "PATCH"))
        actual = {"python": ".".join(map(str, sys.version_info[:3])), "numpy": np.__version__,
                  "scipy": scipy.__version__, "highs": highs}
        common.need(actual == protocol["environment_versions"], "frozen environment mismatch; no solver dispatched")
        result["environment"] = {**actual, "python_build": sys.version, "affinity": sorted(os.sched_getaffinity(0)),
                                 "thread_environment": {name: os.environ[name] for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")},
                                 "installation_performed": False}
        common.write(output / "ENVIRONMENT.json", result["environment"])
        phase("build_two_exact_matrices")
        problems = {name: joint.matrix(legacy, nodes, rho, defects, budgets, roots, tightened)
                    for name, tightened in (("U11", False), ("L11", True))}
        matrix_pins = {}
        for name, problem in problems.items():
            joint.check_existing_root_baseline(problem)
            matrix_pins[name] = common.write(output / (name + "_MATRIX.private.bin"), joint.matrix_bytes(problem), binary=True)
        result["matrices"] = {name: {"identity": matrix_pins[name], "nonnegative_variables": p["tau"],
                                     "free_variables": 1, "equalities": len(p["eq"]), "inequalities": len(p["ub"])}
                              for name, p in problems.items()}
        answers = {}
        for name in ("U11", "L11"):
            problem = joint.float_problem(problems[name], np, sparse)
            phase("dispatch_" + name + "_once")
            common.count("numerical_LP_dispatch_intents")
            common.write(output / (name + "_DISPATCH.json"), {"name": name, "ordinal": common.COUNTS["numerical_LP_dispatch_intents"],
                         "matrix": matrix_pins[name], "method": protocol["solver"]["method"], "options": protocol["solver"]["options"]})
            cpu, wall = time.process_time(), time.monotonic()
            answer, error = None, None
            with warnings.catch_warnings(record=True) as issued:
                warnings.simplefilter("always")
                try:
                    common.count("numerical_LP_dispatches")
                    answer = linprog(**problem, method=protocol["solver"]["method"], options=protocol["solver"]["options"])
                    common.count("numerical_LP_returns")
                except (ValueError, RuntimeError) as exception:
                    error = {"type": type(exception).__name__, "message": str(exception)}
            record = solver_record(answer, error, time.process_time() - cpu, time.monotonic() - wall)
            record.update(name=name, warnings=[str(item.message) for item in issued])
            result["solver_runs"].append(record)
            common.write(output / (name + "_SOLVER.json"), record)
            if answer is not None:
                arrays = {"x": finite_array(getattr(answer, "x", None), np)}
                for group in ("eqlin", "ineqlin", "lower", "upper"):
                    block = getattr(answer, group, None)
                    for key in ("marginals", "residual"):
                        arrays[group + "_" + key] = finite_array(getattr(block, key, None), np)
                stream = io.BytesIO()
                np.savez_compressed(stream, **arrays)
                common.write(output / (name + "_SOLVER_RAW.private.npz"), stream.getvalue(), binary=True)
            answers[name] = answer
        common.need(common.COUNTS["numerical_LP_dispatches"] == 2, "exactly two numerical dispatches")
        phase("verify_U11_exact_dual_or_retain_inherited_upper")
        certified, dual = joint.dual_upper(problems["U11"], answers["U11"])
        common.write(output / "U11_EXACT_DUAL.json", dual)
        upper = min(inherited_upper, certified) if certified is not None else inherited_upper
        common.need(upper >= 0, "verified upper must cover root baseline")
        result["fixed_eta_joint_upper"] = common.rec(upper)
        result["upper_uses_U11_dual"] = certified is not None and certified <= inherited_upper
        result["U11_dual"] = dual
        result["certified_lower"] = common.rec(F(0))
        selected = answers["L11"]
        can_construct = (selected is not None and selected.status == 0 and selected.success
                         and selected.x is not None and len(selected.x) == problems["L11"]["n"]
                         and all(math.isfinite(float(x)) for x in selected.x))
        if can_construct:
            phase("construct_one_u32_policy_and_durably_freeze_before_evaluation")
            proposal, construction = joint.construct_policy(problems["L11"], selected.x)
            proposal_record = joint.policy_record(legacy, proposal, "single_L11_u32_proposal")
            proposal_pin = common.write(output / "PROPOSAL_POLICY.private.json", proposal_record)
            common.write(output / "PROPOSAL_FRACTIONS.private.json", {"fractions": dict(common.EXACT)})
            pmfs, values, checks, pmf_artifacts = [], [], [], []
            for law in range(2):
                phase("evaluate_original_law_" + str(law) + "_once")
                common.count("original_law_PMF_evaluations_started")
                pmf, occupancy = legacy.actual_pmf(nodes[law], proposal, problems["L11"]["cols"])
                common.count("original_law_PMF_evaluations_completed")
                pmfs.append(pmf)
                metric, gate = joint.evaluate_metrics(legacy, pmf, budgets[law], roots[law])
                values.append(metric)
                checks.append(gate)
                pmf_artifacts.append(write_pmf("PROPOSAL_LAW" + str(law) + "_", pmf))
                common.write(output / ("PROPOSAL_LAW" + str(law) + "_CHECK.json"),
                             {"law": law, "policy": proposal_pin, "metrics": {key: common.rec(q) for key, q in metric.items()},
                              "gates": gate, "PMF": pmf_artifacts[-1], "occupied_columns": sum(q > 0 for q in occupancy)})
            common.need(legacy.COUNTS["new_actual_root_pmf_evaluations"] == 2, "exactly two original-law PMFs")
            phase("one_closed_form_root_budget_repair_and_two_analytical_mixtures")
            final, weight, repair = joint.root_budget_repair(proposal, values, roots, budgets)
            final_pin = common.write(output / "FINAL_POLICY.private.json", joint.policy_record(legacy, final, "closed_form_root_mixture_of_the_one_proposal"))
            final_values, final_gates, final_artifacts = [], [], []
            for law in range(2):
                pmf = joint.mixture_pmf(root_pmfs[law], pmfs[law], weight)
                metric, gate = joint.evaluate_metrics(legacy, pmf, budgets[law], roots[law])
                for key in ("mean", "calls", "hinge1"):
                    common.need(metric[key] == (1 - weight) * roots[law][key] + weight * values[law][key], "analytical mixture linear identity")
                common.need(metric["fixed_hinge_gain"] == weight * values[law]["fixed_hinge_gain"], "negative gain cannot be repaired")
                common.need(gate["all_fixed_hinge_budgets"] and gate["actual_CVaR_risk"], "exact repaired budgets")
                final_values.append(metric)
                final_gates.append(gate)
                final_artifacts.append(write_pmf("FINAL_LAW" + str(law) + "_", pmf))
            gain = min(value["fixed_hinge_gain"] for value in final_values)
            actual_gain = min(value["actual_CVaR_gain"] for value in final_values)
            lower = max(F(0), gain)
            common.need(lower <= upper, "independent feasible lower and rigorous upper must agree")
            result["certified_lower"] = common.rec(lower)
            result["candidate"] = {"proposal_policy": proposal_pin, "construction": construction,
                                   "proposal_metrics": [{key: common.rec(q) for key, q in metric.items()} for metric in values],
                                   "proposal_gates": checks, "proposal_PMFS": pmf_artifacts,
                                   "root_budget_repair": repair, "final_policy": final_pin,
                                   "final_metrics": [{key: common.rec(q) for key, q in metric.items()} for metric in final_values],
                                   "final_gates": final_gates, "final_PMFS": final_artifacts,
                                   "joint_fixed_hinge_gain": common.rec(gain), "joint_actual_CVaR_gain": common.rec(actual_gain),
                                   "both_fixed_hinge_gains_strictly_positive": gain > 0,
                                   "both_actual_CVaR_gains_strictly_positive": actual_gain > 0,
                                   "negative_or_zero_candidate_retained": gain <= 0,
                                   "new_graph_evaluations_for_final_mixture": 0,
                                   "final_policy_always_recorded_even_when_not_an_improvement": True}
            result["fixed_eta_interval_gap"] = common.rec(upper - lower)
        else:
            result["candidate_not_constructed_reason"] = "L11 did not return status0/success and a finite full primal vector; no retry or replacement"
            result["fixed_eta_interval_gap"] = common.rec(upper)
        phase("completed_without_adoption")
        result["experiment_completed"] = True
    except BaseException as error:
        result["failure"] = {"type": type(error).__name__, "message": str(error), "phase": result["phases"][-1]["label"] if result["phases"] else None}
        traceback.print_exc()
    finally:
        signal.alarm(0)
        result["counts"] = counts()
        result["CPU_seconds"] = time.process_time() - begin_cpu
        result["wall_seconds_before_final_artifact_writes"] = time.monotonic() - begin_wall
        result["max_RSS_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        common.write(output / "FRACTIONS.private.json", {"schema": "hepta-exact-rational-dictionary-v1", "fractions": common.EXACT})
        common.write(output / "RESULT.json", result)
        artifact_manifest = {path.name: common.pin(path.read_bytes()) for path in sorted(output.iterdir()) if path.is_file()}
        common.write(output / "ARTIFACTS.json", {"files": artifact_manifest, "original_scientific_bytes": True})
        print(json.dumps({"experiment_completed": result["experiment_completed"], "counts": result["counts"],
                          "failure": result.get("failure"), "RESULT": artifact_manifest["RESULT.json"]}, sort_keys=True), flush=True)
    return 0 if result["experiment_completed"] else 1


def main():
    parser = argparse.ArgumentParser()
    for name in ("protocol", "protocol-sha256", "input-archive", "potential-archive", "inherited-result", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    source_root = Path(__file__).resolve().parent
    protocol_raw = Path(args.protocol).read_bytes()
    if sha256(protocol_raw).hexdigest() != args.protocol_sha256:
        raise ValueError("protocol raw-byte identity mismatch")
    protocol = json.loads(protocol_raw)
    if protocol["schema"] != "hepta-two-law-fixed-eta1-protocol-v1":
        raise ValueError("protocol schema")
    for name, expected in protocol["sources"].items():
        raw = (source_root / name).read_bytes()
        if {"bytes": len(raw), "sha256": sha256(raw).hexdigest()} != expected:
            raise ValueError("actual source identity mismatch: " + name)
    os.umask(0o077)
    common = load_source("common", source_root / "common.py")
    joint = load_source("joint", source_root / "joint.py")
    return execute(args, protocol, protocol_raw, common, joint, source_root)


if __name__ == "__main__":
    raise SystemExit(main())
