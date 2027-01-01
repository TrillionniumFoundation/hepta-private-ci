"""One frozen qualification of complete coupled count laws and physical feedback."""

import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time
import traceback
import types


def digest(data):
    return hashlib.sha256(data).hexdigest()


def identity(case):
    return digest(json.dumps(case, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True, allow_nan=True).encode("utf-8"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    manifest_path = Path(args.manifest).resolve()
    root, out = manifest_path.parent, Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=False)
    wall, cpu = time.perf_counter(), time.process_time()
    checks, calls, completed, identities, raw, maxima, results = [], [], [], {}, {}, {}, {}
    measured = dict(control_evaluations=0, passage_cdf=0, passage_survival=0,
                    passage_density=0, cdf_derivatives=0)
    error, model_phase_entered = None, False
    journals = {name: (out/(name+".jsonl")).open("w", encoding="utf-8")
                for name in ("CHECKS", "CALLS")}

    def save(name, value):
        (out/name).write_text(json.dumps(value, sort_keys=True, indent=2,
            allow_nan=False)+"\n", encoding="utf-8")

    def append(name, value):
        journals[name].write(json.dumps(value, sort_keys=True, allow_nan=False)+"\n")
        journals[name].flush()

    def check(name, condition, details=None):
        row = dict(name=name, passed=bool(condition), details=details)
        checks.append(row)
        append("CHECKS", row)
        if not condition:
            raise AssertionError(name)

    def call(name, function):
        nonlocal model_phase_entered
        model_phase_entered = True
        index = len(calls)
        calls.append(name)
        append("CALLS", dict(index=index, name=name, phase="entered"))
        try:
            value = function()
        except Exception as exc:
            append("CALLS", dict(index=index, name=name, phase="failed",
                error_type=type(exc).__name__, error=str(exc)))
            raise
        append("CALLS", dict(index=index, name=name, phase="returned"))
        return value

    def compare(name, actual, expected, group, *, relative=None, floor=0.0, absolute=None, scale=None):
        expected = float(expected)
        check(name+":finite", not isinstance(actual, bool) and isinstance(actual, (int, float))
              and math.isfinite(actual) and math.isfinite(expected))
        error_value = abs(actual-expected)
        threshold = (relative*abs(expected)+floor if relative is not None else
                     absolute if absolute is not None else 2e-10*(1+(abs(expected) if scale is None else scale)))
        scaled = error_value/(1+(abs(expected) if scale is None else scale))
        if scaled > maxima.get(group, {}).get("scaled_error", -1):
            maxima[group] = dict(name=name, actual=actual, reference=expected,
                absolute_error=error_value, scaled_error=scaled, gate=threshold)
        check(name, error_value <= threshold,
              dict(actual=actual, reference=expected, absolute_error=error_value, gate=threshold))

    try:
        manifest_bytes = manifest_path.read_bytes()
        manifest = json.loads(manifest_bytes)
        roles = {"core", "control", "cost", "candidate", "reference", "cases",
                 "reference_protocol", "api_schema", "protocol", "driver"}
        check("complete_roles", len(manifest["files"]) == len(roles) and
              {row["role"] for row in manifest["files"]} == roles)
        for row in manifest["files"]:
            path = (root/row["path"]).resolve()
            check("contained:"+row["role"], path.is_relative_to(root))
            data = path.read_bytes()
            identities[row["role"]] = dict(path=str(path), bytes=len(data), sha256=digest(data))
            raw[row["role"]] = data
            check("identity:"+row["role"], len(data) == row["bytes"] and digest(data) == row["sha256"])
        check("driver_identity", digest(Path(__file__).read_bytes()) == identities["driver"]["sha256"])
        protocol, reference_protocol, api = [json.loads(raw[k]) for k in
                                            ("protocol", "reference_protocol", "api_schema")]
        cases = json.loads(raw["cases"])
        check("frozen_protocol", protocol["status"] == "frozen_before_first_numerical_execution"
              and protocol["case_count"] == 12 and protocol["scaled_absolute_tolerance"] == 2e-10)
        for role in roles-{"protocol", "driver"}:
            check("bound:"+role, identities[role]["sha256"] == protocol["source_hashes"][role])
        check("fixed_panel", len(cases) == 12 and [case["id"] for case in cases] == api["case_ids"])
        check("independent_contract", reference_protocol["cases"]["sha256"] == identities["cases"]["sha256"]
              and reference_protocol["reference_working_precision_digits"] == 100
              and reference_protocol["ordinary_gate"]["tolerance"] == 2e-10
              and reference_protocol["rare_gates"]["relative_tolerance"] == 1e-8
              and reference_protocol["rare_gates"]["absolute_floor"] == 1e-110
              and reference_protocol["rare_gates"]["absolute_tolerance"] == 2e-10
              and reference_protocol["pde_gates"]["tolerance"] == 2e-10)
        save("INPUT_IDENTITIES.json", {k: {f: v[f] for f in ("bytes", "sha256")} for k, v in identities.items()})

        def load(name, role):
            module = types.ModuleType(name)
            module.__file__ = identities[role]["path"]
            sys.modules[name] = module
            exec(compile(raw[role], module.__file__, "exec"), module.__dict__)
            return module

        core = load("transient_reference", "core")
        control = load("entropy_control", "control")
        load("count_potential", "cost")
        candidate = load("coupled_entropy_control", "candidate")
        reference = load("independent_coupled_reference", "reference")
        for owner, name, key in ((control, "evaluate_control", "control_evaluations"),
                (core, "passage_cdf", "passage_cdf"), (core, "passage_density", "passage_density"),
                (control, "passage_survival", "passage_survival"),
                (control, "cdf_derivatives", "cdf_derivatives")):
            original = getattr(owner, name)

            def counted(*args, _original=original, _key=key, **kwargs):
                measured[_key] += 1
                return _original(*args, **kwargs)

            setattr(owner, name, counted)
        import mpmath
        import numpy
        import scipy
        save("ENVIRONMENT.json", dict(python=sys.version, platform=platform.platform(),
            numpy=numpy.__version__, scipy=scipy.__version__, mpmath=mpmath.__version__))
        scalar_fields = ("psi", "log_psi", "value", "baseline", "kl", "energy_cost",
                         "objective", "passive_regret", "psi_T", "V_T")
        physical_fields = ("psi_x", "psi_xx", "psi_z", "V_x", "V_xx", "V_z", "u_star", "Z")
        import re

        def matches(path, pattern):
            return re.fullmatch(re.escape(pattern).replace(r"\*", r"\d+"), path) is not None

        def equation_scale(result, case, hjb):
            scale = abs(float(result["V_T" if hjb else "psi_T"]))
            for cell, row in zip(case["cells"], result["cells"]):
                if cell["kind"] == "active":
                    first = float(row["V_x" if hjb else "psi_x"])
                    second = float(row["V_xx" if hjb else "psi_xx"])
                    scale += abs(cell["beta"]*first)+abs(cell["diffusion"]*second)
                    if hjb:
                        scale += abs(cell["diffusion"]/case["temperature"]*first*first)
                else:
                    scale += abs(float(row["V_z" if hjb else "psi_z"]))
            return scale

        structure = reference_protocol["support_and_structure"]
        rare_gate = reference_protocol["rare_gates"]
        algebra = reference_protocol["algebraic_gates"]
        for case in cases:
            name = case["id"]
            rare = name == rare_gate["case_id"]
            before_identity = identity(case)
            save(name+".case.json", case)
            expected = call(name+":reference100", lambda: reference.run_reference(case))
            save(name+".reference100.json", expected)
            before_calls = dict(measured)
            actual = call(name+":candidate", lambda: candidate.evaluate_coupled_control(case))
            save(name+".candidate.json", actual)
            deltas = {key: measured[key]-before_calls[key] for key in measured}
            save(name+".kernel_calls.json", deltas)
            counters = actual["counters"]
            check(name+":input_unchanged", identity(case) == before_identity)
            check(name+":bounds", actual["complete_event_bounds"] == expected["complete_event_bounds"] ==
                  structure["expected_complete_event_bounds"][name])
            check(name+":joint_grid", len(actual["joint"]) == len(expected["joint"]) ==
                  counters["joint_rows"] == math.prod(n+1 for n in actual["complete_event_bounds"]))
            check(name+":exact_cost_grid", counters["exact_joint_cost_rows"] == counters["joint_rows"])
            for measured_key, declared_key in (("control_evaluations", "control_evaluations"),
                    ("passage_cdf", "cdf_queries"), ("passage_survival", "survival_queries"),
                    ("cdf_derivatives", "derivative_terms")):
                check(name+":calls:"+measured_key, deltas[measured_key] == counters[declared_key])
            check(name+":density_calls", deltas["passage_density"] <= deltas["cdf_derivatives"])
            check(name+":no_simulation_or_solver", all(counters[key] == 0 for key in
                ("time_steps", "sampled_paths", "policy_iterations", "dense_solves")))
            check(name+":actual_independent_derivatives", expected["precision_digits"] == 100
                  and expected["counters"]["mp_diff_calls"] > 0 and expected["counters"]["grid_visits"] > 0)
            numeric = {}

            def collect(path, a, b):
                if b is None:
                    check(name+":"+path+":null", a is None)
                elif isinstance(b, list):
                    check(name+":"+path+":length", isinstance(a, list) and len(a) == len(b))
                    for j, (x, y) in enumerate(zip(a, b)):
                        collect(path+f"[{j}]", x, y)
                else:
                    compare(name+":"+path, a, b, "ordinary")
                    numeric[path] = (a, float(b))

            for field in scalar_fields:
                collect(field, actual[field], expected[field])
            for j, (a, b) in enumerate(zip(actual["joint"], expected["joint"])):
                check(name+f":joint[{j}]:counts", a["counts"] == b["counts"])
                supported = all(n <= limit for n, limit in zip(a["counts"],
                                structure["expected_true_max_counts"][name]))
                for field in ("passive", "optimal", "cost"):
                    collect(f"joint[{j}]."+field, a[field], b[field])
                    if field != "cost":
                        check(name+f":joint[{j}]:support:"+field,
                              a[field] > 0 and float(b[field]) > 0 if supported else
                              a[field] == 0 and float(b[field]) == 0)
            for field in ("passive_means", "optimal_means", "optimal_covariance", "cost_gradient", "cost_hessian"):
                collect(field, actual[field], expected[field])
            check(name+":cost_order", actual["cost_parameter_order"] == expected["cost_parameter_order"])
            check(name+":physical_cell_count", len(actual["cells"]) == len(expected["cells"]) == len(case["cells"]))
            for i, (a, b, cell) in enumerate(zip(actual["cells"], expected["cells"], case["cells"])):
                check(name+f":cell[{i}]:state", a["kind"] == b["kind"] == cell["kind"]
                      and a["prior_count"] == b["prior_count"] == cell["count"])
                compare(name+f":cell[{i}]:conditional_mass", a["conditional_weight_sum"],
                        1.0, "conditional_mass", absolute=2e-10)
                for field in physical_fields:
                    collect(f"cells[{i}]."+field, a[field], b[field])
                if cell["kind"] == "active":
                    compare(name+f":cell[{i}]:feedback_identity", a["u_star"],
                            -2*cell["diffusion"]*a["V_x"]/case["temperature"], "identities")
                else:
                    check(name+f":cell[{i}]:own_age_noise", a["u_star"] == a["Z"] == 0)
            if rare:
                for path, (a, b) in numeric.items():
                    if any(matches(path, pattern) for pattern in rare_gate["relative_fields"]):
                        check(name+":rare_nonzero:"+path, b != 0)
                        compare(name+":rare:"+path, a, b, "rare_relative",
                                relative=1e-8, floor=1e-110)
                    if path in rare_gate["absolute_fields"]:
                        compare(name+":rare_absolute:"+path, a, b, "rare_absolute", absolute=2e-10)
            zero_patterns = []
            for i in structure["inactive_future_cells"].get(name, []):
                zero_patterns += [field.replace("[i]", f"[{i}]")
                                  for field in structure["inactive_future_cell_zeros"]]
            if name == structure["all_age_atom_case_id"]:
                zero_patterns += structure["all_age_atom_zero_fields"]
                for path in structure["all_age_atom_exact_one_fields"]:
                    a, b = numeric[path]
                    check(name+":atom_one:"+path, a == b == 1)
                for path in structure["all_age_atom_value_fields_equal_terminal_cost"]:
                    a, b = numeric[path]
                    check(name+":atom_value:"+path, a == b == case["terminal_cost"])
            for path, (a, b) in numeric.items():
                if any(matches(path, pattern) for pattern in zero_patterns):
                    check(name+":structural_zero:"+path, a == 0 and abs(b) <= 1e-70)
            for field in ("passive", "optimal"):
                compare(name+":"+field+"_mass", math.fsum(row[field] for row in actual["joint"]),
                        1.0, "mass", absolute=2e-10)
            check(name+":nonnegative_entropies", min(actual["kl"], actual["energy_cost"],
                  actual["passive_regret"]) >= 0)
            compare(name+":objective_identity", actual["objective"], actual["value"], "identities")
            compare(name+":regret_identity", actual["baseline"]-actual["value"],
                    actual["passive_regret"], "identities")
            for i, row in enumerate(actual["cost_hessian"]):
                for j, value in enumerate(row):
                    compare(name+f":hessian_symmetry[{i}][{j}]", value, actual["cost_hessian"][j][i],
                            "hessian_symmetry", absolute=2e-10)
            for field in ("linear_residual", "hjb_residual"):
                for label, result in (("candidate", actual), ("reference", expected)):
                    compare(name+":"+label+":"+field, float(result[field]), 0.0, "pde_"+label,
                            scale=equation_scale(result, case, field == "hjb_residual"))
                    if name == structure["all_age_atom_case_id"]:
                        check(name+":atom_zero:"+label+":"+field, float(result[field]) == 0)
            if name in algebra["bernoulli_odds_case_ids"]:
                q = {tuple(row["counts"]): row["optimal"] for row in actual["joint"]}
                log_odds = math.fsum([math.log(q[1, 1]), math.log(q[0, 0]),
                                     -math.log(q[1, 0]), -math.log(q[0, 1])])
                compare(name+":coupled_log_odds", log_odds, -case["pair_costs"][0][2]/case["temperature"],
                        "coupled_log_odds", absolute=2e-10)
            if name == algebra["separable_case_id"]:
                for path in algebra["separable_zero_fields"]:
                    compare(name+":separable:"+path, numeric[path][0], 0.0, "separable", absolute=2e-10)
            history_gate = reference_protocol["history_integer_cancellation_gates"]
            if name == history_gate["case_id"]:
                check(name+":exact_joint_counts", [row["counts"] for row in actual["joint"]] ==
                      history_gate["joint_counts_exact"])
                check(name+":exact_joint_costs", [row["cost"] for row in actual["joint"]] ==
                      history_gate["exact_cost_rows"] == [float(row["cost"]) for row in expected["joint"]])
                p = float(expected["joint"][1]["passive"])
                psi = 1-p+p/math.e
                for field, target in (("psi", psi), ("baseline", case["terminal_cost"]+p),
                        ("value", case["terminal_cost"]-math.log(psi))):
                    compare(name+":closed_form:"+field, actual[field], target, "history_closed_form")
                compare(name+":closed_form:mean", actual["optimal_means"][0],
                        p/math.e/psi, "history_closed_form")
                check(name+":positive_active_control", actual["cells"][0]["u_star"] > 0)
                check(name+":no_age_control", actual["cells"][1]["u_star"] == actual["cells"][1]["Z"] == 0)
                check(name+":prior_retained", [row["prior_count"] for row in actual["cells"]] ==
                      history_gate["prior_counts_unchanged"])
                compare(name+":history_gradient", actual["cost_gradient"][2],
                        63*actual["cost_gradient"][0], "history_gradient")
                check(name+":inactive_cost_gradient", actual["cost_gradient"][1] == 0)
            results[name] = actual
            completed.append(name)
            save("COMPLETED_CASES.json", completed)
        check("history_changes_the_control_law", any(abs(a-b) > 1e-4 for a, b in zip(
            results["pair_bernoulli_history"]["optimal_means"], results["pair_bernoulli_penalty"]["optimal_means"])))

        def changed(case_index=0, root_changes=None, cell_index=None, cell_changes=None):
            case = copy.deepcopy(cases[case_index])
            case.update(root_changes or {})
            if cell_index is not None:
                case["cells"][cell_index].update(cell_changes)
            return case

        rare_underflow = changed(10, {"hit_costs": [0.0, 0.0], "pair_costs": [[0, 1, 0.0]]})
        for cell in rare_underflow["cells"]:
            cell["beta"] = 48.0
        guards = [
            ("extra_root_field", changed(root_changes={"extra": 1}), {}),
            ("invalid_id", changed(root_changes={"id": True}), {}),
            ("empty_cells", changed(root_changes={"cells": []}), {}),
            ("five_cells", changed(root_changes={"cells": (cases[0]["cells"]*3)[:5]}), {}),
            ("extra_cell_field", changed(cell_index=0, cell_changes={"extra": 1}), {}),
            ("boolean_count", changed(cell_index=0, cell_changes={"count": True}), {}),
            ("negative_count", changed(cell_index=0, cell_changes={"count": -1}), {}),
            ("count_budget", changed(cell_index=0, cell_changes={"count": 65}), {}),
            ("wrong_cost_size", changed(root_changes={"hit_costs": [0.2]}), {}),
            ("nan_hit_cost", changed(root_changes={"hit_costs": [math.nan, .2]}), {}),
            ("duplicate_pair", changed(root_changes={"pair_costs": [[0, 1, .2], [0, 1, .3]]}), {}),
            ("unsorted_pairs", changed(7, {"pair_costs": [[1, 2, .2], [0, 1, .3]]}), {}),
            ("reversed_pair", changed(root_changes={"pair_costs": [[1, 0, .2]]}), {}),
            ("self_pair", changed(root_changes={"pair_costs": [[0, 0, .2]]}), {}),
            ("nonfinite_pair", changed(root_changes={"pair_costs": [[0, 1, math.inf]]}), {}),
            ("zero_temperature", changed(root_changes={"temperature": 0}), {}),
            ("subnormal_temperature", changed(root_changes={"temperature": 5e-324}), {}),
            ("negative_horizon", changed(root_changes={"time": -.1}), {}),
            ("zero_diffusion", changed(cell_index=0, cell_changes={"diffusion": 0}), {}),
            ("invalid_age", changed(cell_index=0, cell_changes={"kind": "refractory", "coordinate": .5}), {}),
            ("active_trigger_boundary", changed(cell_index=0, cell_changes={"coordinate": 0}), {}),
            ("event_budget", changed(root_changes={"time": 10}), {}),
            ("joint_budget", changed(), {"max_joint_states": 3}),
            ("joint_budget_boolean", changed(), {"max_joint_states": True}),
            ("complete_log_span", changed(root_changes={"hit_costs": [1000., 0.]}), {}),
            ("positive_joint_underflow", rare_underflow, {}),
            ("entropy_underflow", changed(root_changes={"hit_costs": [1e100, 1e100],
                                                       "temperature": 1e300}), {}),
        ]
        check("guard_panel_size", len(guards) == protocol["guard_count"] == 27)
        for name, case, kwargs in guards:
            before_identity = identity(case)
            try:
                call("guard:"+name, lambda: candidate.evaluate_coupled_control(case, **kwargs))
            except (ValueError, ArithmeticError) as exc:
                check("guard:"+name, True, dict(type=type(exc).__name__, message=str(exc)))
            else:
                check("guard:"+name, False)
            check("guard_input_unchanged:"+name, identity(case) == before_identity)
        check("frozen_inputs_unchanged", manifest_path.read_bytes() == manifest_bytes and all(
            digest(Path(row["path"]).read_bytes()) == row["sha256"] for row in identities.values()))
        check("complete_panel", len(completed) == 12)
    except Exception as exc:
        error = dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc())
    finally:
        for journal in journals.values():
            journal.close()
        result = dict(schema="hepta.coupled-control-qualification-result.v2-exact-cost",
            status="passed" if error is None else "failed", error=error,
            automatic_retry=False, qualification_entry_attempts=1,
            scientific_invocations=int(model_phase_entered), model_phase_entered=model_phase_entered,
            completed_cases=completed, check_count=len(checks), passed=sum(row["passed"] for row in checks),
            entered_calls=len(calls), measured_kernel_calls=measured, maxima=maxima, checks=checks,
            input_identities={key: {field: value[field] for field in ("bytes", "sha256")}
                              for key, value in identities.items()},
            wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu,
            timing_scope="validation, imports, independent complete-product derivatives, candidate, guards and evidence; excludes provisioning")
        save("RESULT.json", result)
        print(json.dumps({key: result[key] for key in ("status", "check_count", "passed", "completed_cases", "wall_seconds", "error")}))
    return 0 if error is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
