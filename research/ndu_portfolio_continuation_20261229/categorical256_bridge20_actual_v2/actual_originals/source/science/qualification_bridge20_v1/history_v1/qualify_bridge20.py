"""One finite qualification: 20 candidate calls, then eight independent exact diagnostics."""
import time
START_NS = time.monotonic_ns()
DEADLINE_NS = START_NS + 15_000_000_000
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
import traceback

FILE_CAP = 512 * 1024
TOTAL_CAP = 4 * 1024 * 1024
FILES_CAP = 64
SAVED = []
CALLS = 0
FIRST_ERROR = None


class RunDeadline(TimeoutError):
    pass


class InjectedCheckpointStop(TimeoutError):
    pass


def check():
    if time.monotonic_ns() >= DEADLINE_NS:
        raise RunDeadline("fixed 15-second qualification deadline")


def error_record(exc):
    return dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc())


def save(out, name, value, *, deadline=True):
    if deadline:
        check()
    data = (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       allow_nan=False, separators=(",", ":")) + "\n").encode()
    if len(data) > FILE_CAP or len(SAVED) >= FILES_CAP or sum(x["bytes"] for x in SAVED) + len(data) > TOTAL_CAP:
        raise RuntimeError("fixed artifact capacity exceeded")
    with (out / name).open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    pin = dict(path=name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    SAVED.append(pin)
    if deadline:
        check()
    return pin


def refusal_checks(record):
    case = record["input"]
    expected = case["expected_error"]
    checks = [dict(name="exact_error_type",
        passed=record["error"] is not None and record["error"]["type"] == expected),
        dict(name="no_returned_result", passed=record["result"] is None)]
    if case["case_id"] == "R09_nonempty_work":
        checks.append(dict(name="existing_work_unchanged", passed=record["work"] == {"preexisting": 1}))
    if case["case_id"] == "R10_first_checkpoint":
        checks.append(dict(name="no_word_before_first_checkpoint",
            passed=record["callback_entries"] == 1 and record["work"]["words_validated"] == 0))
    if case["case_id"] == "R11_final_checkpoint":
        work = record["work"]
        checks.append(dict(name="complete_arithmetic_but_no_handoff",
            passed=record["callback_entries"] == 289 and work["checkpoint_entries"] == 289
            and work["arithmetic_complete"] is True and work["words_validated"] == 256
            and work["exact_divisions"] == 256 and work["sort_assignments"] == 2048))
    return checks


def main():
    global CALLS, FIRST_ERROR
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=False, exist_ok=False)
    try:
        check()
        root = Path(__file__).resolve().parents[1]
        sys.path.insert(0, str(root / "science_repo"))
        from bridge20_fixtures import cases, input_record
        if "bridge20_reference" in sys.modules:
            raise RuntimeError("reference loaded before candidate originals")
        bridge = importlib.import_module("categorical256_probability_bridge_v1")
        fixed = cases()
        save(out, "FIXED_INPUTS.json", [input_record(case) for case in fixed])
        originals = []
        failures = []
        for case in fixed:
            check()
            work = dict(case["initial_work"])
            entries = [0]
            def checkpoint():
                entries[0] += 1
                check()
                if entries[0] == case["checkpoint_stop"]:
                    raise InjectedCheckpointStop("fixed callback entry " + str(entries[0]))
            record = dict(case_id=case["case_id"], input=input_record(case),
                          result=None, error=None)
            CALLS += 1
            try:
                record["result"] = bridge.quantize_words(case["words"], work=work,
                    checkpoint=checkpoint if case["callback_callable"] else None)
            except BaseException as exc:
                record["error"] = error_record(exc)
            record.update(work=dict(work), callback_entries=entries[0])
            wanted = case["expected_error"]
            got = None if record["error"] is None else record["error"]["type"]
            if got != wanted:
                failure = dict(case_id=case["case_id"], expected=wanted, observed=got,
                               original_error=record["error"])
                failures.append(failure)
                if FIRST_ERROR is None:
                    FIRST_ERROR = failure
            pin = save(out, case["case_id"] + ".json", record)
            originals.append(pin)
        if CALLS != 20:
            raise AssertionError("fixed candidate call count")
        seal = save(out, "CANDIDATE_ORIGINALS_SEAL.json", dict(candidate_calls=CALLS,
            originals=originals, reference_loaded=False, p256_or_inverse_calls=0,
            neural_fit_calls=0, neural_probability_calls=0))
        # No candidate call is permitted beyond this point.
        reference = importlib.import_module("bridge20_reference")
        diagnostics = []
        for case, pin in zip(fixed, originals):
            check()
            raw = (out / pin["path"]).read_bytes()
            if len(raw) != pin["bytes"] or hashlib.sha256(raw).hexdigest() != pin["sha256"]:
                raise AssertionError("candidate original changed after seal")
            record = json.loads(raw)
            result = dict(case_id=case["case_id"], error=None)
            try:
                if case["expected_error"] is None:
                    result.update(reference.verify_success(record, check))
                else:
                    result["checks"] = refusal_checks(record)
                result["passed"] = all(x["passed"] for x in result["checks"])
            except BaseException as exc:
                result.update(passed=False, error=error_record(exc))
            if not result["passed"]:
                failure = dict(case_id=case["case_id"], stage="independent_diagnostic",
                    original_error=result["error"])
                failures.append(failure)
                if FIRST_ERROR is None:
                    FIRST_ERROR = failure
            diagnostics.append(save(out, "CHECK_" + case["case_id"] + ".json", result))
        summary = dict(schema="categorical256-bridge20-qualification.v1",
            finite_checks_passed=not failures, candidate_calls=CALLS,
            independent_exact_rows=8, positive_cases=8, expected_refusals=12,
            p256_or_inverse_calls=0, neural_fit_calls=0, neural_probability_calls=0,
            natural_samples=0, calibration_error_bound=None, execution_permission="DENY_ALL",
            failures=failures, first_error=FIRST_ERROR, original_seal=seal,
            diagnostics=diagnostics, elapsed_ns=time.monotonic_ns() - START_NS,
            deadline_ns=DEADLINE_NS, hard_deadline_requires_outer_supervisor=True,
            artifact_capacity=dict(file_bytes=FILE_CAP,total_bytes=TOTAL_CAP,files=FILES_CAP))
        save(out, "SUMMARY.json", summary)
        check()
        print(json.dumps(dict(finite_checks_passed=not failures, candidate_calls=CALLS,
                              output_path=str(out)), sort_keys=True), flush=True)
        check()
        save(out, "TERMINAL.json", dict(phase_complete=True, finite_checks_passed=not failures,
            exit_code=0 if not failures else 1, elapsed_ns=time.monotonic_ns()-START_NS,
            original_files=list(SAVED)))
        check()
        return 0 if not failures else 1
    except BaseException as exc:
        primary = error_record(exc)
        original_first = FIRST_ERROR if FIRST_ERROR is not None else primary
        try:
            save(out, "FAILED.json", dict(phase_complete=False, candidate_calls=CALLS,
                first_error=original_first, terminal_error=primary, saved=list(SAVED)), deadline=False)
        except BaseException as secondary:
            print(json.dumps(dict(primary=original_first, terminal=primary,
                evidence_write_error=dict(type=type(secondary).__name__, message=str(secondary)))),
                file=sys.stderr, flush=True)
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
