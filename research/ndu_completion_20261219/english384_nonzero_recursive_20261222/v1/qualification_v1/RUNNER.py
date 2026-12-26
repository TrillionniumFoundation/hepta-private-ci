"""Single stdlib-only qualification; sources arrive on stdin.
No filesystem output, candidate-source edits, model, fit, test replay or subprocess.
"""
import sys
import time
import os
import signal
import resource
import builtins
import types
import json
import hashlib
import math
import struct
import fractions

START_NS = time.monotonic_ns()
STDIN_CAP = 65536
STDOUT_CAP = 1048576
RECORD_CAP = 524288
FOOTER_RESERVE = 65536
WRITE_CALL_CAP = 1024
TRACE_CAP = 2000000
EXPECTED = [
    ("english_pair_math.py", "english_pair_math", 7124,
     "487f9f55e20cfb862b43979eed0df9f044b7ace49026e71005a34adda735f90c",
     "b29f218ea73b73a065c147381ddf64ddbd823594"),
    ("english_pair_recursive.py", "english_pair_recursive", 19787,
     "2bf64a1468843cdce058c8e67af72011b636be8a611fd3147bee1e55f383e5fa",
     "9eba7447c4560f59cad159891e8945fe5d06cea5"),
    ("test_english_pair_recursive.py", "test_english_pair_recursive", 9216,
     "50a0bd4e631c25d201a35925fa733d789219016571203547884c6413005fba98",
     "e63a70e950037741a10696c5ec2f8a2e1785e4ab")]
STATE = {"phase": "bootstrap", "first_error": None, "raw_result": None,
         "stdout_bytes": 0, "stdout_requested_bytes": 0, "write_calls": 0, "records": 0,
         "trace_events": 0, "entry_calls": 0, "entry_returns": 0,
         "catalogue_calls": 0, "catalogue_returns": 0,
         "compare_calls": 0, "compare_returns": 0,
         "phi_calls_all": 0, "standalone_phi_calls": 0,
         "standalone_phi_returns": 0, "standalone_phi_exceptions": 0,
         "compile_names": [], "loaded_names": [], "source_checks_after": 0, "cleanup_errors": []}
ACTIVE = {}
MODULES = {}
CODE_KIND = {}
STD = {"fractions": fractions, "hashlib": hashlib, "json": json,
       "math": math, "struct": struct}
SOURCE_ROWS = []
LIMITS = {}


class QualificationStop(BaseException):
    pass


def need(condition, message):
    if not condition:
        raise QualificationStop(message)


def error_record(exc):
    message = str(exc)
    return {"type": type(exc).__name__, "message": message[:4096],
            "message_complete": len(message) <= 4096, "phase": STATE["phase"]}


def first_error(exc):
    if STATE["first_error"] is None:
        STATE["first_error"] = error_record(exc)


def emit(kind, payload, final=False):
    envelope = {"schema": "hepta.english384.recursive-qualification-event.v1",
                "seq": STATE["records"], "kind": kind, "payload": payload}
    raw = json.dumps(envelope, ensure_ascii=True, allow_nan=False,
                     sort_keys=True, separators=(",", ":")).encode("ascii") + b"\n"
    limit = STDOUT_CAP if final else STDOUT_CAP - FOOTER_RESERVE
    need(len(raw) <= RECORD_CAP and STATE["stdout_requested_bytes"] + len(raw) <= limit,
         "bounded stdout record")
    offset = 0
    while offset < len(raw):
        need(STATE["write_calls"] < WRITE_CALL_CAP, "stdout write-call cap")
        request = raw[offset:offset + 16384]
        need(STATE["stdout_requested_bytes"] + len(request) <= limit,
             "stdout requested-byte cap")
        STATE["write_calls"] += 1
        STATE["stdout_requested_bytes"] += len(request)
        count = os.write(1, request)
        need(count > 0, "positive stdout write")
        offset += count
        STATE["stdout_bytes"] += count
    STATE["records"] += 1


def deadline(signum, frame):
    raise QualificationStop("local work deadline or CPU soft limit")


def final_deadline(signum, frame):
    os._exit(124)


def lower_limit(which, wanted_soft, wanted_hard):
    old = resource.getrlimit(which)
    finite = [x for x in old if x >= 0]
    hard = min([wanted_hard] + finite)
    soft = min(wanted_soft, hard)
    resource.setrlimit(which, (soft, hard))
    return {"before": list(old), "after": list(resource.getrlimit(which))}


def denied(*args, **kwargs):
    raise QualificationStop("frozen candidate attempted a forbidden builtin")


def private_import(name, globals=None, locals=None, fromlist=(), level=0):
    if level != 0:
        raise QualificationStop("relative import denied")
    if name in MODULES:
        return MODULES[name]
    if name in STD:
        return STD[name]
    raise QualificationStop("unregistered import: " + name)


