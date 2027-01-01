"""One bounded, fixed eight-call qualification; no external or old science."""
import hashlib
import json
import math
import os
import resource
import stat
import sys
import types
from fractions import Fraction

CORE_PIN = (13517, "1c455927610a9c5c94ef55099e5a69d278014bbb16eb53233877793c6b663ddd")
REQUEST_PIN = (3654, "9a9a800997f16ce7836fb1d56471e99a30825dc2be97faa20338632638be97c5")
SOURCE_NAMES = {"brownian_laplace_box.py", "run_laplace_qualification.py", "local_laplace_once.py",
                "wire_process_cleanup_v2.py", "REQUESTS_V1.json", "PROTOCOL_V1_ZH.md"}
OUTPUT_CAP = 45056
CASE_CAPS = (14336, 14336, 4096, 4096, 1024, 1024, 1024, 1024)
EXPECTED_IDS = ("analytic_ln2", "analytic_ln3", "same_root_not_established",
                "box_contains_valid_law", "conditional_contract_rejected",
                "zero_q_rejected", "noncanonical_rational_rejected", "input_129_bits_rejected")
R = {"schema": "pft.brownian-laplace.qualification-result.v1", "status": "entered",
     "cases": [], "errors": [], "source_before": {}, "source_after": {},
     "counts": {"core_attempted": 0, "core_returned": 0, "expected_rejections": 0,
                "cases_validated": 0, "assertions_attempted": 0, "assertions_validated": 0,
                "oracle_attempted": 0, "oracle_returned": 0},
     "io": {"reads_attempted": 0, "reads_returned": 0, "reads_validated": 0, "bytes_returned": 0,
            "closes_attempted": 0, "closes_returned": 0},
     "hashing": {"calls": 0, "bytes": 0}, "automatic_retry": False}


class Failure(Exception):
    pass


def need(ok, code):
    if not ok:
        raise Failure(code)


def check(ok, code):
    R["counts"]["assertions_attempted"] += 1
    need(ok, code)
    R["counts"]["assertions_validated"] += 1


def identity(raw):
    R["hashing"]["calls"] += 1
    R["hashing"]["bytes"] += len(raw)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")


