"""One source-frozen qualification; every negative proposal remains in the output."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback


def bootstrap(args):
    here = Path(__file__).resolve().parent
    data = (here / "SOURCE_FREEZE.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != args.freeze_sha256:
        raise ValueError("bootstrap_freeze_identity")
    frozen = json.loads(data)
    if {p.name for p in here.iterdir()} != set(frozen["sources"]) | {"SOURCE_FREEZE.json", "references"}:
        raise ValueError("bootstrap_closed_source_directory")
    for name, row in frozen["sources"].items():
        path = here / name
        if Path(name).name != name or not path.is_file() or path.is_symlink():
            raise ValueError("bootstrap_regular_source_member")
        raw = path.read_bytes()
        if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("bootstrap_source_identity:" + name)
    if "gate" in sys.modules:
        raise ValueError("bootstrap_gate_already_loaded")
    sys.path.insert(0, str(here))
    import gate
    return gate


class Ledger:
    def __init__(self, output, gate, math_module, io_errors):
        self.output, self.gate, self.math, self.io_errors = output, gate, math_module, io_errors
        self.stream = (output / "records.jsonl").open("x", encoding="utf-8")
        self.records, self.checks, self.cases, self.failed, self.names = 0, 0, [], [], set()

    def write(self, value):
        try:
            self.stream.write(json.dumps(self.math.json_ready(value), allow_nan=False,
                                         sort_keys=True, separators=(",", ":")) + "\n")
            self.stream.flush()
            os.fsync(self.stream.fileno())
            self.records += 1
        except BaseException:
            self.io_errors.append(traceback.format_exc())
            raise

    def check(self, case, name, ok, evidence=None):
        identifier = case + "/" + name
        self.math.require(identifier not in self.names, "unique_named_check")
        self.names.add(identifier)
        row = dict(kind="check", case=case, name=name, passed=bool(ok), evidence=evidence)
        self.checks += 1
        if not ok:
            self.failed.append(identifier)
        self.write(row)
        self.math.require(bool(ok), "failed_check:" + identifier)

    def case(self, value):
        self.math.require(value["case"] not in self.cases, "unique_case")
        self.cases.append(value["case"])
        self.write(dict(kind="case", **value))

    def artifact(self, name, value):
        try:
            self.math.require(Path(name).name == name, "phase_artifact_name")
            self.gate.save(self.output / "phases" / name, self.math.json_ready(value))
        except BaseException:
            self.io_errors.append(traceback.format_exc())
            raise


def main():
    started, cpu_started = time.monotonic(), time.process_time()
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    for name in ("freeze-sha256", "publication", "publication-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    def timeout(signum, frame):
        raise TimeoutError("joint_science_115s_work_reserve")
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, started + 115 - time.monotonic()))
    gate = bootstrap(args)
    before, frozen = gate.snapshot(args)
    output = args.output
    roots = (Path(__file__).resolve().parent, Path(frozen["reference_root"]))
    gate.need(output.is_absolute() and all(not output.is_relative_to(p) and not p.is_relative_to(output)
                                          for p in roots), "separate_fresh_output")
    output.mkdir(exist_ok=False)
    (output / "phases").mkdir()
    gate.save(output / "IDENTITIES_BEFORE.json", before)
    ledger, after, error, loaded = None, None, None, False
    io_errors, outcomes = [], []
    result = dict(schema="hepta.joint-step.science-result.v1", passed=False, cases=0, checks=0,
                  record_count=0, main_case_count=0, primitive_case_count=0, envelope_case_count=0,
                  source_freeze_sha256=args.freeze_sha256, publication_sha256=args.publication_sha256,
                  primary_acceptance="actual_coordinates_changed and LB - delta0 - delta1 > 0",
                  science_absolute_seconds=120, work_reserve_deadline_seconds=115,
                  model_calls=0, RNG_calls=0, FD_calls=0, retries=0, backtracking_attempts=0)
    try:
        sys.path.insert(1, frozen["reference_root"])
        sys.path.append(frozen["numpy_site"])
        loaded = True
        import step_math as sm
        import primitive_checks
        import envelope_checks
        import step_case
        gate.need(step_case.original.np.__version__ == "2.3.5", "actual_numpy_version")
        gate.snapshot(args, loaded=True)
        plan = json.loads((roots[0] / "WORK_PLAN.json").read_text())
        gate.need([[v.hex() for v in theta] for _, theta in step_case.CASES] == plan["main_cases_hex"]
                  and list(sm.MASK) == plan["step_mask"], "fixed_case_and_mask_plan")
        ledger = Ledger(output, gate, sm, io_errors)
        step_case.jp.COUNTS.clear(); step_case.im.COUNTS.clear()
        pre_wall, pre_cpu = time.monotonic(), time.process_time()
        try:
            result["primitive_case_count"] = len(primitive_checks.run(ledger))
            result["envelope_case_count"] = len(envelope_checks.run(ledger))
        finally:
            result["precheck_work"] = dict(primitive=dict(step_case.jp.COUNTS), interval=dict(step_case.im.COUNTS))
            result["precheck_cost"] = dict(wall_seconds=time.monotonic() - pre_wall,
                                            cpu_seconds=time.process_time() - pre_cpu)
        for name, theta in step_case.CASES:
            row = step_case.run_case(name, theta, ledger)
            ledger.case(row)
            outcomes.append(row)
            result["main_case_count"] += 1
        gate.need((len(ledger.cases), ledger.checks, ledger.records) ==
                  (plan["main_cases"] + plan["primitive_cases"] + plan["envelope_cases"],
                   plan["named_checks"], plan["records"]), "exact_declared_case_check_record_counts")
        gate.need(all(row["declared_calls"] == dict(original_float_solves=2, original_reverse=1,
                  point_graphs=2, domain_graphs=1, point_fixed_folds=3, point_optimal_folds=2,
                  domain_folds=1) for row in outcomes), "fixed_work_calls")
        result["outcomes"] = [{"case": row["case"], "proposal": row["proposal"],
                              "transfer": row["transfer"], "phase_costs": row["phase_costs"],
                              "primitive_work": row["primitive_work"], "interval_work": row["interval_work"],
                              "actual_history_work": row["actual_history_work"]} for row in outcomes]
        result["work"] = {key: sum(row["declared_calls"][key] for row in outcomes)
                          for key in plan["fixed_main_calls"]}
        gate.need(result["work"] == plan["fixed_main_calls"], "complete_fixed_main_work")
    except BaseException:
        error = traceback.format_exc()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if ledger is not None:
            for action in (ledger.stream.flush, lambda: os.fsync(ledger.stream.fileno()), ledger.stream.close):
                try:
                    action()
                except BaseException:
                    io_errors.append(traceback.format_exc())
            result.update(cases=len(ledger.cases), checks=ledger.checks, record_count=ledger.records,
                          failed_checks=ledger.failed, completed_cases=ledger.cases)
        try:
            after, _ = gate.snapshot(args, loaded=loaded)
            gate.need(before == after, "source_input_runtime_changed")
            gate.save(output / "IDENTITIES_AFTER.json", after)
        except BaseException:
            io_errors.append(traceback.format_exc())
        result.update(error=error, io_errors=io_errors, source_input_runtime_before_after_equal=before == after,
                      wall_before_result_seconds=time.monotonic() - started,
                      cpu_before_result_seconds=time.process_time() - cpu_started)
        result["passed"] = error is None and not io_errors and before == after and time.monotonic() < started + 120
        gate.save(output / "RESULT.json", result)
        gate.save(output / "MANIFEST.json", dict(files=gate.inventory(output)))
    gate.need(time.monotonic() < started + 120, "science_deadline_before_stdout")
    print(json.dumps({key: result[key] for key in
                     ("passed", "cases", "checks", "record_count", "main_case_count")}), flush=True)
    gate.need(time.monotonic() < started + 120, "science_deadline_after_stdout")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

