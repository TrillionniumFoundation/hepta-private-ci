"""Single authorized run of saved-interval integer admission, with durable failures."""
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
sys.dont_write_bytecode = True


class Budget:
    CAPS = dict(graph_nodes=103, graph_actions=195, graph_atoms=199, trace_nodes=103,
                gate_attempts=195, control_gate_attempts=9, control_interval_attempts=2)

    def __init__(self):
        self.started, self.cpu = time.monotonic_ns(), time.process_time_ns()
        self.counts = {name: 0 for name in self.CAPS}
        self.input_bytes = self.output_bytes = 0

    def check(self):
        if time.monotonic_ns() - self.started > 45 * 10**9:
            raise ValueError("PROGRAM_WALL_LIMIT")

    def tick(self, name):
        self.check()
        self.counts[name] += 1
        if self.counts[name] > self.CAPS[name]:
            raise ValueError("DECLARED_INTEGER_WORK_CAP:" + name)

    def snapshot(self):
        return dict(counts=self.counts.copy(), wall_ns=time.monotonic_ns()-self.started,
            cpu_ns=time.process_time_ns()-self.cpu, input_bytes=self.input_bytes,
            output_bytes=self.output_bytes, rss_peak_process_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            exp_calls=0, log_calls=0, Bellman_backups=0, model_calls=0, native_calls=0)


def require(condition, code):
    if not condition:
        raise ValueError(code)


def reject_constant(value):
    raise ValueError("NONFINITE_JSON:" + value)


def unique_object(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "DUPLICATE_JSON_KEY")
        out[key] = value
    return out


def parse(data):
    return json.loads(data, parse_constant=reject_constant, object_pairs_hook=unique_object)


def controls(tick):
    from admission import certify_selected
    from saved_values import interval
    out = []
    tables = [
        ("equal_point", {"a": (1, 1), "b": (1, 1)}, [(True, False), (True, False)]),
        ("ordinary_overlap", {"a": (0, 1), "b": (0, 1)}, [(False, False), (False, False)]),
        ("boundary_contact", {"a": (1, 2), "b": (0, 1)}, [(True, False), (False, False)]),
        ("singleton", {"a": (-1, 1)}, [(True, True)]),
    ]
    for name, table, expected in tables:
        for selected, answer in zip(table, expected):
            tick("control_gate_attempts")
            result = certify_selected(table, list(table), selected)
            passed = (result["certified_optimal"], result["unique_optimality_certified"]) == answer
            out.append(dict(name=name + ":" + selected, expected=list(answer), result=result, passed=passed))
    bad_gates = [
        ("missing_legal_action", {"a": (0, 0)}, ["a", "b"], "COMPLETE_MENU_REQUIRED"),
        ("float_endpoint", {"a": (0.0, 0)}, ["a"], "COMMON_DYADIC_INTEGER_INTERVAL_REQUIRED"),
    ]
    for name, table, menu, expected in bad_gates:
        tick("control_gate_attempts")
        caught, result = None, None
        try:
            result = certify_selected(table, menu, "a")
        except ValueError as error:
            caught = dict(type=type(error).__name__, message=str(error))
        out.append(dict(name=name, expected_error=expected, error=caught, result=result,
                        passed=caught is not None and caught["message"] == expected))
    for name, record, expected in [
        ("negative_zero_text", dict(lo="-0", hi="0", denominator_power=160), "CANONICAL_INTEGER"),
        ("wrong_denominator", dict(lo="0", hi="0", denominator_power=161), "DYADIC_RECORD"),
    ]:
        tick("control_interval_attempts")
        caught, result = None, None
        try:
            result = interval(record)
        except ValueError as error:
            caught = dict(type=type(error).__name__, message=str(error))
        out.append(dict(name=name, expected_error=expected, error=caught, result=result,
                        passed=caught is not None and caught["message"] == expected))
    return out


