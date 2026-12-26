"""Six isolated storage checks; no scorer, Gaussian, model or numerical suite imports."""
from pathlib import Path
import os
import sys
from qualified_io import Store, RAW_CAP, encode, write_all

FORBIDDEN = ("qualify_cases", "boundary_counterfactual", "gaussian_boundary",
             "cdf_reference", "exact_reference", "rb_fixtures")


def exception_record(error):
    return None if error is None else {"type": type(error).__name__, "message": str(error)}


def fake_write_case(mode):
    raw = b"0123456789"
    prefix, calls, accounted = bytearray(), [], []
    sequence = (2, 1, 99) if mode == "partial" else (3, 0 if mode == "zero" else "raise")
    def writer(fd, data):
        item = sequence[len(calls)]
        row = {"fd": fd, "requested_hex": data.hex(), "instruction": item}
        calls.append(row)
        if item == "raise":
            row["exception"] = "injected writer exception"
            raise OSError("injected writer exception")
        count = min(item, len(data))
        prefix.extend(data[:count])
        row["returned"] = count
        return count
    returned, error = None, None
    try:
        returned = write_all(-1, raw, accounted.append, writer)
    except OSError as exc:
        error = exc
    return {"mode": mode, "original_hex": raw.hex(), "prefix_hex": prefix.hex(),
            "calls": calls, "accounted": accounted, "returned": returned,
            "error": exception_record(error), "simulated_writer_only": True}


def complete_boundary(parent):
    store = Store(parent.root / "fixture_stores" / "IO04", budget=parent.budget)
    rows = ({"index": 0, "kind": "REQUEST", "case": "fixture", "values": [0, 1, -2]},
            {"index": 1, "kind": "RETURN", "case": "fixture", "value": 0.25})
    expected = b"".join(encode(row) for row in rows)
    try:
        store.event("REQUEST", "fixture", values=[0, 1, -2])
        store.event("RETURN", "fixture", value=0.25)
        written = (store.root / "journal.jsonl").read_bytes()
        before = store.counters()
        acknowledged = store.boundary("IO04_SCIENTIFIC_BOUNDARY")
        after = store.counters()
    finally:
        store.close()
    return {"expected_hex": expected.hex(), "written_hex": written.hex(),
            "before": before, "boundary": acknowledged, "after": after,
            "closed": store.counters(),
            "ack_exists": (store.root / acknowledged["acknowledgment_file"]).is_file()}


class BrokenAckStore(Store):
    def __init__(self, root, budget):
        super().__init__(root, budget=budget)
        self.armed = True
        self.injected_calls = []

    def _timed(self, name, function, *args):
        if name == "write" and function is write_all and self.armed and args[0] != self.journal:
            self.armed = False
            def writer(fd, raw):
                row = {"requested_hex": raw.hex()}
                self.injected_calls.append(row)
                if len(self.injected_calls) == 1:
                    count = os.write(fd, raw[:3])
                    row["actual_returned"] = count
                    return count
                row["exception"] = "injected ACK write failure"
                raise OSError("injected ACK write failure")
            return super()._timed(name, function, *args, writer)
        return super()._timed(name, function, *args)


def failed_ack(parent):
    store = BrokenAckStore(parent.root / "fixture_stores" / "IO05", parent.budget)
    first_error = None
    store.event("RETURN", "fixture", value=7)
    try:
        store.boundary("IO05_EXPECTED_ACK_FAILURE")
    except OSError as error:
        first_error = error
    before = store.counters()
    partial_path = store.root / "durability" / "0000_ACK.json"
    partial = partial_path.read_bytes() if partial_path.exists() else b""
    close_error = None
    try:
        store.close()
    except OSError as error:
        close_error = error
    return {"first_error": exception_record(first_error),
            "injected_calls": store.injected_calls, "partial_ack_hex": partial.hex(),
            "before_close": before, "after_close": store.counters(),
            "close_error": exception_record(close_error),
            "original_failure_not_reclassified": True}


def corrupted_journal(parent):
    store = Store(parent.root / "fixture_stores" / "IO06", budget=parent.budget)
    store.event("RETURN", "fixture", value=7)
    path = store.root / "journal.jsonl"
    original = path.read_bytes()
    parent.put("io/IO06_EXPECTED_ORIGINAL.json", {"complete_original_hex": original.hex()})
    corrupted = b"!"  # One byte, same file extent, deliberately invalid JSON.
    if store.budget.physical_written + len(corrupted) > RAW_CAP:
        raise RuntimeError("Fixed shared byte cap before fixture overwrite")
    fd = os.open(path, os.O_WRONLY)
    try:
        store._timed("write", write_all, fd, corrupted, store._account)
        store._timed("fsync", os.fsync, fd)
    finally:
        os.close(fd)
    boundary_error = None
    try:
        store.boundary("IO06_EXPECTED_READBACK_FAILURE")
    except OSError as error:
        boundary_error = error
    before = store.counters()
    close_error = None
    try:
        store.close()
    except OSError as error:
        close_error = error
    return {"original_hex": original.hex(), "retained_corrupted_hex": path.read_bytes().hex(),
            "boundary_error": exception_record(boundary_error),
            "close_error": exception_record(close_error),
            "before_close": before, "after_close": store.counters()}

