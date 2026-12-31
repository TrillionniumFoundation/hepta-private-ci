"""Local process provenance only. No NDU or other mathematical evaluation."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import shlex
import sys

KEY = "ndu-four-coordinate-control-gradient-local-29c21622-v1r1"


def need(ok, message):
    if ok is not True:
        raise ValueError(message)


def same(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return type(a) in (str, int, float, bool, type(None)) and a == b


def parse_metadata(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(type(key) is str and key not in out, "Unique actual tool JSON keys")
            out[key] = value
        return out
    def floating(text):
        value = float(text)
        need(math.isfinite(value), "Finite tool wall-time metadata")
        return value
    def reject(_):
        raise ValueError("Nonfinite metadata constant")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                      parse_float=floating, parse_constant=reject)


def proc_text(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        raw = os.read(fd, cap + 1)
        need(0 < len(raw) <= cap and os.read(fd, 1) == b"", "Complete bounded proc original")
        return raw.decode("ascii")
    finally:
        os.close(fd)


def stat_identity(text):
    need(type(text) is str and 0 < len(text) <= 65536 and text.endswith("\n"),
         "Complete proc stat text")
    left, right = text.find("("), text.rfind(")")
    need(0 < left < right, "Proc comm enclosed; last right parenthesis")
    pid_text = text[:left].strip()
    need(re.fullmatch(r"[1-9][0-9]*", pid_text) is not None, "Strict proc pid")
    fields = text[right + 1:].split()
    need(len(fields) >= 20 and re.fullmatch(r"0|[1-9][0-9]*", fields[19]) is not None,
         "Original field22 start_ticks, not a comm/space split")
    return int(pid_text), int(fields[19])


def capture_self():
    stat_raw = proc_text("/proc/self/stat", 65536)
    boot_raw = proc_text("/proc/sys/kernel/random/boot_id", 128)
    pid, start = stat_identity(stat_raw)
    boot = boot_raw.strip()
    namespace = os.readlink("/proc/self/ns/pid")
    need(pid == os.getpid() and re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", boot) is not None and
         re.fullmatch(r"pid:\[[0-9]+\]", namespace) is not None, "Actual self kernel identity")
    identity = {"hostname": os.uname().nodename, "boot_id": boot, "pid": pid,
                "start_ticks": start, "pid_namespace": namespace}
    return {"schema": "ndu.q4.root-local.capture.v1", "identity": identity,
            "proc_stat_original": stat_raw, "boot_id_original": boot_raw,
            "argv": list(sys.argv), "cwd": os.getcwd(), "interpreter": sys.executable,
            "python_version": sys.version,
            "flags": {k: int(getattr(sys.flags, k)) for k in
                      ("ignore_environment", "no_user_site", "no_site", "dont_write_bytecode")},
            "resources": {"cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
                          "as": list(resource.getrlimit(resource.RLIMIT_AS)),
                          "fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                          "nofile": list(resource.getrlimit(resource.RLIMIT_NOFILE)),
                          "affinity": sorted(os.sched_getaffinity(0)),
                          "nice": os.getpriority(os.PRIO_PROCESS, 0)}}


def verify_capture(record):
    need(type(record) is dict and set(record) == {"schema", "identity", "proc_stat_original",
         "boot_id_original", "argv", "cwd", "interpreter", "python_version", "flags", "resources"} and
         record["schema"] == "ndu.q4.root-local.capture.v1", "Full local capture schema")
    identity = record["identity"]
    need(type(identity) is dict and set(identity) == {"hostname", "boot_id", "pid", "start_ticks", "pid_namespace"},
         "Full identity fields")
    need(type(identity["pid"]) is int and identity["pid"] > 0 and
         type(identity["start_ticks"]) is int and identity["start_ticks"] >= 0,
         "Strict pid/start integers, never bool")
    pid, start = stat_identity(record["proc_stat_original"])
    need(pid == identity["pid"] and start == identity["start_ticks"] and
         type(identity["hostname"]) is str and 1 <= len(identity["hostname"]) <= 255 and
         type(record["boot_id_original"]) is str and record["boot_id_original"].endswith("\n") and
         record["boot_id_original"].strip() == identity["boot_id"] and
         re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", identity["boot_id"]) is not None and
         re.fullmatch(r"pid:\[[0-9]+\]", identity["pid_namespace"]) is not None, "Retained raw identity join")
    need(type(record["argv"]) is list and all(type(x) is str for x in record["argv"]) and
         type(record["interpreter"]) is str and Path(record["interpreter"]).is_absolute() and
         type(record["python_version"]) is str and record["cwd"] == "/", "Actual argv/cwd/interpreter")
    need(same(record["flags"], {k: 1 for k in
         ("ignore_environment", "no_user_site", "no_site", "dont_write_bytecode")}), "Required isolated-environment flags")
    r = record["resources"]
    need(type(r) is dict and set(r) == {"cpu", "as", "fsize", "nofile", "affinity", "nice"} and
         same(r["cpu"], [90, 120]) and same(r["as"], [805306368, 805306368]) and
         same(r["fsize"], [41943040, 41943040]) and same(r["nofile"], [64, 64]) and
         type(r["affinity"]) is list and len(r["affinity"]) == 1 and
         type(r["affinity"][0]) is int and r["affinity"][0] >= 0 and
         type(r["nice"]) is int and 15 <= r["nice"] <= 19, "Actual self-observed hard resource limits")
    return identity


def expected_shell(argv, stdout_path, stderr_path):
    need(type(argv) is list and len(argv) >= 1 and all(type(x) is str for x in argv),
         "Complete original child argv")
    for path in (stdout_path, stderr_path):
        need(type(path) is str and Path(path).is_absolute(), "External raw log path")
    need(stdout_path != stderr_path, "Separate stdout/stderr originals")
    return ("set -o pipefail\ntimeout --signal=TERM --kill-after=5s 210s " +
            shlex.join(["python3", "-E", "-s", "-S", "-B", "-u"] + argv) +
            " 2> " + shlex.quote(stderr_path) + " | tee " + shlex.quote(stdout_path))


def verify_external(observation, request, before, after, stdout_raw, stderr_raw, read_file, emit):
    """Join root-owned exec originals; self PID identity is not scheduler attestation."""
    identity = verify_capture(before)
    need(same(identity, verify_capture(after)) and
         same(identity, observation["local_identity"]) and same(identity, request["local_identity"]),
         "Same process lifetime and raw identity")
    for field in ("argv", "cwd", "interpreter", "python_version", "flags", "resources"):
        need(same(before[field], after[field]), "Stable local invocation and resource observations")
    need(same(request["argv"], before["argv"]) and request["cwd"] == before["cwd"] and
         request["interpreter"] == before["interpreter"], "REQUEST is the actual invocation")
    need(observation["execution_id"] == "local:" + identity["boot_id"] + ":" +
         str(identity["pid"]) + ":" + str(identity["start_ticks"]), "Exact local execution identity")
    argv = before["argv"]
    need(same(argv, [str(Path(request["source"]) / "RUN_Q4.py"), "--out", request["output"],
         "--source-sha", request["source_manifest_sha256"], "--review", request["root_review"],
         "--review-sha", request["root_review_sha256"]]), "Complete fixed producer argv")
    for role in ("stdout", "stderr"):
        path = Path(observation[role]["path"])
        need(path.is_absolute() and str(path) == str(path.resolve()) and
             Path(request["output"]) not in path.parents and Path(request["source"]) not in path.parents,
             "External logs outside output and source")
    command = expected_shell(argv, observation["stdout"]["path"], observation["stderr"]["path"])
    trace = observation["exec_originals"]
    need(type(trace) is list and 1 <= len(trace) <= 24, "Bounded full exec and polling trace")
    output, session, finished, records = [], None, False, []
    for number, entry in enumerate(trace):
        need(not finished and type(entry) is dict and set(entry) == {"kind", "request", "response"},
             "No extra operation after the terminal result")
        decoded = {}
        for role in ("request", "response"):
            locator = entry[role]
            need(type(locator) is dict and set(locator) == {"path", "pin"}, "Original tool locator")
            raw, _ = read_file(locator["path"], (65536 if role == "request" else 1 << 20))
            need(same({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}, locator["pin"]),
                 "Complete original tool bytes")
            decoded[role] = parse_metadata(raw)
            emit("EXEC" + str(number).zfill(2) + "_" + role.upper() + ".original.json", raw)
        sent, returned = decoded["request"], decoded["response"]
        need(type(sent) is dict and type(returned) is dict, "Actual structured tool objects")
        if number == 0:
            need(entry["kind"] == "exec_command" and
                 set(sent) <= {"cmd", "workdir", "shell", "login", "tty", "yield_time_ms",
                               "max_output_tokens", "sandbox_permissions"} and
                 sent.get("cmd") == command and sent.get("workdir") == "/" and
                 sent.get("shell") == "/bin/bash" and sent.get("login") is False and
                 sent.get("tty", False) is False and
                 sent.get("sandbox_permissions", "use_default") == "use_default",
                 "Exact pipefail/timeout/tee launch")
        else:
            need(entry["kind"] == "write_stdin" and
                 set(sent) <= {"session_id", "chars", "yield_time_ms", "max_output_tokens"} and
                 type(sent.get("session_id")) is int and sent["session_id"] == session and
                 sent.get("chars", "") == "", "Read-only same-session polling")
        for field in ("yield_time_ms", "max_output_tokens"):
            if field in sent:
                need(type(sent[field]) is int and 1 <= sent[field] <= 300000, "Bounded tool option")
        need(set(returned) <= {"chunk_id", "exit_code", "original_token_count", "output",
                              "session_id", "wall_time_seconds"} and
             type(returned.get("output")) is str and "wall_time_seconds" in returned and
             type(returned["wall_time_seconds"]) in (int, float) and
             math.isfinite(returned["wall_time_seconds"]) and returned["wall_time_seconds"] >= 0,
             "Actual return and finite metadata wall-time")
        if "chunk_id" in returned:
            need(type(returned["chunk_id"]) is str, "Original chunk id")
        if "original_token_count" in returned:
            need(type(returned["original_token_count"]) is int and returned["original_token_count"] >= 0,
                 "Original token metadata")
        output.append(returned["output"].encode("utf-8"))
        need(sum(len(x) for x in output) <= (1 << 20), "Complete bounded stdout")
        if returned.get("exit_code") is not None:
            need(type(returned["exit_code"]) is int and returned["exit_code"] == 0 and
                 number == len(trace) - 1, "Unique successful terminal")
            finished = True
            if "session_id" in returned:
                need(returned["session_id"] is None or
                     (type(returned["session_id"]) is int and returned["session_id"] == session),
                     "Terminal session identity")
        else:
            actual = returned.get("session_id")
            need(type(actual) is int and actual > 0 and (session is None or session == actual),
                 "Actual continuing session identity")
            session = actual
        records.append({"ordinal": number, "kind": entry["kind"],
                        "request": entry["request"]["pin"], "response": entry["response"]["pin"]})
    need(finished and b"".join(output) == stdout_raw and stderr_raw == b"",
         "All tool chunks equal full tee stdout; complete empty stderr")
    return {"schema": "ndu.q4.root-local.external-join.v1", "records": records,
            "local_identity": identity, "terminal_exit_code": 0,
            "stdout_bytes": len(stdout_raw), "stderr_bytes": len(stderr_raw),
            "identity_scope": "Reviewed producer self-observation bound through external originals, not independent scheduler attestation"}