def main():
    base, budget = Path(__file__).resolve().parent.parent, Budget()
    readback, written = [], []
    def read(path, pin=None):
        budget.check()
        with path.open("rb") as handle:
            data = handle.read(131073)
        require(len(data) <= 131072, "SINGLE_FILE_CAP")
        budget.input_bytes += len(data)
        require(budget.input_bytes <= 2097152, "TOTAL_INPUT_CAP")
        identity = dict(path=str(path), bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        if pin is not None:
            require(identity["bytes"] == pin["bytes"] and identity["sha256"] == pin["sha256"],
                    "PINNED_BYTES_CHANGED")
        readback.append(identity)
        return data
    authorization = parse(read(base / "RUN_AUTHORIZATION.json"))
    manifest_data = read(base / "SOURCE_MANIFEST.json")
    source_sha = hashlib.sha256(manifest_data).hexdigest()
    require(authorization["schema"] == "hepta.nonstrict.saved-values.run-authorization.v1"
            and authorization["parent_authorized"] is True and authorization["published_source_commits"]
            and authorization["source_manifest_sha256"] == source_sha, "PUBLISHED_ROOT_AUTHORIZATION")
    run = base / "run_v1"
    run.mkdir(exist_ok=False)
    def write(name, value):
        data = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        require(len(data) <= 1048576 and budget.output_bytes + len(data) <= 4194304, "OUTPUT_BYTE_CAP")
        with (run / name).open("xb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        budget.output_bytes += len(data)
        written.append(dict(path=name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest()))
    records, control_results, failure = [], [], None
    completed = False
    try:
        manifest = parse(manifest_data)
        for pin in manifest["files"]:
            read(base / pin["path"], pin)
        pins, plan = parse(read(base / "INPUT_PINS.json")), parse(read(base / "PLAN.json"))
        require(len(pins["cases"]) == len(plan["cases"]) == 6 and len(pins["artifacts"]) == 12, "FIXED_SIX_CASE_INPUTS")
        write("ADMISSION.json", dict(source_manifest_sha256=source_sha, authorization=authorization,
                                    plan=plan, inputs=pins, numerical_algorithm="integer comparisons only"))
        producer = Path(pins["producer_dir"])
        require(hashlib.sha256(read(producer / "SOURCE_MANIFEST.json")).hexdigest()
                == pins["producer_source_sha256"], "PRODUCER_SOURCE_IDENTITY")
        root = parse(read(producer / "run_v1/RESULT.json",
                         dict(bytes=pins["producer_result_bytes"], sha256=pins["producer_result_sha256"])))
        require(root["failure"] is None and root["completed_predeclared_schedule"] is True
                and root["all_predeclared_checks_satisfied"] is True
                and root["source_manifest_sha256"] == pins["producer_source_sha256"], "PRODUCER_STATUS")
        registry = {item["path"]: item for item in root["artifacts"]}
        require(len(registry) == len(root["artifacts"]), "DUPLICATE_PRODUCER_ARTIFACT")
        inputs = {}
        for pin in pins["artifacts"]:
            require(registry[pin["path"]] == pin, "ARTIFACT_REGISTRY")
            inputs[pin["path"]] = parse(read(producer / "run_v1" / pin["path"], pin))
        from saved_values import analyze_saved_case
        for case, expected in zip(pins["cases"], plan["cases"]):
            require(case == expected["case"], "FIXED_CASE_ORDER")
            before = budget.snapshot()
            report = analyze_saved_case(case, inputs[case + "/INPUT.json"], inputs[case + "/RESULT.json"], budget.tick)
            report["predeclared_checks"] = {name: report[name] == expected[name] for name in expected if name != "case"}
            report["predeclared_checks_all_true"] = all(report["predeclared_checks"].values())
            report["usage_before"], report["usage_after"] = before, budget.snapshot()
            write(case + ".json", report)
            records.append(dict(case=case, status="checked",
                                predeclared_checks_all_true=report["predeclared_checks_all_true"]))
        control_results = controls(budget.tick)
        write("CONTROL_CHECKS.json", control_results)
        require(len(records) == 6 and len(control_results) == 11, "FULL_SCHEDULE_REQUIRED")
        completed = True
    except Exception as error:
        failure = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
    report = dict(schema="hepta.nonstrict.saved-values.run-result.v1",
        source_manifest_sha256=source_sha, completed_predeclared_schedule=completed, failure=failure,
        cases=records, remaining_cases_status="none" if completed else "not_run_after_failure",
        controls=control_results, input_readback=readback, artifacts=written.copy(), usage_before_final_write=budget.snapshot(),
        all_predeclared_checks_satisfied=completed and all(r["predeclared_checks_all_true"] for r in records)
            and all(r["passed"] for r in control_results),
        original_v1_modified=False, interval_soundness_recomputed=False,
        native_backend_closed=False, native_selector_closed=False, general_recursive_NDU_closed=False)
    write("RESULT.json", report)
    print(json.dumps(dict(path=str(run / "RESULT.json"), artifact=written[-1],
                          completed=completed, failure=failure is not None,
                          checks=report["all_predeclared_checks_satisfied"]), sort_keys=True))
    return 0 if report["all_predeclared_checks_satisfied"] else 1


if __name__ == "__main__":
    sys.exit(main())
