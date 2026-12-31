"""SOURCE_ONLY fixed13 exact geometry qualification; no host rounding claim."""
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
import traceback
from fractions import Fraction as Q
from types import ModuleType

ROOT = Path(__file__).resolve().parent
FROZEN = {
    "alpha_control_cells.py": (7960, "e453f4764961668e1e86884834aadc09e3b334bea041266c3f2d2c7865a72eda"),
    "GEOMETRY_SPEC.json": (10647, "8f4ad1a209e5ff6c09198e33f95bda2b2b8ac763f32cdf2287aaa344b09b1509"),
    "geometry_reference.py": (7889, "070ac9e77fc5c0381ef64e07fe61f0ff6dea75507c9387d81b06a6fe00c85d59"),
}
ORDER = ("G0_exact_zero", "G1_exact_one", "G2_half",
         "G3_independent_sum_not_one", "G4_positive_underflows_zero",
         "G5_smallest_subnormal_midpoint", "G6_above_zero_midpoint",
         "G7_positive_complement_underflows", "I0_zero_zero",
         "N0_float_type", "N1_negative", "N2_above_one",
         "N3_external_2049_denominator_bits")
SOURCE_LIMIT = 131072
OUTPUT_LIMIT = 1048576
SUMMARY_RESERVE = 65536
WALL_SOFT = 35
checks = 0
emitted_bytes = 0
emitted_records = 0


def need(ok, label):
    global checks
    checks += 1
    if not ok:
        raise AssertionError(label)


def pin(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()


def signature(value):
    names = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size",
             "st_mtime_ns", "st_ctime_ns")
    return {name: str(getattr(value, name)) for name in names}


def read_fixed(name, expected):
    path = ROOT / name
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = None
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
             "single-link regular input/source")
        need(0 < before.st_size <= SOURCE_LIMIT, "source/input read cap")
        blocks, count = [], 0
        while count <= SOURCE_LIMIT:
            part = os.read(fd, min(65536, SOURCE_LIMIT + 1 - count))
            if not part:
                break
            blocks.append(part)
            count += len(part)
        after, named = os.fstat(fd), path.lstat()
        raw = b"".join(blocks)
        need(signature(before) == signature(after) == signature(named)
             and len(raw) == before.st_size, "unchanged whole file read")
        need(pin(raw) == expected, "exact frozen input/source pin")
        return raw, {"bytes": len(raw), "sha256": pin(raw)[1],
                     "signature": signature(before)}
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                raise
            primary.add_note("additional read close failure: " + repr(error))


