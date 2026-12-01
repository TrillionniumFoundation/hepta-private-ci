#!/usr/bin/env python3
"""One independently sealed ERROR-only diagnostic; no notebook mutation API."""
from __future__ import annotations
import fcntl
import hashlib
import importlib
import json
import logging
import os
from pathlib import Path
import re
import stat
import sys
import time

SOURCE_NAMES = frozenset(("run_diagnostic.py", "diagnostic_core.py", "error_collect.py"))


def boot_read(path, limit):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > limit:
            raise ValueError("BOOT_FILE_SCOPE")
        raw = os.read(fd, limit + 1)
        after = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        if len(raw) != before.st_size or any(getattr(before, k) != getattr(after, k) for k in fields):
            raise ValueError("BOOT_FILE_CHANGED")
        return raw
    finally:
        os.close(fd)


def boot_pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def safe_error(exc):
    code = getattr(exc, "code", None)
    if code is None and isinstance(exc, ValueError) and len(exc.args) == 1:
        code = exc.args[0]
    if not isinstance(code, str) or re.fullmatch(r"[A-Z0-9_]{1,96}", code) is None:
        code = "ERROR_DIAGNOSTIC_FAILED"
    result = {"code": code, "type": type(exc).__name__}
    status = getattr(exc, "status", None)
    if type(status) is int:
        result["http_status"] = status
    return result



