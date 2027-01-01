"""Run one frozen scheduled-clock qualification, retaining every call prefix."""

import argparse
import hashlib
import json
import math
import os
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
    output = Path(args.output_dir).resolve()
    output.mkdir(parents=True, exist_ok=False)
    wall, cpu = time.perf_counter(), time.process_time()
    checks, calls, identities, maxima = [], [], {}, {}
    completed, result_objects, raw_inputs = [], {}, {}
    error, model_phase_entered = None, False
    call_log = (output / "CALLS.jsonl").open("w", encoding="utf-8")
    check_log = (output / "CHECKS.jsonl").open("w", encoding="utf-8")

    def save(name, value):
        (output / name).write_text(json.dumps(value, sort_keys=True, indent=2,
            allow_nan=False) + "\n", encoding="utf-8")

    def check(name, condition, details=None):
        checks.append(dict(name=name, passed=bool(condition), details=details))
        check_log.write(json.dumps(checks[-1], sort_keys=True, allow_nan=False) + "\n")
        check_log.flush()
        if not condition:
            raise AssertionError(name)

    def call(name, function):
        nonlocal model_phase_entered
        model_phase_entered = True
        record = dict(index=len(calls), name=name, phase="entered")
        calls.append(record)
        call_log.write(json.dumps(record, sort_keys=True) + "\n")
        call_log.flush()
        try:
            value = function()
        except Exception as exc:
            record = dict(index=record["index"], name=name, phase="failed",
                          error_type=type(exc).__name__, error=str(exc))
            call_log.write(json.dumps(record, sort_keys=True) + "\n")
            call_log.flush()
            raise
        call_log.write(json.dumps(dict(index=record["index"], name=name,
                                      phase="returned"), sort_keys=True) + "\n")
        call_log.flush()
        return value

    def compare(name, actual, expected, group):
        finite = all(isinstance(x, (int, float)) and not isinstance(x, bool)
                     and math.isfinite(x) for x in (actual, expected))
        check(name + ":finite", finite)
        absolute = abs(actual-expected)
        scaled = absolute/(1+abs(expected))
        prior = maxima.get(group, dict(scaled=-1))
        if scaled > prior["scaled"]:
            maxima[group] = dict(scaled=scaled, absolute=absolute, name=name,
                                 actual=actual, expected=expected)
        check(name, scaled <= 2e-8, dict(actual=actual, expected=expected,
                                       scaled_absolute_error=scaled))

    def compare_laws(name, actual, expected, group):
        check(name + ":exact_structure", actual["id"] == expected["id"] and
              actual["atoms"] == expected["atoms"] and
              actual["complete_event_bound"] == expected["complete_event_bound"])
        for i, (a, b) in enumerate(zip(actual["atoms"], expected["atoms"])):
            check(name + f":atom_kind:{i}", a["kind"] == b["kind"])
            for key in ("coordinate", "mass"):
                compare(name + f":atom:{i}:{key}", a[key], b[key], group)
        for key in ("active_mass", "age_mass"):
            compare(name + ":" + key, actual[key], expected[key], group)
        for key in ("mean", "second_moment"):
            compare(name + ":" + key, actual["moments"][key],
                    expected["moments"][key], group)
        columns = dict(tails=("number",), active_density=("y",),
                       age_density=("z",), event_density=("number", "time"))
        for section, labels in columns.items():
            check(name + ":length:" + section, len(actual[section]) == len(expected[section]))
            for i, (a, b) in enumerate(zip(actual[section], expected[section])):
                check(name + f":labels:{section}:{i}",
                      all(a[key] == b[key] for key in labels))
                compare(name + f":{section}:{i}", a["value"], b["value"], group)

    try:
        manifest_bytes = manifest_path.read_bytes()
        manifest = json.loads(manifest_bytes)
        expected_roles = {"core", "candidate", "reference", "cases", "protocol",
                          "reference_protocol", "driver"}
        check("unique_complete_input_roles", len(manifest["files"]) == len(expected_roles)
              and {row["role"] for row in manifest["files"]} == expected_roles)
        for entry in manifest["files"]:
            path = (root / entry["path"]).resolve()
            check("contained:" + entry["role"], path.is_relative_to(root))
            data = path.read_bytes()
            identity = dict(bytes=len(data), sha256=digest(data))
            check("identity:" + entry["role"], identity ==
                  {key: entry[key] for key in ("bytes", "sha256")})
            identities[entry["role"]] = dict(identity, path=str(path))
            raw_inputs[entry["role"]] = data
        check("executed_driver_identity", digest(Path(__file__).read_bytes()) ==
              identities["driver"]["sha256"])
        protocol = json.loads(raw_inputs["protocol"])
        reference_protocol = json.loads(raw_inputs["reference_protocol"])
        check("protocol_frozen", protocol["status"] == "frozen_before_first_numerical_execution")
        check("protocol_parameters", protocol["case_count"] == 25 and
              protocol["reference_orders"] == [48, 96] and
              protocol["scaled_absolute_tolerance"] == 2e-8 and
              protocol["candidate_max_events"] == 8 and
              protocol["candidate_max_evaluations_per_window"] == 2000000)
        for role in ("core", "candidate", "reference", "cases", "reference_protocol"):
            check("protocol_binding:" + role, protocol["source_hashes"][role] == identities[role]["sha256"])
        check("independent_protocol_binding", reference_protocol["cases_sha256"] ==
              identities["cases"]["sha256"] and reference_protocol["constant_reference"]["sha256"] ==
              identities["core"]["sha256"] and reference_protocol["gates"]["scaled_absolute_tolerance"] == 2e-8)
        cases = json.loads(raw_inputs["cases"])
        if isinstance(cases, dict):
            cases = cases["cases"]
        check("complete_25_case_panel", len(cases) == 25 and
              len({case["id"] for case in cases}) == 25)
        save("INPUT_IDENTITIES.json", {role: {key: value[key] for key in
            ("bytes", "sha256")} for role, value in identities.items()})
        save("MANIFEST_IDENTITY.json", dict(bytes=len(manifest_bytes),
                                           sha256=digest(manifest_bytes)))

        def load(name, role):
            module = types.ModuleType(name)
            module.__file__ = identities[role]["path"]
            sys.modules[name] = module
            exec(compile(raw_inputs[role], module.__file__, "exec"), module.__dict__)
            return module

        core = load("transient_reference", "core")
        load("r19_transient_reference", "core")
        candidate = load("scheduled_clock", "candidate")
        reference = load("scheduled_clock_independent_reference", "reference")
        import numpy
        import scipy
        save("ENVIRONMENT.json", dict(python=sys.version, platform=platform.platform(),
            numpy=numpy.__version__, scipy=scipy.__version__, pid=os.getpid(),
            candidate_max_events=8, candidate_max_evaluations_per_window=2000000))

        def candidate_case(case):
            model = core.ConstantClockModel(case["beta"], case["diffusion"], 1.0,
                                             case["reset"], case["refractory"])
            schedule = candidate.Schedule(case["starts"], case["rates"])
            windows = {}

            def law(duration):
                if duration not in windows:
                    windows[duration] = candidate.ScheduledLaw(model, schedule,
                        case["kind"], case["coordinate"], duration,
                        start=case["start"], max_events=8, max_evaluations=2000000)
                return windows[duration]

            current = law(case["time"])
            targets = case["targets"]
            try:
                value = dict(id=case["id"], atoms=current.atoms, active_mass=current.active_mass(),
                    age_mass=current.age_mass(), moments=current.count_moments(),
                    tails=[dict(number=n, value=current.count_tail(n)) for n in targets["tail_numbers"]],
                    active_density=[dict(y=y, value=current.active_density(y)) for y in targets["active"]],
                    age_density=[dict(z=z, value=current.age_density(z)) for z in targets["age"]],
                    event_density=[dict(number=n, time=t, value=law(t).event_density(n))
                        for n in targets["tail_numbers"] for t in targets["event_times"]],
                    complete_event_bound=current.terms)
            finally:
                save(case["id"] + ".candidate_windows.json", [dict(duration=t,
                    **obj.stats) for t, obj in windows.items()])
            value["counters"] = [dict(duration=t, **obj.stats) for t, obj in windows.items()]
            return value

        for case in cases:
            name = case["id"]
            save(name + ".case.json", case)
            if case["reference"] == "legendre":
                low = call(name + ":reference48", lambda: reference.run_reference(case, 48))
                save(name + ".reference48.json", low)
                high = call(name + ":reference96", lambda: reference.run_reference(case, 96))
                save(name + ".reference96.json", high)
                compare_laws(name + ":reference_convergence", low, high, "reference_convergence")
                positive = name in reference_protocol["positive_length_integral_cases"]
                for order, value in ((48, low), (96, high)):
                    nodes = value["counters"]["quadrature_nodes"]
                    check(name + f":node_scope:{order}", 0 <= nodes <= 1000000 and
                          (nodes > 0) == positive, dict(nodes=nodes, positive_integrals=positive))
            else:
                high = call(name + ":closed_reference", lambda: reference.run_reference(case, 96))
                save(name + ".closed_reference.json", high)
            actual = call(name + ":candidate", lambda: candidate_case(case))
            save(name + ".candidate.json", actual)
            check(name + ":case_identity", high["id"] == name)
            compare_laws(name + ":qualification", actual, high, "candidate_vs_reference")
            for label, value in (("candidate", actual), ("reference", high)):
                compare(name + ":mass:" + label, value["active_mass"] +
                        value["age_mass"], 1.0, "mass_conservation")
                numbers = [value["active_mass"], value["age_mass"], *value["moments"].values()]
                numbers += [row["value"] for section in
                    ("tails", "active_density", "age_density", "event_density") for row in value[section]]
                check(name + ":nonnegative:" + label, all(v >= 0 for v in numbers))
            result_objects[name] = actual
            completed.append(name)
            save("COMPLETED_CASES.json", completed)

        flat = result_objects["equal_total_clock_existing_age_flat"]["tails"][0]["value"]
        shaped = result_objects["equal_total_clock_existing_age_shaped"]["tails"][0]["value"]
        check("equal_total_clock_does_not_preserve_physical_age", shaped-flat > 1e-3,
              dict(flat_first_event=flat, shaped_first_event=shaped, difference=shaped-flat,
                   total_operational_time_each=.75, active_operational_times=[.25, .5]))
        for name, operational_time in (("large_start_active_constant", 3.0),
                                       ("large_start_active_internal_break", 4.0)):
            expected = math.erfc(1/(2*math.sqrt(operational_time)))
            compare(name + ":direct_erfc_anchor", result_objects[name]["tails"][0]["value"],
                    expected, "direct_clock_anchors")
        check("large_start_original_duration_preserved", abs(
            result_objects["large_start_active_constant"]["tails"][0]["value"]-
            math.erfc(.25)) > .01)

        model = core.ConstantClockModel(0.5, 0.32, 1.0, 0.8, 1.0)
        schedule = candidate.Schedule((0.0,), (1.0,))

        def rejected(name, function, expected):
            try:
                call("guard:" + name, function)
            except expected as exc:
                check("guard:" + name, True, dict(type=type(exc).__name__, message=str(exc)))
            else:
                check("guard:" + name, False)

        guards = [
            ("boolean_start", lambda: candidate.Schedule((False,), (1.0,)), ValueError),
            ("nonzero_origin", lambda: candidate.Schedule((1.0,), (1.0,)), ValueError),
            ("duplicate_start", lambda: candidate.Schedule((0.0, 0.0), (1.0, 2.0)), ValueError),
            ("nonpositive_rate", lambda: candidate.Schedule((0.0,), (0.0,)), ValueError),
            ("infinite_rate", lambda: candidate.Schedule((0.0,), (math.inf,)), ValueError),
            ("too_many_segments", lambda: candidate.Schedule(tuple(range(9)), (1.0,)*9), ValueError),
            ("nonunit_model_scale", lambda: candidate.ScheduledLaw(
                core.ConstantClockModel(.5, .32, 2.0, .8, 1.0), schedule, "active", .4, .5), ValueError),
            ("subnormal_scheduled_diffusion", lambda: candidate.ScheduledLaw(model,
                candidate.Schedule((0.0,), (1e-308,)), "active", .4, .5), ArithmeticError),
            ("zero_active_position", lambda: candidate.ScheduledLaw(model, schedule, "active", 0, .5), ValueError),
            ("age_at_exit", lambda: candidate.ScheduledLaw(model, schedule, "refractory", 1, .5), ValueError),
            ("negative_duration", lambda: candidate.ScheduledLaw(model, schedule, "active", .4, -.5), ValueError),
            ("nonrepresentable_break_shift", lambda: candidate.ScheduledLaw(model,
                candidate.Schedule((0.0, 1.0), (1.0, 2.0)), "active", .4, 1.0, start=.1), ArithmeticError),
            ("complete_event_limit", lambda: candidate.ScheduledLaw(model, schedule, "active", .4, 8.0), ValueError),
            ("boolean_event_limit", lambda: candidate.ScheduledLaw(model, schedule,
                "active", .4, .5, max_events=True), ValueError),
            ("boolean_evaluation_limit", lambda: candidate.ScheduledLaw(model, schedule,
                "active", .4, .5, max_evaluations=True), ValueError),
            ("spent_evaluation_limit", lambda: candidate.ScheduledLaw(model, schedule,
                "active", .4, 1.5, max_evaluations=1).active_mass(), ValueError),
            ("age_rounds_to_h_before_exit", lambda: candidate.ScheduledLaw(model, schedule,
                "refractory", math.nextafter(1.0, 0.0), .75*(1-math.nextafter(1.0, 0.0))), ArithmeticError),
            ("negative_density_target", lambda: candidate.ScheduledLaw(model, schedule,
                "active", .4, .5).active_density(-1), ValueError),
            ("density_age_at_h", lambda: candidate.ScheduledLaw(model, schedule,
                "active", .4, .5).age_density(1), ValueError),
            ("zero_event_number", lambda: candidate.ScheduledLaw(model, schedule,
                "active", .4, .5).event_density(0), ValueError),
            ("boolean_tail_number", lambda: candidate.ScheduledLaw(model, schedule,
                "active", .4, .5).count_tail(True), ValueError),
        ]
        for name, function, expected in guards:
            rejected(name, function, expected)
        check("all_25_cases_completed", len(completed) == 25)
        check("all_frozen_inputs_unchanged", all(digest(Path(value["path"]).read_bytes()) ==
              value["sha256"] for value in identities.values()) and manifest_path.read_bytes() == manifest_bytes)
    except Exception as exc:
        error = dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc())
    finally:
        call_log.close()
        check_log.close()
        result = dict(schema="hepta.scheduled-clock-qualification-result.v1",
            status="passed" if error is None else "failed", error=error,
            automatic_retry=False, qualification_entry_attempts=1,
            model_phase_entered=model_phase_entered,
            scientific_invocations=int(model_phase_entered), completed_cases=completed,
            check_count=len(checks), passed=sum(row["passed"] for row in checks),
            entered_calls=len(calls), maxima=maxima, checks=checks,
            input_identities={role: {key: value[key] for key in ("bytes", "sha256")}
                for role, value in identities.items()},
            wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu,
            timing_scope="validation, imports, reference/candidate calls, guards and evidence writes; excludes provisioning")
        save("RESULT.json", result)
        print(json.dumps({key: result[key] for key in
            ("status", "check_count", "passed", "completed_cases", "wall_seconds", "error")}, sort_keys=True))
    return 0 if error is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
