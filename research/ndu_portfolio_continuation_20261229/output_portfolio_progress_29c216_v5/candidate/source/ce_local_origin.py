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

KEY = "ndu-q4-candidate-enclosure-improvement-local-29c21622-v1r1"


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
    return {"schema": "ndu.q4.candidate-root-local.capture.v1", "identity": identity,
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
         record["schema"] == "ndu.q4.candidate-root-local.capture.v1", "Full local capture schema")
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