def fraction_words(value):
    if isinstance(value, fractions.Fraction):
        return [str(value.numerator), str(value.denominator)]
    if type(value) is int:
        return [str(value), "1"]
    return {"unexpected_type": type(value).__name__}


def call_inputs(kind, frame, isolated):
    a = frame.f_locals
    if kind == "phi":
        return {"P_q32": list(a["P_q32"]), "value": fraction_words(a["value"]),
                "mode": a["mode"], "before_phi_calls": a["work"]["phi_calls"],
                "standalone": isolated}
    if kind == "catalogue":
        return {k: a[k] for k in ("rows", "labels", "task_scores", "feature_q24",
                                  "P_states", "selected", "mode", "source_scope")}
    if kind == "compare":
        keys = ("complete", "first_error", "common_input_pin", "mode",
                "objective", "program", "source_scope", "root")
        return {side: {k: a[side].get(k) for k in keys}
                for side in ("candidate", "baseline")}
    return {"entry": "test_english_pair_recursive.run_fixed_checks"}


def trace(frame, event, arg):
    STATE["trace_events"] += 1
    need(STATE["trace_events"] <= TRACE_CAP, "trace-event cap")
    kind = CODE_KIND.get(frame.f_code)
    if kind is None:
        return None
    frame_id = id(frame)
    if event == "call":
        standalone = kind == "phi" and frame.f_back is not None and (
            frame.f_back.f_code.co_filename == "<frozen:test_english_pair_recursive.py>")
        if kind == "phi":
            STATE["phi_calls_all"] += 1
            if standalone:
                STATE["standalone_phi_calls"] += 1
            ordinal = STATE["standalone_phi_calls"] if standalone else STATE["phi_calls_all"]
        else:
            key = kind + "_calls"
            STATE[key] += 1
            ordinal = STATE[key]
        need(len(ACTIVE) < 8, "bounded selected frame depth")
        record = {"kind": kind, "ordinal": ordinal, "standalone": standalone,
                  "frame": frame, "exception": None}
        ACTIVE[frame_id] = record
        if kind != "phi" or standalone:
            emit("call", {"function": kind, "ordinal": ordinal,
                          "inputs": call_inputs(kind, frame, standalone)})
    else:
        record = ACTIVE.get(frame_id)
        need(record is not None, "selected trace frame")
        if kind == "entry" and type(frame.f_locals.get("out")) is dict:
            STATE["raw_result"] = frame.f_locals["out"]
        if event == "exception":
            observed = error_record(arg[1])
            if record["exception"] is None:
                record["exception"] = observed
            if kind != "phi" or record["standalone"]:
                emit("exception", {"function": kind, "ordinal": record["ordinal"],
                                   "observed_exception": observed,
                                   "handled_status": "determined by later return"})
        elif event == "return":
            failed = record["exception"] is not None and arg is None
            if kind == "phi":
                if record["standalone"]:
                    STATE["standalone_phi_exceptions" if failed else
                          "standalone_phi_returns"] += 1
                    emit("return", {"function": "phi", "ordinal": record["ordinal"],
                         "returned": not failed, "value": None if failed else fraction_words(arg),
                         "first_observed_exception": record["exception"],
                         "after_phi_calls": frame.f_locals["work"]["phi_calls"]})
            else:
                if not failed:
                    STATE[kind + "_returns"] += 1
                payload = {"function": kind, "ordinal": record["ordinal"],
                           "returned": not failed, "result": arg,
                           "first_observed_exception": record["exception"]}
                if failed and type(frame.f_locals.get("out")) is dict:
                    payload["partial_out"] = frame.f_locals["out"]
                emit("return", payload)
            del ACTIVE[frame_id]
    return trace