def parse(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            need(key not in value, "DUPLICATE_JSON_KEY")
            value[key] = item
        return value
    def bad(unused):
        raise Failure("NONFINITE_JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def read_bound(path, cap, pin):
    d = R["io"]; d["reads_attempted"] += 1
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "INPUT_TYPE_SIZE")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(cap + 1)
            d["reads_returned"] += 1; d["bytes_returned"] += len(raw)
        after = os.fstat(fd)
        need(len(raw) == before.st_size and len(raw) <= cap and
             all(getattr(before, k) == getattr(after, k) for k in
                 ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")), "INPUT_CHANGED")
        observed = identity(raw)
        need(observed == {"bytes": pin[0], "sha256": pin[1]}, "INPUT_PIN")
    finally:
        d["closes_attempted"] += 1
        os.close(fd)
        d["closes_returned"] += 1
    d["reads_validated"] += 1
    return raw, observed


def brief(exc):
    return {"type": type(exc).__name__,
            "code": str(exc)[:160] if isinstance(exc, Failure) else "ORDINARY_EXCEPTION"}


def hex_rat(value):
    return {"n_hex": format(value.numerator, "x"), "d_hex": format(value.denominator, "x")}


def oracle_log(m, record):
    """Independent ordinary log series, exact Fraction powers; no core helper."""
    record.update(status="entered", m=m, terms=1024, terms_attempted=0, terms_returned=0,
                  attempted=0, returned=0, validated=0, maximum_fraction_bits=0)
    def operation(kind, a, b, cap=4096):
        record["attempted"] += 1
        need(record["attempted"] <= 3089, "ORACLE_WORK_CAP")
        v = a*b if kind == "mul" else a+b if kind == "add" else a-b if kind == "sub" else a/b
        record["returned"] += 1
        need(type(v) is Fraction, "ORACLE_EXACT_TYPE")
        bits = max(abs(v.numerator).bit_length(), v.denominator.bit_length())
        record["maximum_fraction_bits"] = max(record["maximum_fraction_bits"], bits)
        need(bits <= cap, "ORACLE_FRACTION_CAP")
        record["validated"] += 1
        return v
    try:
        need(type(m) is int and m in (2, 3), "ORACLE_FIXED_M")
        z = Fraction(m-1, m); power = Fraction(1); lower = Fraction(0)
        for j in range(1, 1025):
            record["terms_attempted"] += 1
            power = operation("mul", power, z)
            lower = operation("add", lower, operation("div", power, j))
            record["terms_returned"] += 1
        next_power = operation("mul", power, z)
        remaining = operation("sub", Fraction(1), z)
        divisor = operation("mul", Fraction(1025), remaining)
        tail = operation("div", next_power, divisor)
        upper = operation("add", lower, tail)
        need(0 < lower < upper < 2 and tail > 0, "ORACLE_POSITIVE_TAIL")
        references = {
            "k1": (lower, upper),
            "k2": (operation("mul", Fraction(2), lower, 8192),
                   operation("mul", Fraction(2), upper, 8192)),
            "variance": (operation("div", Fraction(1), operation("mul", upper, upper, 8192), 8192),
                         operation("div", Fraction(1), operation("mul", lower, lower, 8192), 8192)),
            "mu": (operation("div", Fraction(1), operation("mul", Fraction(2), upper, 8192), 8192),
                   operation("div", Fraction(1), operation("mul", Fraction(2), lower, 8192), 8192)),
            "sigma": (operation("div", Fraction(1), upper, 8192),
                      operation("div", Fraction(1), lower, 8192))}
        record["log_enclosure"] = {"lower": hex_rat(lower), "upper": hex_rat(upper)}
        raw = encode({k: [hex_rat(v) for v in pair] for k, pair in references.items()})
        need(len(raw) <= 65536, "ORACLE_REFERENCE_ENCODING_CAP")
        record["reference_identity"] = identity(raw)
        need(record["attempted"] == record["returned"] == record["validated"] == 3089
             and record["terms_returned"] == 1024, "ORACLE_COMPLETE_COUNTS")
        record["status"] = "returned"
        return references
    except BaseException as exc:
        record.update(status="failed", error=brief(exc))
        raise


def output_fraction(v):
    need(type(v) is dict and set(v) == {"numerator", "denominator"}, "CORE_RATIONAL_FIELDS")
    a, b = v["numerator"], v["denominator"]
    need(type(a) is str and type(b) is str and 1 <= len(a) <= 618 and 1 <= len(b) <= 617,
         "CORE_RATIONAL_TEXT_CAP")
    n, d = int(a), int(b)
    need(d > 0 and str(n) == a and str(d) == b and math.gcd(n, d) == 1 and
         max(abs(n).bit_length(), d.bit_length()) <= 2048, "CORE_RATIONAL_CANONICAL_CAP")
    return Fraction(n, d)


def run_case(core, case, index):
    t = {}
    record = {"id": case["id"], "status": "entered", "core_trace": t}
    R["cases"].append(record)
    try:
        R["counts"]["core_attempted"] += 1
        result = None; caught = None
        try:
            result = core.invert_laplace_box(case["request"], t)
            R["counts"]["core_returned"] += 1
            record["core_return_identity"] = identity(encode(result))
        except BaseException as exc:
            caught = exc
            record["core_exception"] = {"type": type(exc).__name__, "reason": str(exc)[:160]}
        expected = case["expected_status"]
        if expected == "input_rejected":
            check(isinstance(caught, core.InputRejected), "EXPECTED_INPUT_REJECTION")
            check(str(caught) == case["expected_reason"] and t["status"] == expected, "REJECTION_REASON")
            R["counts"]["expected_rejections"] += 1
        else:
            check(caught is None and result["status"] == expected and t["status"] == expected,
                  "EXPECTED_NORMAL_RETURN")
            if expected == "not_established":
                check(result["enclosure"] is None and result["reason"] == case["expected_reason"]
                      and result["partial"] is t["partial"], "NOT_ESTABLISHED_CONTRACT")
                record["core_result"] = {k: v for k, v in result.items() if k != "partial"}
                record["core_result"]["partial_ref"] = "core_trace.partial"
            else:
                record["core_result"] = result
                oracle = {}; record["oracle"] = oracle
                R["counts"]["oracle_attempted"] += 1
                references = oracle_log(case["oracle_m"], oracle)
                R["counts"]["oracle_returned"] += 1
                observed = {"k1": result["root_intervals"][0], "k2": result["root_intervals"][1],
                            "variance": result["variance"], "mu": result["mu"], "sigma": result["sigma"]}
                checks = {}; record["oracle_containment"] = checks
                for name, (lower, upper) in references.items():
                    lo = output_fraction(observed[name]["lower"])
                    hi = output_fraction(observed[name]["upper"])
                    checks[name] = {"lower": lo <= lower, "upper": upper <= hi}
                    check(checks[name]["lower"], "ORACLE_LOWER_"+name)
                    check(checks[name]["upper"], "ORACLE_UPPER_"+name)
                check(result["sigma_strictly_positive_from_variance"] is True
                      and result["statistical_confidence_constructed"] is False
                      and result["general_parameter_field_identification"] is False, "POSITIVE_SCOPE")
        arithmetic = t["arithmetic"]
        check(all(arithmetic[key] == case["expected_work"] for key in
                  ("attempted", "admitted", "returned", "validated")), "EXPLICIT_WORK_COUNT")
        reached_logs = expected in ("enclosed", "not_established")
        check(t["log_series_completed"] == (5 if reached_logs else 0)
              and t["series_terms_completed"] == (480 if reached_logs else 0)
              and t["range_reductions_completed"] == (4 if reached_logs else 0)
              and t["sqrt_completed"] == (2 if expected == "enclosed" else 0), "ALGORITHM_COUNTS")
        check(t["returned"] == int(expected != "input_rejected")
              and t["enclosure_completed"] == int(expected == "enclosed"), "RETURN_LEDGER")
        record["status"] = "passed"
    except BaseException as exc:
        record.update(status="failed", check_error=brief(exc))
    raw = encode(record)
    if len(raw) > CASE_CAPS[index]:
        R["errors"].append({"stage": "case_output_cap", "id": case["id"], "bytes": len(raw)})
        # Preserve counters and disclose that complete mathematical diagnostics did not fit.
        record = {"id": case["id"], "status": "failed", "reason": "CASE_OUTPUT_CAP",
                  "omitted_record_identity": identity(raw), "complete_diagnostics_retained": False,
                  "core_trace_counts": {k: v for k, v in t.items() if k not in
                                        ("partial", "log_witnesses", "log_two")},
                  "oracle_counts": {k: v for k, v in record.get("oracle", {}).items()
                                    if k not in ("log_enclosure", "reference_identity")}}
        need(len(encode(record)) <= CASE_CAPS[index], "FALLBACK_CASE_CAP")
        R["cases"][-1] = record
    elif record["status"] == "passed":
        R["counts"]["cases_validated"] += 1


def main():
    pins = {}; root = None; freeze_pin = None; before = {}
    try:
        need(len(sys.argv) == 2 and len(sys.argv[1]) == 64 and
             all(c in "0123456789abcdef" for c in sys.argv[1]), "ARGV")
        need(sys.platform == "linux" and (3, 11) <= sys.version_info[:2] <= (3, 14)
             and sys.flags.isolated == sys.flags.no_site == 1 and sys.dont_write_bytecode, "RUNTIME")
        expected_limits = ((resource.RLIMIT_CPU, (30, 35)), (resource.RLIMIT_AS, (536870912,)*2),
                           (resource.RLIMIT_FSIZE, (0, 0)), (resource.RLIMIT_CORE, (0, 0)),
                           (resource.RLIMIT_NOFILE, (32, 32)))
        need(all(resource.getrlimit(k) == v for k, v in expected_limits)
             and len(os.sched_getaffinity(0)) == 1, "OBSERVED_RESOURCE_LIMITS")
        need(stat.S_ISFIFO(os.fstat(1).st_mode) and stat.S_ISFIFO(os.fstat(2).st_mode), "PIPE_OUTPUTS")
        R["runtime"] = {"python": sys.version, "platform": sys.platform,
                        "affinity": sorted(os.sched_getaffinity(0)), "stdout_stderr_pipes": True,
                        "cpu_limits": [30, 35], "address_space_bytes": 536870912, "filesize_bytes": 0}
        root = os.path.dirname(os.path.abspath(__file__))
        path = os.path.join(root, "SOURCE_FREEZE_V1.json")
        freeze_pin = (os.stat(path, follow_symlinks=False).st_size, sys.argv[1])
        raw, R["freeze_before"] = read_bound(path, 16384, freeze_pin)
        freeze = parse(raw)
        need(freeze["schema"] == "pft.brownian-laplace.qualification-freeze.v1"
             and set(freeze["files"]) == SOURCE_NAMES, "SOURCE_ROSTER")
        pins = {name: (v["bytes"], v["sha256"]) for name, v in freeze["files"].items()}
        need(pins["brownian_laplace_box.py"] == CORE_PIN and pins["REQUESTS_V1.json"] == REQUEST_PIN,
             "FIXED_CORE_REQUEST")
        source = {}
        for name in ("run_laplace_qualification.py", "brownian_laplace_box.py", "REQUESTS_V1.json"):
            raw, before[name] = read_bound(os.path.join(root, name), 65536, pins[name])
            source[name] = raw
        R["source_before"] = before
        core = types.ModuleType("_frozen_brownian_laplace_core")
        R["core_import_attempted"] = 1
        exec(compile(source["brownian_laplace_box.py"], "brownian_laplace_box.py", "exec"), core.__dict__)
        R["core_import_returned"] = 1
        requests = parse(source["REQUESTS_V1.json"])
        need(requests["schema"] == "pft.brownian-laplace.fixed-eight.v1"
             and requests["core_calls"] == 8 and requests["oracle_terms"] == 1024
             and tuple(c["id"] for c in requests["cases"]) == EXPECTED_IDS, "FIXED_CASES")
        for i, case in enumerate(requests["cases"]):
            run_case(core, case, i)
        c = R["counts"]
        need(c["core_attempted"] == c["cases_validated"] == 8 and c["core_returned"] == 4
             and c["expected_rejections"] == 4 and c["oracle_attempted"] == c["oracle_returned"] == 2,
             "QUALIFICATION_TOTALS")
        need(all(r["status"] == "passed" for r in R["cases"]), "CASES_NOT_ALL_PASSED")
        R["status"] = "completed_passed"
    except BaseException as exc:
        R["errors"].append({"stage": "main", **brief(exc)})
        R["status"] = "failed"
    finally:
        for name in before:
            try:
                unused, R["source_after"][name] = read_bound(os.path.join(root, name), 65536, pins[name])
            except BaseException as exc:
                R["errors"].append({"stage": "source_after", "name": name, **brief(exc)})
        if root is not None and freeze_pin is not None:
            try:
                unused, R["freeze_after"] = read_bound(os.path.join(root, "SOURCE_FREEZE_V1.json"), 16384, freeze_pin)
            except BaseException as exc:
                R["errors"].append({"stage": "freeze_after", **brief(exc)})
    if R["errors"] or R["source_before"] != R["source_after"]:
        R["status"] = "failed"
    R["scope"] = {"old_qualifications": 0, "models": 0, "arrays": 0, "samples": 0,
                  "network": 0, "child_processes": 0, "clock_cost": "external whole-child wait4 required"}
    metadata = {k: v for k, v in R.items() if k != "cases"}
    raw = encode(R)
    if len(encode(metadata)) > 4096 or len(raw) > OUTPUT_CAP:
        R["status"] = "failed"
        raw = encode({"schema": R["schema"], "status": "failed", "reason": "TOTAL_OUTPUT_CAP",
                      "full_record_identity": identity(raw), "counts": R["counts"], "io": R["io"],
                      "complete_mathematical_diagnostics_retained": False})
    need(len(raw) <= OUTPUT_CAP, "FINAL_OUTPUT_CAP")
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    return 0 if R["status"] == "completed_passed" and len(encode(metadata)) <= 4096 else 1


if __name__ == "__main__":
    raise SystemExit(main())
