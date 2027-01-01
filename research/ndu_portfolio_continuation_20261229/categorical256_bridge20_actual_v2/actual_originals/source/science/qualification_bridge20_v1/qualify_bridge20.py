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
PENDING_ORIGINAL = None
WRITE_ATTEMPTS = []
RESERVED_BYTES = 0
SECONDARY_ERRORS = []
SECONDARY_UNRECORDED = 0


class RunDeadline(TimeoutError):
    pass


class InjectedCheckpointStop(TimeoutError):
    pass


def check():
    if time.monotonic_ns() >= DEADLINE_NS:
        raise RunDeadline("fixed 15-second qualification deadline")


def error_record(exc):
    return dict(type=type(exc).__name__, message=str(exc),
                traceback="".join(traceback.format_exception(exc)))


def note_secondary(stage, exc):
    global SECONDARY_UNRECORDED
    if len(SECONDARY_ERRORS) < 16:
        SECONDARY_ERRORS.append(dict(stage=stage, error=error_record(exc)))
    else:
        SECONDARY_UNRECORDED += 1


def save(out, name, value, *, deadline=True):
    global RESERVED_BYTES
    if deadline:
        check()
    data = (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       allow_nan=False, separators=(",", ":")) + "\n").encode()
    emergency = name == "FAILED.json"
    byte_limit = TOTAL_CAP if emergency else TOTAL_CAP - FILE_CAP
    file_limit = FILES_CAP if emergency else FILES_CAP - 1
    if (len(data) > FILE_CAP or len(WRITE_ATTEMPTS) >= file_limit
            or RESERVED_BYTES + len(data) > byte_limit):
        raise RuntimeError("fixed artifact capacity including failure reserve exceeded")
    pin = dict(path=name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    attempt = dict(intended=pin, phase="RESERVED", complete=False,
                   closed=False, observed_prefix_bytes=None,
                   observed_prefix_is_final=False)
    WRITE_ATTEMPTS.append(attempt)
    RESERVED_BYTES += len(data)
    handle, primary = None, None
    try:
        handle = (out / name).open("xb")
        attempt["phase"] = "OPENED"
        if handle.write(data) != len(data):
            raise OSError("short artifact write")
        attempt["phase"] = "WRITTEN"
        handle.flush()
        attempt["phase"] = "FLUSHED"
        os.fsync(handle.fileno())
        attempt["phase"] = "SYNCED"
    except BaseException as exc:
        primary = (exc, exc.__traceback__)
    finally:
        if handle is not None:
            try:
                handle.close()
                attempt["closed"] = True
            except BaseException as exc:
                if primary is None:
                    primary = (exc, exc.__traceback__)
                else:
                    note_secondary("close:" + name, exc)
    if primary is not None:
        attempt["error"] = error_record(primary[0])
        try:
            attempt["observed_prefix_bytes"] = (out / name).stat().st_size
        except BaseException as exc:
            note_secondary("partial_stat:" + name, exc)
        raise primary[0].with_traceback(primary[1])
    attempt.update(phase="CLOSED_COMPLETE", complete=True,
                   observed_prefix_bytes=len(data))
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
    global CALLS, FIRST_ERROR, PENDING_ORIGINAL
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
            PENDING_ORIGINAL = dict(kind="candidate", path=case["case_id"] + ".json",
                record=record, mutable_work=work, callback_entries_live=entries)
            candidate_error = None
            CALLS += 1
            try:
                record["result"] = bridge.quantize_words(case["words"], work=work,
                    checkpoint=checkpoint if case["callback_callable"] else None)
            except BaseException as exc:
                candidate_error = (exc, exc.__traceback__)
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
            if candidate_error is not None and isinstance(candidate_error[0], RunDeadline):
                raise candidate_error[0].with_traceback(candidate_error[1])
            pin = save(out, case["case_id"] + ".json", record)
            originals.append(pin)
            PENDING_ORIGINAL = None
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
            PENDING_ORIGINAL = dict(kind="independent_diagnostic",
                path="CHECK_" + case["case_id"] + ".json", record=result)
            diagnostic_error = None
            try:
                if case["expected_error"] is None:
                    result.update(reference.verify_success(record, check))
                else:
                    result["checks"] = refusal_checks(record)
                result["passed"] = all(x["passed"] for x in result["checks"])
            except BaseException as exc:
                diagnostic_error = (exc, exc.__traceback__)
                result.update(passed=False, error=error_record(exc))
            if not result["passed"]:
                failure = dict(case_id=case["case_id"], stage="independent_diagnostic",
                    original_error=result["error"])
                failures.append(failure)
                if FIRST_ERROR is None:
                    FIRST_ERROR = failure
            if diagnostic_error is not None and isinstance(diagnostic_error[0], RunDeadline):
                raise diagnostic_error[0].with_traceback(diagnostic_error[1])
            diagnostics.append(save(out, "CHECK_" + case["case_id"] + ".json", result))
            PENDING_ORIGINAL = None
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
        pending_pin = None
        if (PENDING_ORIGINAL is not None and not any(
                row["intended"]["path"] == PENDING_ORIGINAL["path"]
                for row in WRITE_ATTEMPTS)):
            # No science resumes here. This bounded write uses the same outer
            # finalization window and keeps FAILED.json's reserved capacity.
            try:
                pending_pin = save(out, PENDING_ORIGINAL["path"],
                                   PENDING_ORIGINAL["record"], deadline=False)
            except BaseException as secondary:
                note_secondary("pending_original_retention", secondary)
        try:
            save(out, "FAILED.json", dict(phase_complete=False, candidate_calls=CALLS,
                first_error=original_first, terminal_error=primary, saved=list(SAVED),
                pending_original=PENDING_ORIGINAL, pending_file=pending_pin,
                write_attempts=list(WRITE_ATTEMPTS), reserved_bytes=RESERVED_BYTES,
                secondary_errors=list(SECONDARY_ERRORS),
                secondary_unrecorded=SECONDARY_UNRECORDED,
                partial_file_observations_are_prefix_only=True), deadline=False)
        except BaseException as secondary:
            print(json.dumps(dict(primary=original_first, terminal=primary,
                pending_original=PENDING_ORIGINAL, write_attempts=WRITE_ATTEMPTS,
                secondary_errors=SECONDARY_ERRORS,
                secondary_unrecorded=SECONDARY_UNRECORDED,
                evidence_write_error=error_record(secondary))),
                file=sys.stderr, flush=True)
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