def verify_structure(raw):
    need(type(raw) is dict, "original raw result dictionary")
    if raw.get("first_error") is not None and STATE["first_error"] is None:
        STATE["first_error"] = {"type": "FrozenCheckFailure", "phase": "qualification",
                                "original": raw["first_error"]}
    need(raw.get("complete") is True and raw.get("passed") is True,
         "original fixed checks did not complete successfully")
    need(raw.get("checks_started") == raw.get("checks_passed") == 37,
         "exact37 original checks")
    need(len(raw.get("cases", [])) == 8 and all(
        c.get("complete") is True for c in raw["cases"]), "exact8 complete cases")
    need(sum(len(c["checks"]) for c in raw["cases"]) == 37 and all(
        check.get("passed") is True for c in raw["cases"] for check in c["checks"]),
        "all original check records")
    calls, comparisons = raw.get("catalogue_calls", []), raw.get("comparisons", [])
    need(len(calls) == 7 and sum(x["complete"] is True for x in calls) == 4 and
         sum(x["complete"] is False and x["first_error"] is not None for x in calls) == 3,
         "exact7 catalogue dispositions")
    need(len(comparisons) == 3 and sum(x["complete"] is True for x in comparisons) == 1 and
         sum(x["complete"] is False and x["first_error"] is not None for x in comparisons) == 2,
         "exact3 comparison dispositions")
    need(raw["operator_work"]["phi_calls"] == 14, "original14 standalone Phi attempts")
    expected = {"entry_calls": 1, "entry_returns": 1,
                "catalogue_calls": 7, "catalogue_returns": 7,
                "compare_calls": 3, "compare_returns": 3, "phi_calls_all": 46,
                "standalone_phi_calls": 14, "standalone_phi_returns": 12,
                "standalone_phi_exceptions": 2}
    need(all(STATE[k] == v for k, v in expected.items()), "actual trace count closure")
    need(not ACTIVE, "no active selected frame after return")
    need(raw["actual_model_calls"] == raw["fits"] == 0, "no models or fits")
    return expected


exit_code = 1
try:
    need(sys.version_info[:3] == (3, 14, 4), "exact admitted Python3.14.4")
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
         "isolated no-site no-pyc startup")
    LIMITS["AS"] = lower_limit(resource.RLIMIT_AS, 201326592, 201326592)
    LIMITS["CPU"] = lower_limit(resource.RLIMIT_CPU, 15, 20)
    LIMITS["CORE"] = lower_limit(resource.RLIMIT_CORE, 0, 0)
    signal.signal(signal.SIGALRM, deadline)
    signal.signal(signal.SIGXCPU, deadline)
    signal.setitimer(signal.ITIMER_REAL, 20.0)
    need(len(sys.argv) == 3 and sys.argv[1].isdigit() and len(sys.argv[2]) == 64,
         "stdin length/hash argv")
    raw_input = sys.stdin.buffer.read(STDIN_CAP + 1)
    need(len(raw_input) <= STDIN_CAP and len(raw_input) == int(sys.argv[1]),
         "whole bounded stdin")
    stdin_hash = hashlib.sha256(raw_input).hexdigest()
    need(stdin_hash == sys.argv[2], "stdin full SHA256")
    config = json.loads(raw_input)
    need(set(config) == {"schema", "parent_index", "parent_freeze",
         "source_publication", "sources", "entry", "mode"}, "exact stdin schema")
    need(config["schema"] == "hepta.english384.recursive-qualification-stdin.v1" and
         config["parent_index"] == "c37cda70ba937db2650c1c99aa56c03a9fcd0212" and
         config["parent_freeze"] == "98f17662a680cac0896ec0e377fc51eb8de5be8f" and
         config["source_publication"] == "0b9a46a2ce36d960d500c8e3a8d6fd1ab1cff93e" and
         config["entry"] == "test_english_pair_recursive.run_fixed_checks" and
         config["mode"] == "qualification-only", "exact frozen qualification")
    need(type(config["sources"]) is list and len(config["sources"]) == 3,
         "three original source members")
    for row, expected in zip(config["sources"], EXPECTED):
        name, module_name, size, digest, blob = expected
        need(set(row) == {"name", "module", "blob_sha", "bytes", "sha256", "text"} and
             (row["name"], row["module"], row["bytes"], row["sha256"], row["blob_sha"]) ==
             (name, module_name, size, digest, blob) and type(row["text"]) is str,
             "original source metadata")
        encoded = row["text"].encode("utf-8")
        need(len(encoded) == size and hashlib.sha256(encoded).hexdigest() == digest,
             "source full byte equality")
        SOURCE_ROWS.append(row)
    emit("admission", {"stdin_bytes": len(raw_input), "stdin_sha256": stdin_hash,
         "sources": [{k: row[k] for k in ("name", "blob_sha", "bytes", "sha256")}
                     for row in SOURCE_ROWS],
         "Python": sys.version, "implementation": sys.implementation.name,
         "executable_reported": sys.executable, "limits": LIMITS,
         "explicit_filesystem_writes": 0, "source_publication": config["source_publication"]})
    STATE["phase"] = "compile"
    compiled = []
    for row in SOURCE_ROWS:
        code = compile(row["text"], "<frozen:" + row["name"] + ">", "exec",
                       dont_inherit=True, optimize=0)
        compiled.append((row, code))
        STATE["compile_names"].append(row["name"])
    emit("compile", {"complete": True, "names": list(STATE["compile_names"]),
                     "compile_only": True, "pyc_written": False})
    STATE["phase"] = "load_definitions"
    private_builtins = dict(vars(builtins))
    for name in ("open", "input", "print", "exec", "eval", "compile", "breakpoint"):
        private_builtins[name] = denied
    private_builtins["__import__"] = private_import
    for row, code in compiled:
        module = types.ModuleType(row["module"])
        module.__file__ = "<frozen:" + row["name"] + ">"
        module.__package__ = ""
        module.__dict__["__builtins__"] = private_builtins
        exec(code, module.__dict__, module.__dict__)
        MODULES[row["module"]] = module
        STATE["loaded_names"].append(row["name"])
    del compiled
    core = MODULES["english_pair_recursive"]
    tests = MODULES["test_english_pair_recursive"]
    CODE_KIND = {core.recursive_catalogue.__code__: "catalogue",
                 core.compare_catalogues.__code__: "compare",
                 core.phi.__code__: "phi", tests.run_fixed_checks.__code__: "entry"}
    need(sys.gettrace() is None, "no prior trace hook")
    emit("loaded", {"names": list(STATE["loaded_names"]), "invocations_started": 0,
                    "candidate_function_bindings_replaced": False,
                    "observer": "stdlib settrace on exact original function code identities"})
    STATE["phase"] = "qualification"
    sys.settrace(trace)
    result = tests.run_fixed_checks()
    sys.settrace(None)
    STATE["raw_result"] = result
    STATE["phase"] = "structure"
    expected_counts = verify_structure(result)
    STATE["phase"] = "source_after"
    for row, expected in zip(SOURCE_ROWS, EXPECTED):
        encoded = row["text"].encode("utf-8")
        need(len(encoded) == expected[2] and hashlib.sha256(encoded).hexdigest() == expected[3],
             "source after full equality")
        STATE["source_checks_after"] += 1
    emit("source_after", {"full_equal": True, "members": STATE["source_checks_after"],
         "pins": [{k: row[k] for k in ("name", "bytes", "sha256")} for row in SOURCE_ROWS]})
    STATE["phase"] = "complete"
    exit_code = 0
