"""Bounded synthetic qualification; no production owner or model operations."""
import hashlib
import json
import os
import resource
import signal
import stat
import sys
import time

CORE_SHA = "9e0cf74a6fb1a800cc4612acc250328ac171b9c177cb19d6e04b7f213b38e149"
FIXTURE_SHA = "0173db2788df62c9bc43d69612e11ad637bd9a919eb65e92cbe243184686e8ad"
API_CAP = 64
REPORT_CAP = 131072
TOTAL_READ_CAP = 1048576
FILES = {
    "field_owner_schema.py": 32768,
    "FIXTURES_V1.json": 262144,
    "qualify_field_owner.py": 24576,
    "PROTOCOL_V1_ZH.md": 24576,
    "PRODUCTION_INTERFACE_MAP_V1_ZH.md": 24576,
    "SOURCE_IDENTITIES_V1.json": 16384,
    "SOURCE_STATUS_V1.json": 8192,
}
FALSE_FIELDS = (
    "payload_bytes_verified", "authority_verified", "durability_verified",
    "native_output_verified", "dispatch_authorized", "publication_authorized",
    "production_adoption",
)


class QualificationError(Exception):
    pass


def require(condition, label):
    if not condition:
        raise QualificationError(label)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True,
                      allow_nan=False, separators=(",", ":")).encode("ascii")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pairs(values):
    result = {}
    for key, value in values:
        require(key not in result, "DUPLICATE_METADATA_KEY")
        result[key] = value
    return result


def reject_number(_):
    raise QualificationError("NONINTEGER_METADATA")


def metadata(raw):
    return json.loads(raw.decode("ascii"), object_pairs_hook=pairs,
                      parse_float=reject_number, parse_constant=reject_number)


def deadline(_signum, _frame):
    raise QualificationError("WALL_DEADLINE")


def bounded_read(path, cap, io):
    io["reads_attempted"] += 1
    before = os.lstat(path)
    require(stat.S_ISREG(before.st_mode), "REGULAR_FILE_REQUIRED")
    require(before.st_size <= cap, "STAT_SIZE_CAP")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        opened = os.fstat(fd)
        require(stat.S_ISREG(opened.st_mode)
                and (opened.st_dev, opened.st_ino) == (before.st_dev, before.st_ino),
                "OPEN_IDENTITY")
        with os.fdopen(fd, "rb") as handle:
            fd = None
            raw = handle.read(cap + 1)
            io["reads_returned"] += 1
            io["bytes_read"] += len(raw)
            require(io["bytes_read"] <= TOTAL_READ_CAP, "TOTAL_READ_CAP")
    finally:
        if fd is not None:
            os.close(fd)
    require(len(raw) <= cap and len(raw) == opened.st_size, "READ_SIZE")
    after = os.lstat(path)
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns),
            "READ_METADATA_CHANGED")
    io["reads_completed"] += 1
    return raw


def identified(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}


