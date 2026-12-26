"""Fixed real-origin source loader and one catalog-worker invocation."""
# Preload the complete stdlib closure before the read audit. These imports do
# not import target algorithms, values, accounts, SDKs or numerical libraries.
import ast
import collections
import copy
import dataclasses
import dis
from fractions import Fraction
import gzip
import hashlib
import inspect
import io
import json
import linecache
import math
import os
from pathlib import Path
import re
import resource
import stat
import struct
import sys
import time
import types
import typing
import zipfile


def need(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode() + b"\n"


def read_pin(pin):
    path = Path(pin["path"])
    need(path.is_absolute() and not path.is_symlink(), "pinned regular source/input")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
             before.st_size == pin["bytes"], "single-link fixed input")
        raw = stream.read(pin["bytes"] + 1)
        after = os.fstat(stream.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(all(getattr(before, k) == getattr(after, k) for k in fields), "unchanged read")
    need(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"],
         "complete source/input pin")
    return raw


def save_new(path, value):
    raw = canonical(value)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as output:
        output.write(raw)
        output.flush()
        os.fsync(output.fileno())
    need(Path(path).read_bytes() == raw, "entry receipt complete readback")


def load_module(name, origin, raw):
    need(name not in sys.modules, "fresh fixed source-module name")
    module = types.ModuleType(name)
    module.__file__ = origin
    module.__package__ = ""
    module.__loader__ = None
    module.__spec__ = None
    sys.modules[name] = module
    try:
        code = compile(raw, origin, "exec", dont_inherit=True, optimize=0)
        exec(code, module.__dict__)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def main():
    need(len(sys.argv) == 4, "entry protocol path, whole SHA and receipt path")
    protocol_path, protocol_sha, entry_record = sys.argv[1:]
    protocol_raw = Path(protocol_path).read_bytes()
    need(hashlib.sha256(protocol_raw).hexdigest() == protocol_sha, "frozen protocol bytes")
    protocol = json.loads(protocol_raw)
    need(protocol["schema"] == "hepta.saved-policy-catalog.exact-dag-qualification.v2",
         "fixed scientific protocol")
    need(entry_record == protocol["execution"]["entry_record"], "frozen entry receipt")
    record = {"schema": "hepta.saved-policy-catalog.entry-receipt.v1",
              "scientific_key": protocol["scientific_key"], "protocol_sha256": protocol_sha,
              "pid": os.getpid(), "worker_started": False, "worker_completed": False,
              "ending_guards_passed": False, "profile_before": None, "profile_after": None,
              "error": None}
    audit = None
    exit_code = 1
    try:
        sources = protocol["sources"]
        source_bytes = {row["module"]: read_pin(row) for row in sources}
        need(tuple(row["module"] for row in sources) == (
            "runtime_guard", "catalog_contracts", "frozen_value_core", "value_io",
            "fixed_law_envelope_core", "catalog_domain", "catalog_qualification",
            "bellman_safe_actions", "catalog_worker"), "frozen complete module order")
        guard_pin = sources[0]
        guard = load_module("runtime_guard", guard_pin["path"], source_bytes["runtime_guard"])
        record["profile_before"] = guard.profile(protocol["expected_child_profile"])
        read_pin(protocol["interpreter"])
        raw_inputs = {name: read_pin(pin) for name, pin in protocol["inputs"].items()}
        read_files = [protocol_path, str(Path(__file__)), protocol["interpreter"]["path"]]
        read_files.extend(row["path"] for row in sources)
        read_files.extend(pin["path"] for pin in protocol["inputs"].values())
        audit = guard.Audit(read_files, protocol["execution"]["scientific_output"], entry_record)
        audit.install()
        modules = {}
        for row in sources[1:]:
            modules[row["module"]] = load_module(row["module"], row["path"],
                                                  source_bytes[row["module"]])
        record["worker_started"] = True
        result = modules["catalog_worker"].run(raw_inputs, protocol,
                                               protocol["execution"]["scientific_output"])
        record["worker_completed"] = True
        record["worker_status"] = result["status"]
        record["worker_passed"] = result["worker_passed"]
        for row in sources:
            need(guard.read_pin(row) == source_bytes[row["module"]], "ending source bytes")
        for name, pin in protocol["inputs"].items():
            need(guard.read_pin(pin) == raw_inputs[name], "ending original input bytes")
        guard.read_pin(protocol["interpreter"])
        need(Path(protocol_path).read_bytes() == protocol_raw, "ending protocol bytes")
        record["profile_after"] = guard.profile(protocol["expected_child_profile"])
        need(not audit.denials, "no rejected operation hidden by source fallback")
        record["ending_guards_passed"] = True
        exit_code = 0 if result["worker_passed"] else 1
    except BaseException as error:
        record["error"] = type(error).__name__ + ": " + str(error)
    finally:
        if audit is not None:
            record["audit"] = audit.snapshot()
        record["exit_code"] = exit_code
        record["child_process_cpu_snapshot_seconds"] = time.process_time()
        record["cpu_snapshot_is_not_parent_rusage"] = True
        save_new(entry_record, record)
        print(json.dumps({"scientific_key": protocol["scientific_key"],
                          "entry_exit_code": exit_code,
                          "worker_started": record["worker_started"],
                          "ending_guards_passed": record["ending_guards_passed"],
                          "error": record["error"]}, sort_keys=True), flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
