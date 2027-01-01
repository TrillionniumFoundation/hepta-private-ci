"""Frozen analytic-control qualification with independent high-precision outputs."""

import argparse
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    manifest_path = Path(args.manifest).resolve()
    root = manifest_path.parent
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=False)
    wall, cpu = time.perf_counter(), time.process_time()
    checks, calls, completed, identities, raw, maxima, actuals = [], [], [], {}, {}, {}, {}
    kernel_calls = dict(passage_cdf=0, passage_survival=0, cdf_derivatives=0, passage_density=0)
    error, model_phase_entered = None, False
    journal = (out / "CALLS.jsonl").open("w", encoding="utf-8")
    check_journal = (out / "CHECKS.jsonl").open("w", encoding="utf-8")

    def save(name, value):
        (out / name).write_text(json.dumps(value, sort_keys=True, indent=2,
            allow_nan=False) + "\n", encoding="utf-8")

    def check(name, condition, details=None):
        row = dict(name=name, passed=bool(condition), details=details)
        checks.append(row)
        check_journal.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
        check_journal.flush()
        if not condition:
            raise AssertionError(name)

    def call(name, function):
        nonlocal model_phase_entered
        model_phase_entered = True
        index = len(calls)
        calls.append(name)
        journal.write(json.dumps(dict(index=index, name=name, phase="entered")) + "\n")
        journal.flush()
        try:
            value = function()
        except Exception as exc:
            journal.write(json.dumps(dict(index=index, name=name, phase="failed",
                error_type=type(exc).__name__, error=str(exc))) + "\n")
            journal.flush()
            raise
        journal.write(json.dumps(dict(index=index, name=name, phase="returned")) + "\n")
        journal.flush()
        return value

    def compare(name, actual, expected, group, scale=None):
        check(name + ":finite", not isinstance(actual, bool) and isinstance(actual, (int, float))
              and math.isfinite(actual) and math.isfinite(float(expected)))
        expected = float(expected)
        scale = 1+abs(expected) if scale is None else scale
        error_value = abs(actual-expected)/scale
        if error_value > maxima.get(group, {}).get("scaled_error", -1):
            maxima[group] = dict(name=name, actual=actual, reference=expected,
                                 scale=scale, scaled_error=error_value)
        check(name, error_value <= 2e-10,
              dict(actual=actual, reference=expected, scaled_error=error_value))

    try:
        manifest_bytes = manifest_path.read_bytes()
        manifest = json.loads(manifest_bytes)
        roles = {"core", "candidate", "reference", "cases", "reference_protocol",
                 "api_schema", "protocol", "driver"}
        check("complete_unique_roles", len(manifest["files"]) == len(roles) and
              {entry["role"] for entry in manifest["files"]} == roles)
        for entry in manifest["files"]:
            role, path = entry["role"], (root / entry["path"]).resolve()
            check("contained:" + role, path.is_relative_to(root))
            data = path.read_bytes()
            identities[role] = dict(path=str(path), bytes=len(data), sha256=digest(data))
            check("identity:" + role, len(data) == entry["bytes"] and digest(data) == entry["sha256"])
            raw[role] = data
        check("executed_driver_identity", digest(Path(__file__).read_bytes()) == identities["driver"]["sha256"])
        protocol = json.loads(raw["protocol"])
        reference_protocol = json.loads(raw["reference_protocol"])
        api_schema = json.loads(raw["api_schema"])
        cases = json.loads(raw["cases"])
        check("frozen_contract", protocol["status"] == "frozen_before_first_numerical_execution" and
              protocol["case_count"] == 34 and protocol["scaled_absolute_tolerance"] == 2e-10 and
              protocol["tiny_relative_tolerance"] == 1e-6 and protocol["tiny_absolute_floor"] == 1e-30)
        for role in roles - {"protocol", "driver"}:
            check("contract_binding:" + role, protocol["source_hashes"][role] == identities[role]["sha256"])
        check("case_set", len(cases) == 34 and len({case["id"] for case in cases}) == 34 and
              [case["id"] for case in cases] == api_schema["case_ids"])
        check("independent_contract", reference_protocol["case_file_sha256"] == identities["cases"]["sha256"]
              and reference_protocol["reference_working_precision_digits"] == 100
              and reference_protocol["ordinary_gate"]["tolerance"] == 2e-10
              and reference_protocol["tiny_entropy_gate"]["relative_tolerance"] == 1e-6
              and reference_protocol["tiny_entropy_gate"]["absolute_floor"] == 1e-30)
        tail_gates = reference_protocol["added_case_gates"]
        check("tail_extension_contract", reference_protocol["base32_gates_unchanged"] and
              tail_gates["relative_probability_gate"]["relative_tolerance"] == 1e-8 and
              tail_gates["relative_probability_gate"]["absolute_floor"] == 1e-110 and
              tail_gates["absolute_gate"]["absolute_tolerance"] == 2e-10)
        save("INPUT_IDENTITIES.json", {role: {k: v[k] for k in ("bytes", "sha256")}
             for role, v in identities.items()})

        def load(name, role):
            module = types.ModuleType(name)
            module.__file__ = identities[role]["path"]
            sys.modules[name] = module
            exec(compile(raw[role], module.__file__, "exec"), module.__dict__)
            return module

        core = load("transient_reference", "core")
        candidate = load("entropy_control", "candidate")
        reference = load("entropy_control_independent_reference", "reference")
        for owner, name in ((core, "passage_cdf"), (core, "passage_density"),
                            (candidate, "cdf_derivatives"), (candidate, "passage_survival")):
            original = getattr(owner, name)

            def measured(*args, _function=original, _name=name, **kwargs):
                kernel_calls[_name] += 1
                return _function(*args, **kwargs)

            setattr(owner, name, measured)
        import mpmath
        import numpy
        import scipy
        save("ENVIRONMENT.json", dict(python=sys.version, platform=platform.platform(),
            numpy=numpy.__version__, scipy=scipy.__version__, mpmath=mpmath.__version__))
        numeric_fields = (api_schema["return"]["always_numeric_string_fields"] +
                          api_schema["return"]["nullable_numeric_string_fields"])
        for case in cases:
            name = case["id"]
            save(name + ".case.json", case)
            expected = call(name + ":reference100", lambda: reference.run_reference(case))
            save(name + ".reference100.json", expected)
            before = dict(kernel_calls)
            actual = call(name + ":candidate", lambda: candidate.evaluate_control(case))
            save(name + ".candidate.json", actual)
            measured_calls = {key: kernel_calls[key]-before[key] for key in kernel_calls}
            save(name + ".kernel_calls.json", measured_calls)
            check(name + ":measured_kernel_counts", measured_calls["passage_cdf"] ==
                  actual["counters"]["cdf_queries"] and measured_calls["cdf_derivatives"] ==
                  actual["counters"]["derivative_terms"] and measured_calls["passage_survival"] ==
                  actual["counters"]["survival_queries"], measured_calls)
            check(name + ":structure", actual["id"] == expected["id"] == name and
                  actual["complete_event_bound"] == expected["complete_event_bound"] and
                  actual["atoms"] == expected["atoms"] and expected["precision_digits"] == 100)
            check(name + ":complete_counts", len(actual["counts"]) == len(expected["counts"]) ==
                  actual["complete_event_bound"]+1)
            for n, (a, b) in enumerate(zip(actual["counts"], expected["counts"])):
                check(name + f":count_label:{n}", a["number"] == b["number"] == n)
                for field in ("passive", "optimal"):
                    compare(name + f":count:{n}:{field}", a[field], b[field], "count_probabilities")
                    check(name + f":probability_range:{n}:{field}", 0 <= a[field] <= 1+2e-10)
            for section in ("passive_moments", "optimal_moments"):
                check(name + ":moment_keys:" + section, set(actual[section]) == set(expected[section]) ==
                      {"mean", "second_moment"})
                for field in actual[section]:
                    compare(name + ":" + section + ":" + field, actual[section][field],
                            expected[section][field], "count_moments")
            for field in numeric_fields:
                a, b = actual[field], expected[field]
                if b is None:
                    check(name + ":null:" + field, a is None)
                elif field not in ("linear_residual", "hjb_residual"):
                    compare(name + ":" + field, a, b, field)
            beta, D, lam = case["beta"], case["diffusion"], case["temperature"]
            if case["kind"] == "active":
                linear_scale = 1+abs(actual["psi_T"])+abs(beta*actual["psi_x"])+abs(D*actual["psi_xx"])
                hjb_scale = (1+abs(actual["V_T"])+abs(beta*actual["V_x"])+abs(D*actual["V_xx"])
                             +abs(D/lam*actual["V_x"]**2))
            else:
                linear_scale = 1+abs(actual["psi_T"])+abs(actual["psi_z"])
                hjb_scale = 1+abs(actual["V_T"])+abs(actual["V_z"])
                check(name + ":no_control_before_release", actual["u_star"] == actual["Z"] == 0)
            for field, scale in (("linear_residual", linear_scale), ("hjb_residual", hjb_scale)):
                compare(name + ":" + field, actual[field], expected[field], field, scale)
                check(name + ":zero_equation:" + field, abs(actual[field])/scale <= 2e-10)
            for field in ("passive", "optimal"):
                compare(name + ":mass:" + field, math.fsum(row[field] for row in actual["counts"]),
                        1.0, "probability_mass")
            compare(name + ":objective_identity", actual["objective"], actual["value"], "objective_identity")
            compare(name + ":coupled_control", actual["u_star"],
                    -math.sqrt(2*D)/lam*actual["Z"], "coupled_control")
            compare(name + ":stable_passive_regret", actual["baseline"]-actual["value"],
                    actual["passive_regret"], "regret_identity")
            check(name + ":nonnegative_energy_regret", min(actual["kl"], actual["energy_cost"],
                  actual["passive_regret"]) >= 0)
            check(name + ":cost_directed_count_change", case["hit_cost"]*(actual["passive_moments"]["mean"]-
                  actual["optimal_moments"]["mean"]) >= -2e-10)
            check(name + ":zero_simulation_solver", all(actual["counters"][key] == 0
                  for key in ("time_steps", "sampled_paths", "dense_solves", "policy_iterations")))
            if name in ("tiny_negative_kappa", "tiny_positive_kappa"):
                for field in ("kl", "energy_cost", "passive_regret"):
                    value = float(expected[field])
                    check(name + ":tiny_relative:" + field,
                          abs(actual[field]-value) <= 1e-6*abs(value)+1e-30,
                          dict(actual=actual[field], reference=value))
            if case["hit_cost"] == 0:
                check(name + ":zero_cost_identity", actual["value"] == actual["baseline"] == case["terminal_cost"]
                      and actual["psi"] == 1 and actual["log_psi"] == actual["u_star"] == actual["Z"] ==
                      actual["kl"] == actual["energy_cost"] == actual["passive_regret"] == 0)
            if name in tail_gates["scope"]:
                support = tail_gates["support"][name]
                check(name + ":tail_bound", actual["complete_event_bound"] == support["complete_event_bound"])
                relative_items = []
                for n in support["strictly_positive_rows"]:
                    for field in ("passive", "optimal"):
                        a, b = actual["counts"][n][field], float(expected["counts"][n][field])
                        check(name + f":strictly_positive:{n}:{field}", a > 0 and b > 0)
                        relative_items.append((f"count:{n}:{field}", a, b))
                for n in support["exact_zero_rows"]:
                    check(name + f":structural_zero:{n}", all(actual["counts"][n][field] ==
                          float(expected["counts"][n][field]) == 0 for field in ("passive", "optimal")))
                relative_items += [(field, actual[field], float(expected[field]))
                    for field in ("psi", "psi_T", "psi_x", "psi_xx")]
                relative_items += [("optimal_moments:"+field, actual["optimal_moments"][field],
                    float(expected["optimal_moments"][field])) for field in ("mean", "second_moment")]
                for field, a, b in relative_items:
                    check(name + ":rare_relative:" + field, abs(a-b) <= 1e-8*abs(b)+1e-110,
                          dict(actual=a, reference=b, absolute_error=abs(a-b)))
                for field in tail_gates["absolute_gate"]["fields"]:
                    check(name + ":rare_absolute:" + field,
                          abs(actual[field]-float(expected[field])) <= 2e-10,
                          dict(actual=actual[field], reference=float(expected[field])))
                lower = 4*math.exp(-361/4)/(847*math.sqrt(math.pi))
                upper = 44*math.exp(-361/4)/(8417*math.sqrt(math.pi))
                check(name + ":mills_survival", lower < actual["counts"][0]["passive"] < upper
                      and lower < float(expected["counts"][0]["passive"]) < upper,
                      dict(lower=lower, actual=actual["counts"][0]["passive"], upper=upper))
                check(name + ":value_mills_upper", actual["value"] < 96.25 and float(expected["value"]) < 96.25)
                if name == "rare_survival_single_event_high_cost":
                    check(name + ":single_mills_interval", all(-math.log(upper+math.exp(-200)) <
                          value < 361/4+math.log(847*math.sqrt(math.pi)/4)
                          for value in (actual["value"], float(expected["value"]))))
            actuals[name] = actual
            completed.append(name)
            save("COMPLETED_CASES.json", completed)

        base = actuals["matrix_beta_positive_kappa_positive"]
        shifted = actuals["constant_terminal_shift"]
        check("terminal_shift_keeps_control_law", all(base[key] == shifted[key]
              for key in reference_protocol["terminal_shift_check"]["unchanged_fields"]))
        for field in ("value", "baseline", "objective"):
            compare("terminal_shift:" + field, shifted[field]-base[field], -1.875, "terminal_shift")
        first, second = [actuals[name]["counts"][0]["passive"] for name in tail_gates["scope"]]
        check("same_first_survival", abs(first-second) <= 1e-8*abs(first)+1e-110,
              dict(single_event=first, intermediate_counts=second))
        example = dict(cases[0])

        def changed(**values):
            return dict(example, **values)

        missing = dict(example)
        del missing["hit_cost"]
        guards = [
            ("missing_field", lambda: candidate.evaluate_control(missing), ValueError),
            ("extra_field", lambda: candidate.evaluate_control(changed(extra=1)), ValueError),
            ("long_id", lambda: candidate.evaluate_control(changed(id="x"*129)), ValueError),
            ("zero_temperature", lambda: candidate.evaluate_control(changed(temperature=0)), ValueError),
            ("negative_temperature", lambda: candidate.evaluate_control(changed(temperature=-1)), ValueError),
            ("subnormal_temperature", lambda: candidate.evaluate_control(changed(temperature=5e-324)), ValueError),
            ("boolean_cost", lambda: candidate.evaluate_control(changed(hit_cost=True)), ValueError),
            ("infinite_terminal", lambda: candidate.evaluate_control(changed(terminal_cost=math.inf)), ValueError),
            ("zero_active_position", lambda: candidate.evaluate_control(changed(coordinate=0)), ValueError),
            ("age_at_h", lambda: candidate.evaluate_control(changed(kind="refractory", coordinate=.25)), ValueError),
            ("negative_time", lambda: candidate.evaluate_control(changed(time=-1)), ValueError),
            ("complete_log_span", lambda: candidate.evaluate_control(changed(hit_cost=1000)), ValueError),
            ("cost_ratio_underflow", lambda: candidate.evaluate_control(changed(hit_cost=1e-320, temperature=1e308)), ArithmeticError),
            ("one_term_limit", lambda: candidate.evaluate_control(example, max_terms=1), ValueError),
            ("boolean_term_limit", lambda: candidate.evaluate_control(example, max_terms=True), ValueError),
            ("raised_term_limit", lambda: candidate.evaluate_control(example, max_terms=65), ValueError),
            ("full_65th_term", lambda: candidate.evaluate_control(changed(time=16.0)), ValueError),
            ("age_rounding", lambda: candidate.evaluate_control(changed(kind="refractory", refractory=1.0,
                coordinate=math.nextafter(1.0, 0.0), time=.75*(1-math.nextafter(1.0, 0.0)))), ArithmeticError),
            ("subnormal_diffusion", lambda: candidate.evaluate_control(changed(diffusion=5e-324)), ArithmeticError),
            ("drift_ratio_overflow", lambda: candidate.evaluate_control(changed(beta=1e308, diffusion=1e-300)), ArithmeticError),
            ("underresolved_survival", lambda: candidate.evaluate_control(changed(coordinate=1e-30)), ArithmeticError),
            ("survival_underflow", lambda: candidate.evaluate_control(changed(beta=100, diffusion=1,
                coordinate=1, reset=1, refractory=2, time=1, hit_cost=200, temperature=1)), ArithmeticError),
            ("reachable_count_underflow", lambda: candidate.evaluate_control(changed(beta=0, diffusion=1,
                coordinate=1000, reset=1, refractory=2, time=1, hit_cost=200, temperature=1)), ArithmeticError),
            ("entropy_underflow_before_temperature_scaling", lambda: candidate.evaluate_control(
                changed(hit_cost=1e100, temperature=1e300)), ArithmeticError),
        ]
        check("guard_panel_size", len(guards) == protocol["guard_count"] == 24)
        for name, function, expected_type in guards:
            try:
                call("guard:" + name, function)
            except expected_type as exc:
                check("guard:" + name, True, dict(type=type(exc).__name__, message=str(exc)))
            else:
                check("guard:" + name, False)
        check("all_frozen_inputs_unchanged", manifest_path.read_bytes() == manifest_bytes and
              all(digest(Path(v["path"]).read_bytes()) == v["sha256"] for v in identities.values()))
        check("complete_panel", len(completed) == 34)
    except Exception as exc:
        error = dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc())
    finally:
        journal.close()
        check_journal.close()
        result = dict(schema="hepta.entropy-control-qualification-result.v1",
            status="passed" if error is None else "failed", error=error, automatic_retry=False,
            qualification_entry_attempts=1, model_phase_entered=model_phase_entered,
            scientific_invocations=int(model_phase_entered), completed_cases=completed,
            check_count=len(checks), passed=sum(x["passed"] for x in checks),
            entered_calls=len(calls), maxima=maxima, checks=checks,
            measured_kernel_calls=kernel_calls,
            input_identities={role: {k: v[k] for k in ("bytes", "sha256")} for role, v in identities.items()},
            wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu,
            timing_scope="validation, imports, independent reference, candidate, guards and evidence writes; excludes provisioning")
        save("RESULT.json", result)
        print(json.dumps({k: result[k] for k in ("status", "check_count", "passed", "completed_cases", "wall_seconds", "error")}))
    return 0 if error is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
