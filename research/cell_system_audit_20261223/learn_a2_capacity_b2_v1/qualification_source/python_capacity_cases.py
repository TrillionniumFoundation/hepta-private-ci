"""Artificial B2 capacity qualification; import has no filesystem effects.

Only run_python_capacity_cases() creates sparse fixtures and calls the unmodified
production retained()/audit(). No A2/Reader, formal HAR data, study, or old test
is executed. Logical sparse sizes are not disk reservation or I/O performance.
The enclosing reviewed runner must pin this file and the complete B2 sources.
"""
import hashlib
import importlib
import json
import os
import pathlib
import stat
import sys

CAP = 512 * 1024 * 1024
OLD_CAP = 128 * 1024 * 1024
FIXTURES = (
    ("cap_minus_one", CAP - 1, "WITHIN_RECORDED_RETAINED_BYTES"),
    ("cap_exact", CAP, "WITHIN_RECORDED_RETAINED_BYTES"),
    ("cap_plus_one", CAP + 1, "VIOLATION"),
    ("old_cap_plus_one", OLD_CAP + 1, "WITHIN_RECORDED_RETAINED_BYTES"),
)
MODULE_PINS = {
    "cost_ledger": {
        "relative": "references/cost/cost_ledger.py",
        "bytes": 9428,
        "sha256": "50a11e01b34483f9d042b75f184c4a72fd991d59e786dbc0aa99ddb17c962b9b"
    },
    "ledger_schema": {
        "relative": "references/cost/ledger_schema.py",
        "bytes": 6502,
        "sha256": "0bb4a45779632453e0ababf28f458ce3e97ece3f8f4fd95d032396b0cce0d89e"
    },
    "bindings": {
        "relative": "source/bindings.py",
        "bytes": 4144,
        "sha256": "ce14baab3dcb30962123ee8001324ea17b4808ac9c7c66ce72f2a9beb62f5210"
    },
    "runtime_measure": {
        "relative": "source/runtime_measure.py",
        "bytes": 4089,
        "sha256": "f00e473e5e0a7d3d536f8dc6171e94a3acd571370365753c5e3225e92d1cb399"
    },
    "runtime_owner": {
        "relative": "source/runtime_owner.py",
        "bytes": 6670,
        "sha256": "37b197a22ba6f144278e8826fd4ee6f626bd7a64f38c300d71b45a2c21c81b58"
    }
}
CASE_NAMES = tuple(item[0] for item in FIXTURES) + (
    "retained_decrease_rejected", "unknown_prefix_blocks_followup",
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def checked_path(value):
    path = pathlib.Path(value)
    require(path.is_absolute() and ".." not in path.parts, "absolute normalized path")
    for item in (path, *path.parents):
        require(not item.is_symlink(), "no symlink component")
    return path


def sync_dir(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def mkdir(path):
    path.mkdir(mode=0o700)
    sync_dir(path)
    sync_dir(path.parent)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def put_json(path, value):
    raw = encoded(value)
    require(len(raw) <= 2 * 1024 * 1024, "bounded qualification metadata")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sync_dir(path.parent)
    return {"path": str(path), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest()}


def file_pin(path):
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 <= before.st_size <= 65536, "bounded independent source")
        raw = stream.read(65537)
        after = os.fstat(stream.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    require(len(raw) == before.st_size and
            all(getattr(before, k) == getattr(after, k) for k in fields),
            "source changed during read")
    return {"path": str(path), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest()}


def source_pins(root):
    observed = {}
    for name, expected in MODULE_PINS.items():
        actual = file_pin(checked_path(root / expected["relative"]))
        require(actual["bytes"] == expected["bytes"] and
                actual["sha256"] == expected["sha256"], "exact B2 source: " + name)
        observed[name] = actual
    return observed


def production_modules(root):
    before = source_pins(root)
    names = ("bindings", "runtime_owner", "runtime_measure",
             "ledger_schema", "cost_ledger")
    for name in names:
        if name in sys.modules:
            require(str(getattr(sys.modules[name], "__file__", "")) ==
                    before[name]["path"], "no preloaded foreign module: " + name)
    previous_path, previous_bytecode = sys.path[:], sys.dont_write_bytecode
    try:
        sys.path[:0] = [str(root / "source"), str(root / "references" / "cost")]
        sys.dont_write_bytecode = True
        modules = {name: importlib.import_module(name) for name in names}
    finally:
        sys.path[:] = previous_path
        sys.dont_write_bytecode = previous_bytecode
    for name, module in modules.items():
        require(str(module.__file__) == before[name]["path"],
                "actual production module origin: " + name)
    require(source_pins(root) == before, "sources unchanged across imports")
    require(modules["runtime_measure"].LIMIT_OUTPUT == CAP and
            modules["ledger_schema"].OUTPUT_LIMIT_BYTES == CAP and
            modules["cost_ledger"].OUTPUT_LIMIT_BYTES == CAP,
            "all three production capacity constants are the same B2 bound")
    return modules, before


class Calls:
    def __init__(self, root):
        self.root, self.records = root, []
        self.path = root / "CALLS.jsonl"
        self.stream = self.path.open("xb")
        self.stream.flush()
        os.fsync(self.stream.fileno())
        sync_dir(root)

    def event(self, row):
        self.stream.write(encoded(row))
        self.stream.flush()
        os.fsync(self.stream.fileno())

    def invoke(self, label, target, arguments, operation):
        ordinal = len(self.records) + 1
        stem = f"{ordinal:02d}-{label}"
        original = put_json(self.root / (stem + ".INPUT.json"), {
            "schema": "hepta.learn.a4.b2-artificial-capacity-call.v1",
            "synthetic_only": True, "target": target, "arguments": arguments,
        })
        record = {"ordinal": ordinal, "label": label, "target": target,
                  "input": original, "state": "UNKNOWN"}
        self.records.append(record)
        self.event({"event": "BEGIN", **record})
        try:
            value = operation()
        except Exception as error:
            outcome = {"state": "RAISED", "exception_type": type(error).__name__,
                       "exception_module": type(error).__module__, "message": str(error)}
        else:
            outcome = {"state": "RETURNED", "value": value}
        pin = put_json(self.root / (stem + ".OUTCOME.json"), outcome)
        record.update({"state": outcome["state"], "outcome": pin})
        self.event({"event": "END", **record})
        return outcome

    def close(self):
        if not self.stream.closed:
            self.stream.flush()
            os.fsync(self.stream.fileno())
            self.stream.close()


def returned(outcome):
    require(outcome["state"] == "RETURNED", "expected actual production return")
    return outcome["value"]


def rejected(outcome, message):
    require(outcome == {
        "state": "RAISED", "exception_type": "ValueError",
        "exception_module": "builtins", "message": message,
    }, "exact production rejection and original diagnostic")


def sparse_fixture(root, length):
    path = root / "ARTIFICIAL_SPARSE_PADDING.bin"
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                         os.O_NOFOLLOW, 0o600)
    try:
        os.ftruncate(descriptor, length)
        os.fsync(descriptor)
        observed = os.fstat(descriptor)
    finally:
        os.close(descriptor)
    sync_dir(root)
    require(stat.S_ISREG(observed.st_mode) and observed.st_nlink == 1
            and observed.st_size == length, "actual sparse regular file length")
    return {
        "path": str(path), "logical_bytes": observed.st_size,
        "allocated_blocks_512": observed.st_blocks,
        "mode": stat.S_IMODE(observed.st_mode), "nlink": observed.st_nlink,
        "device": observed.st_dev, "inode": observed.st_ino,
        "mtime_ns": observed.st_mtime_ns, "ctime_ns": observed.st_ctime_ns,
        "content_digest": None, "content_read": False,
        "scope": "ARTIFICIAL_LOGICAL_SIZE_NOT_DISK_RESERVATION_OR_MODEL",
    }


def phase(root, label, amount, ordinal=1, unknown=False):
    interval = {"reserved": 0, "lower": 0, "upper": 0, "exact": 0}
    counts = {name: 0 for name in (
        "reader_completed_records", "native_returned", "host_refusals",
        "head_decodes", "source_rows", "attention_pairs", "publications", "journal_frames",
    )}
    counts.update({"reader_calls": dict(interval), "native_calls": dict(interval)})
    if unknown:
        counts["reader_calls"] = {"reserved": 1, "lower": 0, "upper": 1, "exact": None}
    row = {
        "phase_id": "artificial-capacity:" + label,
        "unit": "frozen:20261223101", "category": "unit_science",
        "learning_generation": 0, "stage": "retention",
        "clock_id": "ARTIFICIAL_COUNTERS_NOT_OBSERVED_RUNTIME",
        "started_ns": ordinal * 10, "finished_ns": None if unknown else ordinal * 10 + 5,
        "observed_through_ns": ordinal * 10 + 5,
        "status": "UNKNOWN" if unknown else "COMPLETE",
        "cpu_ns": 1, "cpu_coverage": "COMPLETE_PROCESS_TREE",
        "rss_bytes": 1, "rss_basis": "SIMULTANEOUS_TREE_PEAK",
        "cgroup_memory_peak_bytes": 1, "bytes_written": 0,
        "retained_unit_output_bytes": amount, "counts": counts,
    }
    original = put_json(root / (label + ".SYNTHETIC_PHASE.json"), {
        "schema": "hepta.learn.a4.b2-artificial-capacity-record.v1",
        "synthetic_only": True, "runtime_observation": False,
        "model_call_or_A2_PASS": False, "phase_without_receipt": row,
    })
    return {**row, "receipt_sha256": original["sha256"]}


def unit_summary(audit):
    require(audit["fixed_units"] == 56 and audit["shared_allocation_denominator"] == 56
            and audit["scientific_completion_established"] is False,
            "unchanged denominator and offline-audit scope")
    require(audit["limits"] == {
        "active_ns_per_unit": 1200 * 10**9, "rss_bytes": 2 * 1024**3,
        "retained_output_bytes": CAP, "training_reader_reserved_per_generation": 1024,
    }, "only declared B2 output bound, other budgets unchanged")
    return audit["units"]["frozen:20261223101"]


def one_boundary(root, fixtures_root, calls, modules, name, length, expected):
    fixture_dir = fixtures_root / name
    mkdir(fixture_dir)
    fixture = sparse_fixture(fixture_dir, length)
    put_json(root / (name + ".FIXTURE.json"), fixture)
    measured = returned(calls.invoke(
        name + "-retained", "runtime_measure.retained",
        {"root": str(fixture_dir), "fixture": fixture},
        lambda: modules["runtime_measure"].retained(fixture_dir)))
    require(type(measured) is int and measured == length,
            "production retained equals independently declared sparse st_size")
    original = phase(root, name, measured)
    result = returned(calls.invoke(
        name + "-audit", "cost_ledger.audit", {"records": [original]},
        lambda: modules["cost_ledger"].audit([original])))
    unit = unit_summary(result)
    require(unit["retained_unit_output_bytes"] == length
            and unit["budget_status"]["retained_output"] == expected
            and unit["recorded_costs_complete"] is True,
            "known synthetic cost and correct inclusive capacity classification")
    return {
        "case": name, "status": "PASS", "fixture": fixture,
        "measured_logical_bytes": measured, "actual_budget_classification": expected,
        "is_model_admission": False,
    }


def decrease_case(root, calls, modules):
    records = [phase(root, "decrease-before", CAP, 1),
               phase(root, "decrease-after", CAP - 1, 2)]
    outcome = calls.invoke(
        "retained-decrease", "cost_ledger.audit", {"records": records},
        lambda: modules["cost_ledger"].audit(records))
    rejected(outcome, "create-only retained output decreased")
    return {"case": "retained_decrease_rejected", "status": "PASS",
            "exception": outcome, "records_preserved": True}


def unknown_case(root, calls, modules):
    first = phase(root, "unknown-prefix", CAP, 1, unknown=True)
    result = returned(calls.invoke(
        "unknown-prefix", "cost_ledger.audit", {"records": [first]},
        lambda: modules["cost_ledger"].audit([first])))
    unit = unit_summary(result)
    require(unit["budget_status"]["retained_output"] == "INCOMPLETE"
            and unit["recorded_costs_complete"] is False
            and unit["active_ns"] is None
            and unit["unresolved_phases"] == [first["phase_id"]]
            and unit["counts"]["reader_calls"] ==
                {"reserved": 1, "lower": 0, "upper": 1, "exact": None},
            "UNKNOWN remains retained incomplete evidence, never invented zero cost")
    following = phase(root, "after-unknown", CAP, 2)
    outcome = calls.invoke(
        "unknown-followup", "cost_ledger.audit", {"records": [first, following]},
        lambda: modules["cost_ledger"].audit([first, following]))
    rejected(outcome, "new phase after unresolved unit work")
    return {"case": "unknown_prefix_blocks_followup", "status": "PASS",
            "prefix_status": unit, "followup_exception": outcome,
            "records_preserved": True}


def check_fixture_originals(fixtures):
    fields = {
        "logical_bytes": "st_size", "allocated_blocks_512": "st_blocks",
        "nlink": "st_nlink", "device": "st_dev", "inode": "st_ino",
        "mtime_ns": "st_mtime_ns", "ctime_ns": "st_ctime_ns",
    }
    for original in fixtures:
        path = checked_path(original["path"])
        observed = path.lstat()
        require(stat.S_ISREG(observed.st_mode)
                and stat.S_IMODE(observed.st_mode) == original["mode"]
                and all(getattr(observed, field) == original[key]
                        for key, field in fields.items())
                and list(path.parent.iterdir()) == [path],
                "original sparse fixture unchanged, no added counted metadata")


def run_python_capacity_cases(output_root, source_root):
    """One create-only helper run: six cases, four retained and seven audit calls."""
    if not __debug__:
        raise RuntimeError("qualification requires an unoptimized Python interpreter")
    root, source = checked_path(output_root), checked_path(source_root)
    require(root.parent.is_dir() and source.is_dir(), "existing exact parent and sources")
    require(not root.is_relative_to(source) and not source.is_relative_to(root),
            "qualification output and frozen source trees are disjoint")
    mkdir(root)
    calls, results, fixtures = None, [], []
    try:
        put_json(root / "RUN_BEGIN.json", {
            "schema": "hepta.learn.a4.b2-python-capacity-qualification.v1",
            "source_root": str(source), "cases": CASE_NAMES,
            "synthetic_only": True, "formal_payload_reads": 0,
            "Reader_or_native_dispatches": 0, "old_qualification_reruns": 0,
            "expected_production_calls": {"runtime_measure.retained": 4, "cost_ledger.audit": 7},
            "expected_fixture_logical_bytes": 1744830465,
            "synthetic_ledger_fields_are_not_runtime_measurements": True,
            "sparse_content_read_or_hash": False,
        })
        modules, before = production_modules(source)
        put_json(root / "SOURCE_BEFORE.json", before)
        fixtures_root, cases_root, calls_root = (
            root / "fixtures", root / "cases", root / "calls")
        for directory in (fixtures_root, cases_root, calls_root):
            mkdir(directory)
        calls = Calls(calls_root)
        for name, length, expected in FIXTURES:
            result = one_boundary(cases_root, fixtures_root, calls, modules,
                                  name, length, expected)
            fixtures.append(result["fixture"])
            put_json(cases_root / (name + ".RESULT.json"), result)
            results.append(result)
        for operation in (decrease_case, unknown_case):
            result = operation(cases_root, calls, modules)
            put_json(cases_root / (result["case"] + ".RESULT.json"), result)
            results.append(result)
        require(tuple(row["case"] for row in results) == CASE_NAMES,
                "fixed complete finite roster")
        require(len(calls.records) == 11
                and sum(r["target"] == "runtime_measure.retained" for r in calls.records) == 4
                and sum(r["target"] == "cost_ledger.audit" for r in calls.records) == 7
                and sum(r["state"] == "RETURNED" for r in calls.records) == 9
                and sum(r["state"] == "RAISED" for r in calls.records) == 2,
                "exact function-call outcomes; no skipped/retried case")
        check_fixture_originals(fixtures)
        require(sum(f["logical_bytes"] for f in fixtures) == 1744830465,
                "all four original artificial sparse lengths retained")
        after = source_pins(source)
        require(after == before, "frozen production sources unchanged")
        put_json(root / "SOURCE_AFTER.json", after)
        calls.close()
        summary = {
            "schema": "hepta.learn.a4.b2-python-capacity-result.v1",
            "status": "PASS", "cases": results, "case_count": 6,
            "production_calls": calls.records,
            "actual_function_calls": {"runtime_measure.retained": 4, "cost_ledger.audit": 7},
            "returned": 9, "expected_raised": 2, "unknown": 0,
            "fixture_logical_bytes": 1744830465,
            "fixture_allocated_bytes": sum(f["allocated_blocks_512"] * 512 for f in fixtures),
            "fixture_content_read_or_hash": False,
            "source_before": before, "source_after": after,
            "synthetic_only": True, "scientific_completion_established": False,
            "Reader_or_native_dispatches": 0, "formal_payload_reads": 0,
            "old_qualification_reruns": 0,
            "scope": "REAL_FUNCTIONS_ARTIFICIAL_COUNTERS_AND_SPARSE_FILES",
            "limits": "No A2 binary, phase admission, physical reservation, or task-utility claim.",
        }
        put_json(root / "RESULT.json", summary)
        return summary
    except BaseException as error:
        failure = {
            "schema": "hepta.learn.a4.b2-python-capacity-failure.v1",
            "status": "FAIL", "exception_type": type(error).__name__, "message": str(error),
            "completed_cases": results,
            "function_calls": [] if calls is None else calls.records,
            "automatic_retry": False, "originals_and_partial_files_retained": True,
        }
        try:
            put_json(root / "FAILURE.json", failure)
        except (OSError, ValueError):
            pass
        raise
    finally:
        if calls is not None:
            calls.close()