except BaseException as exc:
    first_error(exc)
    exit_code = 1


# Only this bounded finalization remains. A hard kill cannot promise an unflushed
# in-memory prefix; Root requires this footer plus original H0 and dual EOF.
sys.settrace(None)
signal.setitimer(signal.ITIMER_REAL, 0.0)
signal.signal(signal.SIGALRM, final_deadline)
signal.signal(signal.SIGXCPU, final_deadline)
signal.setitimer(signal.ITIMER_REAL, 15.0)
try:
    if ACTIVE:
        partial = []
        for record in list(ACTIVE.values()):
            frame = record["frame"]
            partial.append({"function": record["kind"], "ordinal": record["ordinal"],
                "exception": record["exception"], "line": frame.f_lineno,
                "partial_out": frame.f_locals.get("out")})
        emit("interrupted_frames", {"frames": partial}, final=True)
    if STATE["raw_result"] is not None:
        raw_result_bytes = json.dumps(STATE["raw_result"], ensure_ascii=True,
            allow_nan=False, sort_keys=True, separators=(",", ":")).encode("ascii")
        need(len(raw_result_bytes) <= RECORD_CAP, "raw original result cap")
        emit("original_result", {"bytes": len(raw_result_bytes),
             "sha256": hashlib.sha256(raw_result_bytes).hexdigest(),
             "raw": STATE["raw_result"]}, final=True)
    summary = {k: v for k, v in STATE.items() if k != "raw_result"}
    summary["stdout_bytes_before_footer"] = summary.pop("stdout_bytes")
    summary["stdout_requested_bytes_before_footer"] = summary.pop("stdout_requested_bytes")
    summary["qualification_and_preclose_passed"] = (
        exit_code == 0 and STATE["first_error"] is None)
    summary["exit_code_before_stdout_close"] = exit_code
    summary["elapsed_ns"] = str(time.monotonic_ns() - START_NS)
    summary["maxrss_linux_KiB_observed"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    summary["outer_H_terminal_durable_dualEOF_required"] = True
    summary["delivery_confirmed"] = None
    summary["explicit_non_stdio_file_writes"] = 0
    emit("final", summary, final=True)
except BaseException as exc:
    first_error(exc)
    exit_code = 1
    try:
        error_bytes = json.dumps({"schema": "hepta.english384.qualification-tail-error.v1",
            "first_error": STATE["first_error"], "tail_error": error_record(exc)},
            ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("ascii")
        os.write(2, error_bytes[:4095] + b"\n")
    except BaseException:
        pass
try:
    os.close(1)
except BaseException as exc:
    exit_code = 1
    try:
        os.write(2, json.dumps({"stdout_close_failed": error_record(exc)},
                 ensure_ascii=True, separators=(",", ":")).encode("ascii")[:4095] + b"\n")
    except BaseException:
        pass
os._exit(exit_code)