def limits():
    require(sys.platform.startswith("linux"), "LINUX_REQUIRED")
    require(sys.version_info >= (3, 10), "PYTHON_VERSION")
    resource.setrlimit(resource.RLIMIT_CPU, (5, 8))
    resource.setrlimit(resource.RLIMIT_AS, (128 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    allowed = sorted(os.sched_getaffinity(0))
    require(bool(allowed), "EMPTY_AFFINITY")
    os.sched_setaffinity(0, {allowed[0]})
    signal.signal(signal.SIGALRM, deadline)
    signal.setitimer(signal.ITIMER_REAL, 18.0)
    return allowed[0]


def validate_fixture(fixture):
    require(type(fixture) is dict
            and fixture.get("schema") == "pft.field-owner-qualification-fixtures.v1",
            "FIXTURE_SCHEMA")
    require(fixture.get("authority") == "TEST_ONLY_UNAUTHENTICATED_RECORDS",
            "FIXTURE_AUTHORITY")
    documents, cases = fixture["documents"], fixture["cases"]
    require(type(documents) is dict and len(documents) == 61, "DOCUMENT_ROSTER")
    require(type(cases) is list and len(cases) == API_CAP, "CASE_ROSTER")
    raw_docs = {}
    for name, text in documents.items():
        require(type(name) is str and len(name) <= 80
                and type(text) is str, "DOCUMENT_TYPE")
        raw = text.encode("ascii")
        require(0 < len(raw) <= 65537, "FIXTURE_DOCUMENT_CAP")
        raw_docs[name] = raw
    names = set()
    api_roster = {"validate_bundle", "validate_inference", "validate_transition"}
    for case in cases:
        require(type(case) is dict and set(case) ==
                {"name", "api", "documents", "clock", "expected"}, "CASE_FIELDS")
        require(type(case["name"]) is str and len(case["name"]) <= 96
                and case["name"] not in names, "CASE_NAME")
        names.add(case["name"])
        require(case["api"] in api_roster, "CASE_API")
        refs = case["documents"]
        require(type(refs) is list and all(type(k) is str and k in raw_docs
                                          for k in refs), "CASE_DOCUMENTS")
        expected_arity = {"validate_bundle": (1,), "validate_inference": (2,),
                          "validate_transition": (3, 4)}[case["api"]]
        require(len(refs) in expected_arity, "CASE_ARITY")
        expected = case["expected"]
        require(type(expected) is dict
                and set(expected) in ({"return"}, {"error"}), "CASE_EXPECTED")
        if "error" in expected:
            require(type(expected["error"]) is str
                    and len(expected["error"]) <= 80, "EXPECTED_ERROR")
        else:
            require(type(expected["return"]) is dict, "EXPECTED_RETURN")
    require(sum("return" in c["expected"] for c in cases) == 20
            and sum("error" in c["expected"] for c in cases) == 44,
            "EXPECTED_CARDINALITIES")
    return raw_docs, cases


def run_cases(namespace, raw_docs, cases, report):
    schema_error = namespace["SchemaError"]
    ledger = report["calls"]
    for index, case in enumerate(cases, 1):
        require(ledger["attempted"] < API_CAP, "API_CALL_CAP")
        refs = case["documents"]
        args = [raw_docs[name] for name in refs]
        clock = metadata(canonical(case["clock"]))
        before = [{"document": name, **identified(raw_docs[name])} for name in refs]
        clock_before = sha(canonical(clock))
        record = {"index": index, "name": case["name"], "api": case["api"],
                  "input_before": before, "clock_before_sha256": clock_before,
                  "status": "entered", "passed": False}
        report["records"].append(record)
        ledger["attempted"] += 1
        try:
            api = namespace[case["api"]]
            if case["api"] == "validate_bundle":
                returned = api(args[0])
            elif case["api"] == "validate_inference":
                returned = api(args[0], args[1], clock)
            else:
                returned = api(args[0], args[1], args[2], clock,
                               retained_raw=args[3] if len(args) == 4 else None)
            ledger["returned"] += 1
            record["status"] = "returned"
            record["result"] = returned
            expected = case["expected"]
            record["passed"] = (
                "return" in expected
                and canonical(returned) == canonical(expected["return"])
                and all(returned.get(key) is False for key in FALSE_FIELDS)
                and returned.get("executed", False) is False
                and returned.get("mutation_performed", False) is False)
        except schema_error as exc:
            ledger["schema_rejected"] += 1
            record["status"] = "schema_rejected"
            record["error"] = {"type": type(exc).__name__, "message": str(exc)}
            record["passed"] = (type(exc) is schema_error
                                and case["expected"] == {"error": str(exc)})
        except QualificationError:
            raise
        except Exception as exc:
            ledger["unexpected_exceptions"] += 1
            record["status"] = "unexpected_exception"
            record["error"] = {"type": type(exc).__name__,
                               "message": str(exc)[:240]}
        finally:
            after = [{"document": name, **identified(raw_docs[name])}
                     for name in refs]
            clock_after = sha(canonical(clock))
            record["input_after"] = after
            record["clock_after_sha256"] = clock_after
            record["arguments_unchanged"] = (
                before == after and clock_before == clock_after)
        record["passed"] = bool(record["passed"] and record["arguments_unchanged"])
        if record["passed"]:
            ledger["validated"] += 1
        else:
            ledger["mismatches"] += 1
    require(ledger == {"attempted": 64, "returned": 20, "schema_rejected": 44,
                       "unexpected_exceptions": 0, "validated": 64,
                       "mismatches": 0}, "FIXED_RESULTS_NOT_MET")


def main():
    report = {
        "schema": "pft.field-owner-qualification-result.v1",
        "status": "entered", "science_execution": False,
        "real_owner_access": False, "real_CAS": False,
        "production_adoption": False, "real_authority_verified": False,
        "model_calls": 0, "cloud_calls": 0, "real_dispatches": 0,
        "real_mutations": 0, "whole_process_cost": None,
        "calls": {"attempted": 0, "returned": 0, "schema_rejected": 0,
                  "unexpected_exceptions": 0, "validated": 0, "mismatches": 0},
        "io": {"reads_attempted": 0, "reads_returned": 0, "reads_completed": 0,
               "bytes_read": 0},
        "planned_api_calls": API_CAP,
        "records": [], "source_pre": {}, "source_post": {},
        "errors": [], "source_post_complete": False,
        "report_complete": False,
        "cost_scope": "observed process prefix through postchecks; final JSON and stdout excluded",
    }
    wall0, cpu0 = time.monotonic(), time.process_time()
    base = os.path.dirname(os.path.abspath(__file__))
    expected = None
    source_pre = {}
    freeze_raw = None
    exit_code = 1
    try:
        require(len(sys.argv) == 1, "NO_COMMAND_LINE_ARGUMENTS")
        report["cpu_affinity"] = [limits()]
        report["runtime"] = {"python": sys.version, "executable": sys.executable,
                             "platform": sys.platform, "pid": os.getpid()}
        freeze_raw = bounded_read(os.path.join(base, "SOURCE_FREEZE_V1.json"),
                                  8192, report["io"])
        report["freeze"] = identified(freeze_raw)
        freeze = metadata(freeze_raw)
        require(freeze.get("schema") == "pft.field-owner-qualification-freeze.v1",
                "FREEZE_SCHEMA")
        expected = freeze["files"]
        require(type(expected) is dict and set(expected) == set(FILES),
                "FREEZE_ROSTER")
        sources = {}
        for name, cap in FILES.items():
            raw = bounded_read(os.path.join(base, name), cap, report["io"])
            identity = identified(raw)
            report["source_pre"][name] = identity
            require(identity == expected[name], "SOURCE_PRE_IDENTITY:" + name)
            sources[name] = raw
            source_pre[name] = identity
        require(sha(sources["field_owner_schema.py"]) == CORE_SHA, "ORIGINAL_CORE_PIN")
        require(sha(sources["FIXTURES_V1.json"]) == FIXTURE_SHA, "LITERAL_FIXTURE_PIN")
        fixture = metadata(sources["FIXTURES_V1.json"])
        raw_docs, cases = validate_fixture(fixture)
        report["document_identities"] = {name: identified(raw)
                                         for name, raw in raw_docs.items()}
        namespace = {"__name__": "qualified_research_field_owner_schema",
                     "__file__": os.path.join(base, "field_owner_schema.py")}
        report["core_compile_attempted"] = 1
        code = compile(sources["field_owner_schema.py"], namespace["__file__"], "exec")
        report["core_compile_returned"] = 1
        report["core_load_attempted"] = 1
        exec(code, namespace)
        report["core_load_returned"] = 1
        run_cases(namespace, raw_docs, cases, report)
        report["status"] = "all_fixed_synthetic_controls_passed"
        exit_code = 0
    except BaseException as exc:
        report["status"] = "failed"
        report["errors"].append({"phase": "main", "type": type(exc).__name__,
                                  "message": str(exc)[:240]})
    finally:
        if expected is not None:
            post_ok = True
            for name, cap in FILES.items():
                try:
                    raw = bounded_read(os.path.join(base, name), cap, report["io"])
                    identity = identified(raw)
                    report["source_post"][name] = identity
                    require(identity == expected[name]
                            and identity == source_pre.get(name),
                            "SOURCE_POST_IDENTITY:" + name)
                except BaseException as exc:
                    post_ok = False
                    report["errors"].append({"phase": "source_post", "file": name,
                                              "type": type(exc).__name__,
                                              "message": str(exc)[:240]})
            try:
                final_freeze = bounded_read(
                    os.path.join(base, "SOURCE_FREEZE_V1.json"), 8192, report["io"])
                report["freeze_post"] = identified(final_freeze)
                require(final_freeze == freeze_raw, "FREEZE_CHANGED")
            except BaseException as exc:
                post_ok = False
                report["errors"].append({"phase": "freeze_post",
                                          "type": type(exc).__name__,
                                          "message": str(exc)[:240]})
            report["source_post_complete"] = post_ok
            if not post_ok:
                exit_code = 1
                report["status"] = "failed"
        else:
            exit_code = 1
        report["observed_prefix_wall_seconds"] = time.monotonic() - wall0
        report["observed_prefix_cpu_seconds"] = time.process_time() - cpu0
        usage = resource.getrusage(resource.RUSAGE_SELF)
        report["observed_prefix_ru_user_seconds"] = usage.ru_utime
        report["observed_prefix_ru_system_seconds"] = usage.ru_stime
        report["observed_prefix_peak_rss_kib"] = usage.ru_maxrss
        signal.setitimer(signal.ITIMER_REAL, 0)
    report["all_planned_calls_completed"] = (
        report["calls"]["attempted"] == API_CAP
        and sum(report["calls"][k] for k in
                ("returned", "schema_rejected", "unexpected_exceptions")) == API_CAP)
    report["record_capture_complete"] = all(
        record["status"] != "entered" for record in report["records"])
    report["report_complete"] = True
    output = canonical(report) + b"\n"
    if len(output) > REPORT_CAP:
        output = canonical({
            "schema": report["schema"], "status": "failed",
            "error": "REPORT_CAP", "report_complete": False,
            "records_retained": False, "calls": report["calls"],
            "complete_report_bytes": len(output),
            "whole_process_cost": None, "production_adoption": False,
        }) + b"\n"
        exit_code = 1
    sys.stdout.buffer.write(output)
    sys.stdout.buffer.flush()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