def run(store):
    forbidden = sorted(name for name in FORBIDDEN if name in sys.modules)
    store.put("IO_IMPORT_ADMISSION.json", {"forbidden_scientific_modules_present": forbidden,
              "role": "io", "numerical_matrix_invoked": False})
    if forbidden:
        raise ValueError("Pure I/O role imported scientific modules")
    (store.root / "fixture_stores").mkdir(exist_ok=False)
    counts = {"cases_passed": 0, "fake_writer_attempts": 0, "injected_ack_writer_attempts": 0,
              "models": 0, "qp": 0, "gaussian_calls": 0, "numeric_scorer_calls": 0}
    store.operation_counts = counts
    cases = (
        ("IO01", lambda: fake_write_case("partial"),
         lambda r: r["error"] is None and r["returned"] == 10
         and r["prefix_hex"] == r["original_hex"] and r["accounted"] == [2, 1, 7]
         and len(r["calls"]) == 3),
        ("IO02", lambda: fake_write_case("zero"),
         lambda r: r["returned"] is None and r["error"]["type"] == "OSError"
         and "No valid write progress" in r["error"]["message"]
         and r["prefix_hex"] == b"012".hex() and r["accounted"] == [3]
         and len(r["calls"]) == 2),
        ("IO03", lambda: fake_write_case("raise"),
         lambda r: r["returned"] is None and r["error"]["message"] == "injected writer exception"
         and r["prefix_hex"] == b"012".hex() and r["accounted"] == [3]
         and len(r["calls"]) == 2),
        ("IO04", lambda: complete_boundary(store),
         lambda r: r["written_hex"] == r["expected_hex"]
         and r["before"]["timing"]["fsync"]["attempts"] == 0
         and r["before"]["journal_written_bytes"] > 0
         and r["before"]["journal_fsynced_bytes"] == 0
         and r["before"]["journal_readback_verified_bytes"] == 0
         and r["after"]["durable_prefix_acknowledgments"] == 1
         and r["after"]["journal_readback_verified_bytes"] == r["after"]["journal_written_bytes"]
         and r["after"]["journal_fsynced_bytes"] == r["after"]["journal_written_bytes"]
         and r["ack_exists"]
         and r["closed"]["final_complete_journal_readback"]["actual_prefix_verified"]
         and r["closed"]["finalization_errors"] == []),
        ("IO05", lambda: failed_ack(store),
         lambda r: r["first_error"]["message"] == "injected ACK write failure"
         and len(r["injected_calls"]) == 2
         and 0 < r["injected_calls"][0]["actual_returned"] <= 3
         and r["partial_ack_hex"] == bytes.fromhex(r["injected_calls"][0]["requested_hex"]
            )[:r["injected_calls"][0]["actual_returned"]].hex()
         and r["before_close"]["durable_prefix_acknowledgments"] == 0
         and r["before_close"]["journal_readback_verified_bytes"]
             == r["before_close"]["journal_written_bytes"]
         and r["close_error"] is None
         and r["after_close"]["boundary_attempts"] == 2
         and r["after_close"]["durable_prefix_acknowledgments"] == 1
         and r["after_close"]["final_complete_journal_readback"]["actual_prefix_verified"]),
        ("IO06", lambda: corrupted_journal(store),
         lambda r: r["retained_corrupted_hex"] != r["original_hex"]
         and r["boundary_error"]["type"] == "OSError"
         and "prefix differs" in r["boundary_error"]["message"]
         and r["before_close"]["durable_prefix_acknowledgments"] == 0
         and r["before_close"]["journal_readback_verified_bytes"] == 0
         and r["close_error"]["type"] == "OSError"
         and r["after_close"]["final_complete_journal_readback"] is None
         and tuple(e["operation"] for e in r["after_close"]["finalization_errors"])
             == ("final_boundary", "complete_journal_readback"))
    )
    completed = []
    for label, function, predicate in cases:
        store.check_time("io_case_entry:" + label)
        store.put("io/" + label + "_REQUEST.json",
                  {"case": label, "fixed_fixture": True, "science_calls": 0})
        store.boundary("IO_REQUEST:" + label)
        try:
            returned = function()
        except BaseException as error:
            store.put("io/" + label + "_UNEXPECTED_ERROR.json",
                      {"case": label, "error": exception_record(error)})
            store.boundary("IO_UNEXPECTED_ERROR:" + label)
            raise
        store.put("io/" + label + "_RETURN.json", returned)
        store.boundary("IO_RETURN:" + label)
        store.check_time("io_return_retained:" + label)
        passed = bool(predicate(returned))
        row = {"case": label, "passed": passed}
        store.event("IO_CHECK_BEFORE_ASSERT", label, result=row)
        store.boundary("IO_CHECK:" + label)
        if not passed:
            raise AssertionError("Fixed I/O check failed: " + label)
        counts["cases_passed"] += 1
        if label in ("IO01", "IO02", "IO03"):
            counts["fake_writer_attempts"] += len(returned["calls"])
        if label == "IO05":
            counts["injected_ack_writer_attempts"] += len(returned["injected_calls"])
        completed.append(row)
    check = {"observed": dict(counts), "expected_cases": 6,
             "expected_fake_writer_attempts": 7, "expected_injected_ack_writer_attempts": 2,
             "shared_physical_bytes": store.budget.physical_written, "cap": RAW_CAP}
    store.put("IO_FINAL_COUNT_CHECK.json", check)
    store.boundary("IO_FINAL_COUNT_CHECK")
    if (counts["cases_passed"] != 6 or counts["fake_writer_attempts"] != 7
            or counts["injected_ack_writer_attempts"] != 2
            or store.budget.physical_written > RAW_CAP
            or any(name in sys.modules for name in FORBIDDEN)):
        raise AssertionError("Pure I/O counts, cap or import boundary differs")
    return {"schema": "hepta.natural400.rb.io_qualification.v2", "status": "PASSED",
            "counts": counts, "cases": completed, "models": 0, "rng": 0,
            "numerical_matrix_invoked": False, "scorer_calls": 0,
            "forbidden_scientific_modules_present": [],
            "old_21_case_replay": False, "retained_deliberate_corruption_is_fixture": True}
