"""Frozen qualification of pure rate proposals and analytic value sensitivities."""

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


def identity(case):
    return digest(json.dumps(case, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True, allow_nan=False).encode("utf-8"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    manifest_path = Path(args.manifest).resolve()
    root, out = manifest_path.parent, Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=False)
    wall, cpu = time.perf_counter(), time.process_time()
    checks, calls, completed, identities, raw, maxima = [], [], [], {}, {}, {}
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

    def compare(name, actual, expected, group, *, relative=None, floor=0.0, absolute=None):
        expected = float(expected)
        check(name+":finite", not isinstance(actual, bool) and isinstance(actual, (int, float))
              and math.isfinite(actual) and math.isfinite(expected))
        error_value = abs(actual-expected)
        threshold = (relative*abs(expected)+floor if relative is not None else
                     absolute if absolute is not None else 2e-10*(1+abs(expected)))
        scaled = error_value/(1+abs(expected))
        if scaled > maxima.get(group, {}).get("scaled_error", -1):
            maxima[group] = dict(name=name, actual=actual, reference=expected,
                absolute_error=error_value, scaled_error=scaled, gate=threshold)
        check(name, error_value <= threshold,
              dict(actual=actual, reference=expected, absolute_error=error_value, gate=threshold))

    try:
        manifest_bytes = manifest_path.read_bytes()
        manifest = json.loads(manifest_bytes)
        roles = {"core", "control", "candidate", "reference", "rate_cases", "sensitivity_cases",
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
        rate_cases, sensitivity_cases = [json.loads(raw[k]) for k in ("rate_cases", "sensitivity_cases")]
        check("frozen_protocol", protocol["status"] == "frozen_before_first_numerical_execution"
              and protocol["rate_case_count"] == 13 and protocol["sensitivity_case_count"] == 8
              and protocol["scaled_absolute_tolerance"] == 2e-10)
        for role in roles-{"protocol", "driver"}:
            check("bound:"+role, identities[role]["sha256"] == protocol["source_hashes"][role])
        check("fixed_rate_panel", len(rate_cases) == 13 and [c["id"] for c in rate_cases] ==
              api["run_rate_reference"]["rate_case_ids"])
        check("fixed_sensitivity_panel", len(sensitivity_cases) == 8 and [c["id"] for c in sensitivity_cases] ==
              api["run_sensitivity_reference"]["sensitivity_case_ids"])
        check("independent_contract", reference_protocol["rate_cases"]["sha256"] == identities["rate_cases"]["sha256"]
              and reference_protocol["sensitivity_cases"]["sha256"] == identities["sensitivity_cases"]["sha256"]
              and reference_protocol["reference_working_precision_digits"] == 100
              and reference_protocol["ordinary_gate"]["tolerance"] == 2e-10
              and reference_protocol["rate_gates"]["absolute_ideal_parameter_tolerance"] == 2e-10
              and reference_protocol["sensitivity_gates"]["nonzero_relative_tolerance"] == 1e-6)
        save("INPUT_IDENTITIES.json", {k: {f: v[f] for f in ("bytes", "sha256")} for k, v in identities.items()})

        def load(name, role):
            module = types.ModuleType(name)
            module.__file__ = identities[role]["path"]
            sys.modules[name] = module
            exec(compile(raw[role], module.__file__, "exec"), module.__dict__)
            return module

        core = load("transient_reference", "core")
        control = load("entropy_control", "control")
        candidate = load("rate_edit", "candidate")
        reference = load("independent_rate_reference", "reference")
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
        for case in rate_cases:
            name = case["id"]
            physical = {key: value for key, value in case.items() if key != "target"}
            original_identity = identity(physical)
            save(name+".case.json", case)
            expected = call(name+":reference_ideal100", lambda: reference.run_rate_reference(case))
            save(name+".reference_ideal100.json", expected)
            before_calls = dict(measured)
            actual = call(name+":candidate", lambda: candidate.prepare_single_event_rate_edit(physical, case["target"]))
            save(name+".candidate.json", actual)
            deltas = {key: measured[key]-before_calls[key] for key in measured}
            save(name+".kernel_calls.json", deltas)
            check(name+":actual_control_calls", deltas["control_evaluations"] == actual["evaluated_control_calls"] == 2)
            check(name+":unchanged_input", identity(physical) == original_identity and actual["original_case"] == physical)
            proposed = actual["proposed_case"]
            check(name+":only_hit_cost_changes", set(proposed) == set(physical) and all(
                proposed[key] == physical[key] for key in physical if key != "hit_cost"))
            check(name+":identities", actual["original_case_sha256"] == original_identity and
                  actual["proposed_case_sha256"] == identity(proposed))
            check(name+":complete_support", actual["before"]["complete_event_bound"] ==
                  actual["after"]["complete_event_bound"] == expected["complete_event_bound"]
                  and [r["number"] for r in actual["after"]["counts"] if r["passive"] > 0] == [0, 1])
            check(name+":preserved_passive_law", [r["passive"] for r in actual["before"]["counts"]] ==
                  [r["passive"] for r in actual["after"]["counts"]])
            compare(name+":ideal_ratio", actual["analytic_ratio"], expected["ideal_ratio"], "ideal_ratio", absolute=2e-10)
            compare(name+":ideal_kappa", proposed["hit_cost"], expected["ideal_kappa"], "ideal_kappa", absolute=2e-10)
            compare(name+":target_energy", actual["control_energy"], expected["target_energy"], "target_energy")
            compare(name+":ideal_value", actual["after"]["value"], expected["ideal_value"], "ideal_value")
            compare(name+":actual_target", actual["achieved_mean"], case["target"], "actual_target", absolute=2e-10)
            check(name+":reported_mean_error", actual["absolute_error"] == abs(actual["achieved_mean"]-case["target"]))
            for field, number in (("s", 0), ("p", 1)):
                compare(name+":"+field, actual["before"]["counts"][number]["passive"], expected[field], "passive_probability")
                if name in reference_protocol["rate_gates"]["rare_case_ids"]:
                    compare(name+":rare:"+field, actual["before"]["counts"][number]["passive"], expected[field],
                            "rare_probability", relative=1e-8, floor=1e-110)
            written = call(name+":reference_actual_writeback100", lambda: reference.run_sensitivity_reference(proposed))
            save(name+".reference_actual_writeback100.json", written)
            compare(name+":written_mean", actual["after"]["optimal_moments"]["mean"], written["optimal_mean"], "written_mean")
            compare(name+":written_reference_target", float(written["optimal_mean"]), case["target"],
                    "written_reference_target", absolute=2e-10)
            compare(name+":written_energy", actual["after"]["energy_cost"],
                    float(physical["temperature"])*float(written["kl"]), "written_energy")
            compare(name+":written_value", actual["after"]["value"], written["value"], "written_value")
            check(name+":nonnegative_energy", actual["control_energy"] >= 0 and float(written["kl"]) >= 0)
            if physical["kind"] == "refractory":
                check(name+":current_age_control", actual["after"]["u_star"] == actual["after"]["Z"] == 0)
            if name == "rate_exact_support_endpoint":
                check(name+":exact_support_zero", actual["after"]["counts"][2]["passive"] ==
                      actual["after"]["counts"][2]["optimal"] == 0)
            completed.append(name)
            save("COMPLETED_CASES.json", completed)

        for case in sensitivity_cases:
            name = "sensitivity_"+case["id"]
            before_identity = identity(case)
            save(name+".case.json", case)
            expected = call(name+":reference100", lambda: reference.run_sensitivity_reference(case))
            save(name+".reference100.json", expected)
            before_calls = dict(measured)
            actual = call(name+":candidate", lambda: candidate.value_sensitivities(case))
            save(name+".candidate.json", actual)
            deltas = {key: measured[key]-before_calls[key] for key in measured}
            save(name+".kernel_calls.json", deltas)
            check(name+":actual_control_calls", deltas["control_evaluations"] == actual["evaluated_control_calls"] == 1)
            check(name+":input_identity", identity(case) == before_identity == actual["case_sha256"])
            check(name+":derivative_order", actual["hessian_order"] == expected["parameter_order"] == ["hit_cost", "temperature"])
            compare(name+":value", actual["result"]["value"], expected["value"], "sensitivity_value")
            compare(name+":mean", actual["result"]["optimal_moments"]["mean"], expected["optimal_mean"], "sensitivity_mean")
            compare(name+":variance", actual["variance"], expected["optimal_variance"], "centered_variance")
            zeros = set(reference_protocol["sensitivity_gates"]["structural_zeros"].get(case["id"], []))
            fields = [("gradient."+key, actual["gradient"][key], expected["gradient"][key])
                      for key in ("hit_cost", "temperature")]
            fields += [(f"hessian[{i}][{j}]", actual["hessian"][i][j], expected["hessian"][i][j])
                       for i in range(2) for j in range(2)]
            for field, a, b in fields:
                compare(name+":"+field, a, b, "cost_derivatives")
                if field in zeros:
                    check(name+":structural_zero:"+field, a == 0 and abs(float(b)) <= 1e-70)
                else:
                    check(name+":nonzero_reference:"+field, float(b) != 0)
                    compare(name+":relative:"+field, a, b, "cost_derivatives_relative", relative=1e-6, floor=1e-110)
            completed.append(name)
            save("COMPLETED_CASES.json", completed)

        example = {key: value for key, value in rate_cases[0].items() if key != "target"}
        guards = [
            ("target_zero", dict(example), 0.0),
            ("target_one", dict(example), 1.0),
            ("target_negative", dict(example), -.1),
            ("target_above_one", dict(example), 1.1),
            ("target_nan", dict(example), math.nan),
            ("target_infinity", dict(example), math.inf),
            ("target_boolean", dict(example), True),
            ("extra_case_field", dict(example, extra=1), .5),
            ("no_event_atom", dict(example, time=0), .5),
            ("multiple_event_support", dict(example, time=1.25), .5),
            ("edit_exceeds_log_span", dict(example), 5e-324),
            ("invalid_temperature", dict(example, temperature=0), .5),
        ]
        check("guard_panel_size", len(guards) == protocol["guard_count"] == 12)
        for name, case, target in guards:
            before_identity = identity(case)
            try:
                call("guard:"+name, lambda: candidate.prepare_single_event_rate_edit(case, target))
            except ValueError as exc:
                check("guard:"+name, True, dict(type=type(exc).__name__, message=str(exc)))
            else:
                check("guard:"+name, False)
            check("guard_input_unchanged:"+name, identity(case) == before_identity)
        check("frozen_inputs_unchanged", manifest_path.read_bytes() == manifest_bytes and all(
            digest(Path(row["path"]).read_bytes()) == row["sha256"] for row in identities.values()))
        check("complete_panel", len(completed) == 21)
    except Exception as exc:
        error = dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc())
    finally:
        for journal in journals.values():
            journal.close()
        result = dict(schema="hepta.rate-edit-qualification-result.v1",
            status="passed" if error is None else "failed", error=error,
            automatic_retry=False, qualification_entry_attempts=1,
            scientific_invocations=int(model_phase_entered), model_phase_entered=model_phase_entered,
            completed_cases=completed, check_count=len(checks), passed=sum(row["passed"] for row in checks),
            entered_calls=len(calls), measured_kernel_calls=measured, maxima=maxima, checks=checks,
            input_identities={key: {field: value[field] for field in ("bytes", "sha256")}
                              for key, value in identities.items()},
            wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu,
            timing_scope="validation, imports, independent ideal/writeback/derivative references, candidate, guards and evidence; excludes provisioning")
        save("RESULT.json", result)
        print(json.dumps({key: result[key] for key in ("status", "check_count", "passed", "completed_cases", "wall_seconds", "error")}))
    return 0 if error is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