def encode(value):
    def exact(x):
        if type(x) is Q:
            return {"numerator": str(x.numerator), "denominator": str(x.denominator)}
        raise TypeError(type(x).__name__)
    return (json.dumps(value, default=exact, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


def error_row(error):
    return {"type": type(error).__name__, "message": str(error)[:4096],
            "traceback": traceback.format_exc()[-8192:]}


def write_all(stream, raw):
    offset = 0
    while offset < len(raw):
        n = stream.write(raw[offset:offset + 65536])
        if type(n) is not int or not 0 < n <= min(65536, len(raw)-offset):
            raise OSError("exact stream write made invalid progress")
        offset += n
    stream.flush()
    os.fsync(stream.fileno())


def emit(record, final=False):
    global emitted_bytes, emitted_records
    raw = encode(dict(record, stream_index=emitted_records))
    limit = OUTPUT_LIMIT if final else OUTPUT_LIMIT-SUMMARY_RESERVE
    if emitted_bytes + len(raw) > limit:
        raise OSError("full-journal stdout bound exceeded; no further case")
    write_all(sys.stdout.buffer, raw)
    emitted_bytes += len(raw)
    emitted_records += 1


def load_module(name, filename, raw):
    need(name not in sys.modules, "no candidate module replacement")
    module = ModuleType(name)
    module.__file__ = str(ROOT / filename)
    sys.modules[name] = module
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module


def main():
    started = time.monotonic()
    report = {
        "schema": "hepta.alpha-geometry.fixed13.summary.v1",
        "status": "STARTED", "cases_started": 0, "cases_completed": 0,
        "normal_completed": 0, "incompatible_completed": 0, "refusals_completed": 0,
        "candidate_calls_started": 0, "candidate_returned": 0,
        "candidate_refusals_observed": 0, "current_case": None,
        "first_error": None, "case_failures": [], "integrity_errors": [],
        "module_loads_started": 0, "module_loads_completed": 0,
        "source_before": {}, "source_after": {},
        "total_candidate_rounds": 0, "total_candidate_bisection_steps": 0,
        "risk_calls": 0, "H_calls": 0, "model_calls": 0, "provider_calls": 0,
        "original_science_replayed": False,
        "runtime_fraction_float_semantics_qualified": False,
        "Torch_log_softmax_admission_qualified": False,
        "invalid_type_float_literal_inputs": 0,
    }
    expected = {}
    try:
        need(sys.version_info >= (3, 11) and sys.platform == "linux", "Linux Python>=3.11")
        need(sys.flags.isolated == 1 and sys.flags.no_site == 1
             and sys.dont_write_bytecode, "require -I -S -B")
        need(len(sys.argv) == 3 and len(sys.argv[1]) == 64
             and all(c in "0123456789abcdef" for c in sys.argv[1]),
             "exact self hash and byte arguments")
        self_size = int(sys.argv[2])
        need(0 < self_size <= SOURCE_LIMIT, "bounded self source")
        expected = dict(FROZEN, **{"QUALIFY_GEOMETRY13.py": (self_size, sys.argv[1])})
        resource.setrlimit(resource.RLIMIT_CPU, (25, 30))
        resource.setrlimit(resource.RLIMIT_AS, (256*1048576, 256*1048576))
        resource.setrlimit(resource.RLIMIT_FSIZE, (OUTPUT_LIMIT, OUTPUT_LIMIT))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        uname = os.uname()
        report["environment"] = {
            "python": ".".join(map(str, sys.version_info[:3])),
            "uname": {k: getattr(uname, k) for k in
                      ("sysname", "nodename", "release", "version", "machine")},
            "allowed_cpu": list(os.sched_getaffinity(0)),
            "limits": {"CPU": [25, 30], "AS": 256*1048576,
                       "FSIZE": OUTPUT_LIMIT, "NOFILE": 64, "CORE": 0},
        }
        raw = {}
        for name, target in expected.items():
            raw[name], report["source_before"][name] = read_fixed(name, target)
        spec = json.loads(raw["GEOMETRY_SPEC.json"])
        cases = [("normal", s) for s in spec["normal_cases"]]
        cases += [("incompatible", s) for s in spec["incompatible_pairs"]]
        cases += [("refusal", s) for s in spec["refusals"]]
        need(tuple(s["id"] for _, s in cases) == ORDER and len(cases) == 13,
             "unchanged original13 order")
        emit({"schema": "hepta.alpha-geometry.fixed13.start.v1",
              "source_before": report["source_before"], "environment": report["environment"],
              "order": ORDER, "declared_scope": "integer/Fraction geometry only"})
        report["module_loads_started"] += 1
        ref = load_module("_geometry_reference_fixed13", "geometry_reference.py",
                          raw["geometry_reference.py"])
        report["module_loads_completed"] += 1
        report["module_loads_started"] += 1
        candidate = load_module("_alpha_geometry_fixed13", "alpha_control_cells.py",
                                raw["alpha_control_cells.py"])
        report["module_loads_completed"] += 1
        for category, item in cases:
            need(time.monotonic()-started <= WALL_SOFT, "fixed soft wall deadline")
            report["current_case"] = item["id"]
            report["cases_started"] += 1
            journal = {} if category != "incompatible" else None
            row = {"schema": "hepta.alpha-geometry.fixed13.case.v1",
                   "id": item["id"], "category": category, "status": "STARTED",
                   "spec": item, "journal": journal, "result": None,
                   "reference": None, "first_error": None, "predicates_before": checks}
            try:
                if category == "normal":
                    value = ref.fraction(item["input"])
                    report["candidate_calls_started"] += 1
                    row["result"] = candidate.control_cell(value, journal)
                    report["candidate_returned"] += 1
                    row["reference"] = ref.verify_normal(item, row["result"], journal, need)
                    need(journal["first_error"] is None, "no normal hidden failure")
                elif category == "incompatible":
                    first, second = int(item["first_word_hex"], 16), int(item["second_word_hex"], 16)
                    row["boundary_journal"] = {"call_started": True, "call_returned": False}
                    report["candidate_calls_started"] += 1
                    row["result"] = candidate.interior_pair_cell(first, second)
                    report["candidate_returned"] += 1
                    row["boundary_journal"]["call_returned"] = True
                    need(row["result"] is None and item["expected_result"] is None,
                         "incompatible pair actually empty")
                    need(ref.pair_region(first, second) is None,
                         "independent neighbor regions incompatible")
                else:
                    if item["input_kind"] == "python_float_literal":
                        need(item["literal"] == "0.5", "only frozen invalid float literal")
                        value = 0.5
                        report["invalid_type_float_literal_inputs"] += 1
                    else:
                        need(item["input_kind"] == "Fraction", "frozen refusal input type")
                        value = ref.fraction(item["input"])
                    report["candidate_calls_started"] += 1
                    try:
                        row["result"] = candidate.control_cell(value, journal)
                        report["candidate_returned"] += 1
                    except candidate.CellRefusal as error:
                        report["candidate_refusals_observed"] += 1
                        row["observed_refusal"] = {"type": type(error).__name__, "message": str(error)}
                    else:
                        raise AssertionError("frozen refusal unexpectedly returned")
                    need(row["observed_refusal"] == {"type": item["error_type"],
                         "message": item["error_message"]}, "exact original refusal")
                    need(journal["status"] == "FAILED" and journal["first_error"] ==
                         row["observed_refusal"], "preserved refusal failure")
                    need(journal["rounds_started"] == journal["rounds_completed"] == 0
                         and journal["word_bisection_steps"] == 0 and journal["rounds"] == [],
                         "rejected before hidden rounding work")
                if journal is not None:
                    need(all(journal[k] == 0 for k in (
                         "model_calls", "risk_calls", "H_calls", "float_log_softmax_calls")),
                         "candidate declared zero evaluator calls")
                row["status"] = "PASS"
                report[{"normal": "normal_completed", "incompatible": "incompatible_completed",
                        "refusal": "refusals_completed"}[category]] += 1
                report["cases_completed"] += 1
            except BaseException as error:
                row["status"] = "FAIL"
                row["first_error"] = error_row(error)
                report["case_failures"].append({"id": item["id"],
                    "type": row["first_error"]["type"],
                    "message": row["first_error"]["message"][:512]})
                if report["first_error"] is None:
                    report["first_error"] = row["first_error"]
            finally:
                if journal is not None:
                    report["total_candidate_rounds"] += journal.get("rounds_started", 0)
                    report["total_candidate_bisection_steps"] += journal.get("word_bisection_steps", 0)
                row["predicates_after"] = checks
            emit(row)
        need(report["cases_completed"] == 13 and report["normal_completed"] == 8
             and report["incompatible_completed"] == 1 and report["refusals_completed"] == 4
             and not report["case_failures"], "all13 original cases passed")
        need(report["candidate_calls_started"] == 13 and report["candidate_returned"] == 9
             and report["candidate_refusals_observed"] == 4, "no repeated candidate calls")
        need(report["total_candidate_rounds"] == 16
             and report["total_candidate_bisection_steps"] <= 992, "bounded actual word work")
        report["status"] = "QUALIFIED_FIXED13_GEOMETRY"
    except BaseException as error:
        report["status"] = "FAILED"
        if report["first_error"] is None:
            report["first_error"] = error_row(error)
        else:
            report["terminal_error"] = error_row(error)
    finally:
        for name, target in expected.items():
            try:
                _, report["source_after"][name] = read_fixed(name, target)
            except BaseException as error:
                report["integrity_errors"].append({"file": name, **error_row(error)})
        if report["source_after"] != report["source_before"] or report["integrity_errors"]:
            report["status"] = "FAILED"
    report["worker_predicates"] = checks
    report["wall_elapsed_seconds"] = time.monotonic()-started
    report["records_before_summary"] = emitted_records
    report["stdout_bytes_before_summary"] = emitted_bytes
    try:
        emit(report, final=True)
    except BaseException as error:
        fallback = {"schema": "hepta.alpha-geometry.stream-failure.v1", "status": "FAILED",
                    "first_error": report["first_error"], "final_write_error": error_row(error),
                    "cases_started": report["cases_started"],
                    "cases_completed": report["cases_completed"],
                    "candidate_calls_started": report["candidate_calls_started"],
                    "current_case": report["current_case"], "records_retained": emitted_records,
                    "complete_current_journal_emission_not_assumed": True}
        try:
            raw_fallback = encode(fallback)
            if len(raw_fallback) <= 65536:
                write_all(sys.stderr.buffer, raw_fallback)
        except BaseException:
            pass
        return 1
    return 0 if report["status"] == "QUALIFIED_FIXED13_GEOMETRY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