def admit_interpreter(request, C):
    expected = request.get("interpreter")
    C.require(isinstance(expected, dict) and set(expected) == {"executable", "prefix"},
              "INTERPRETER_REQUEST_SCHEMA")
    executable, prefix = str(C.absolute(expected["executable"])), str(C.absolute(expected["prefix"]))
    # Do not resolve: a venv symlink can share the system ELF but not its sys.path.
    C.require(sys.executable == executable and sys.prefix == prefix
              and str(Path(executable).parent.parent) == prefix
              and sys.prefix != sys.base_prefix, "ORIGINAL_FORMAL_INTERPRETER_REQUIRED")
    with open("/proc/self/exe", "rb") as stream:
        before = os.fstat(stream.fileno())
        C.require(stat.S_ISREG(before.st_mode) and before.st_size <= 64 << 20,
                  "RUNNING_INTERPRETER_BINARY_BOUND")
        raw = stream.read((64 << 20) + 1)
        after = os.fstat(stream.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    C.require(raw.startswith(b"\x7fELF") and len(raw) == before.st_size
              and all(getattr(before, k) == getattr(after, k) for k in fields),
              "RUNNING_INTERPRETER_BINARY_CHANGED")
    return {"executable": sys.executable, "prefix": sys.prefix,
            "base_prefix": sys.base_prefix, "version": sys.version,
            "running_binary_pin": C.pin(raw), "admitted": True,
            "scope": "exact formal invocation spelling and venv prefix; observed executable pin, not entire SDK closure"}

def main():
    started_cpu, started_wall = time.process_time(), time.monotonic()
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    if not sys.dont_write_bytecode or len(sys.argv) != 5:
        raise ValueError("REQUIRE_B_AND_FOUR_ARGUMENTS")
    protocol_path, protocol_sha, request_path, request_sha = sys.argv[1:]
    if not all(re.fullmatch(r"[0-9a-f]{64}", x) for x in (protocol_sha, request_sha)):
        raise ValueError("FULL_SHA_REQUIRED")
    root = Path(__file__).resolve().parent
    raw_protocol = boot_read(protocol_path, 65536)
    if boot_pin(raw_protocol)["sha256"] != protocol_sha:
        raise ValueError("PROTOCOL_SHA")
    protocol = json.loads(raw_protocol)
    if (protocol.get("schema") != "hepta-error-only-diagnostic-protocol-v2"
            or protocol.get("status") != "FROZEN_FOR_ONE_ERROR_DIAGNOSTIC"
            or protocol.get("private_request_sha256") != request_sha):
        raise ValueError("DRAFT_OR_UNBOUND_REQUEST_NOT_EXECUTABLE")
    if set(protocol.get("source_files", {})) != SOURCE_NAMES:
        raise ValueError("SOURCE_SET")
    for name in sorted(SOURCE_NAMES):
        if boot_pin(boot_read(root / name, 131072)) != protocol["source_files"][name]:
            raise ValueError("SOURCE_WHOLE_PIN")
    if any(name in sys.modules for name in ("diagnostic_core", "error_collect")):
        raise ValueError("PRELOADED_DIAGNOSTIC_MODULE")
    sys.path.insert(0, str(root))
    C = importlib.import_module("diagnostic_core")
    K = importlib.import_module("error_collect")
    if any(Path(m.__file__).resolve() != root / (n + ".py")
           for n, m in (("diagnostic_core", C), ("error_collect", K))):
        raise ValueError("DIAGNOSTIC_MODULE_ORIGIN")
    C.require(protocol.get("retention_bytes") == C.LIMIT
              and protocol.get("output_file_limit") == 32
              and protocol.get("read_rpc_limits") == {"get": 1, "status": 1, "files": 1, "output": 1}
              and protocol.get("auth_rpc_limits") == {"refresh": 1, "introspect": 1}
              and protocol.get("original_protocol") == C.OLD_PROTOCOL
              and protocol.get("original_account") == C.OLD_ACCOUNT
              and protocol.get("original_log_account") == C.LOG_ACCOUNT
              and protocol.get("original_log_provider") == C.LOG_PROVIDER
              and protocol.get("execution_manifest") == C.MANIFEST
              and protocol.get("manifest_name") == C.MANIFEST_NAME,
              "PROTOCOL_SCOPE_OR_BUDGET")
    request_raw = C.read_regular(C.absolute(request_path), 65536)
    C.require(C.pin(request_raw)["sha256"] == request_sha, "REQUEST_SHA")
    request = json.loads(request_raw)
    interpreter = admit_interpreter(request, C)  # Before any original adapter/account import.
    original_root = C.absolute(request["original_entry_root"]).resolve()
    E, old_protocol, original, modules = C.import_original(original_root)
    account, reqdir, record, priors_raw, payload_ack = C.admit_request(
        request, E, old_protocol, original, modules)
    output = C.absolute(request["output"])
    resolved = output.resolve(strict=False)
    # Output must not share a directory tree with any old source, ledger,
    # credential/config directory, or the new execution source.
    protected = [root, original_root, C.absolute(account["batch_state_dir"]),
                 original.CONFIG.parent, Path(original.__file__).parent,
                 C.absolute(account["credentials_file"]).parent]
    for path in protected:
        path = path.resolve()
        C.require(resolved != path and resolved not in path.parents and path not in resolved.parents,
                  "OUTPUT_OVERLAPS_PROTECTED_TREE")
    for item in request["prior_files"].values():
        old = C.absolute(item["path"]).resolve()
        C.require(old != resolved and resolved not in old.parents, "OUTPUT_CONTAINS_PRIOR_INPUT")
    C.require(output.parent.is_dir() and not output.is_symlink(), "OUTPUT_PARENT_REQUIRED")
    output.mkdir(mode=0o700)  # Exclusive once claim; never resume or replace.
    parentfd = os.open(output.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(parentfd)
    finally:
        os.close(parentfd)
    evidence = C.Evidence(output, protocol_sha, request_sha, started_cpu, started_wall)
    evidence.interpreter_admitted = True
    lockfd = None
    complete = False
    error = None
    sources = [(original_root / "PROTOCOL.json", C.OLD_PROTOCOL),
               (Path(original.__file__), C.OLD_ACCOUNT),
               (original_root / "payload.py", old_protocol["payload"])]
    sources += [(original_root / n, p) for n, p in old_protocol["source_files"].items()]
    sources += [(root / n, p) for n, p in protocol["source_files"].items()]

    def unchanged():
        equal = all(C.pin(C.read_regular(path, 2 << 20)) == wanted for path, wanted in sources)
        for name in sorted(C.PRIOR_KEYS):
            equal = (C.read_bound(request["prior_files"][name]) == priors_raw[name]) and equal
        return equal

    try:
        evidence.write("INTERPRETER.private.json", C.encoded(interpreter))
        evidence.write("PROTOCOL.original.json", raw_protocol)
        evidence.write("REQUEST.private.json", request_raw)
        # The selected configuration and credentials are not copied. Only the
        # configuration's authenticated whole pin is retained in REQUEST.
        for name in sorted(C.PRIOR_KEYS - {"config"}):
            evidence.write("priors/" + name + ".original", priors_raw[name])
        evidence.write("ORIGINAL_PAYLOAD_ACK.private.json", C.encoded(payload_ack))
        lockfd = os.open(reqdir / ".lock", os.O_RDONLY | os.O_NOFOLLOW)
        info = os.fstat(lockfd)
        C.require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                  and info.st_nlink == 1, "EXISTING_LEDGER_LOCK_SCOPE")
        fcntl.flock(lockfd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        C.require(unchanged(), "ORIGINAL_INPUT_CHANGED_BEFORE_NETWORK")
        evidence.event("offline_admission_complete", whole_original_inputs=7,
                       old_journal_created_or_written=False,
                       original_source_sha256=record["intent"]["source_sha256"])
        K.collect(account, original, modules, record, payload_ack, evidence)
        complete = True
    except BaseException as exc:
        error = safe_error(exc)
    finally:
        try:
            evidence.prior_unchanged = unchanged()
            if evidence.prior_unchanged is not True:
                complete, error = False, {"code": "ORIGINAL_INPUT_CHANGED_AFTER_READS", "type": "Refusal"}
        except BaseException as exc:
            evidence.prior_unchanged = None
            complete, error = False, {"code": "ORIGINAL_AFTER_CHECK_UNKNOWN",
                                       "type": type(exc).__name__, "prior_error": error}
        if lockfd is not None:
            fcntl.flock(lockfd, fcntl.LOCK_UN)
            os.close(lockfd)
    summary = evidence.finish(complete, error)
    print(json.dumps(summary, sort_keys=True, allow_nan=False), flush=True)
    return 0 if complete else 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except BaseException as exc:
        print(json.dumps({"schema": "hepta-error-diagnostic-entry-refusal-v1",
                          "status": "DIAGNOSTIC_INCOMPLETE", "error": safe_error(exc),
                          "no_automatic_retry": True}, sort_keys=True), flush=True)
        raise SystemExit(2)
