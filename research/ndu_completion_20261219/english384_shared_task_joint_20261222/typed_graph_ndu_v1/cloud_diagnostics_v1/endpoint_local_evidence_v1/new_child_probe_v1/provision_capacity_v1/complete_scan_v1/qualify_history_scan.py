"""Fixed source-only qualification for provision_history_scan.py.

Uses only newly created synthetic private files. It does not import a provider,
manager, credential module, or contact the cloud. Do not run without Root's
separate frozen execution request.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import time
from unittest.mock import patch

HELPER_SHA256 = "a17965b5c811e082a67b0adfbf0bdc7e3d9c95a9e497cd044e37e7d6441db973"
WORK_NS = 40_000_000_000


class Failure(Exception):
    def __init__(self, code):
        self.code = code


class FixtureJournal:
    def __init__(self, path):
        self.provision = path
    def path(self, key):
        if (not isinstance(key, str) or not 1 <= len(key) <= 64
                or not key[0].isalnum()
                or any(not (c.isascii() and (c.isalnum() or c in "_.-")) for c in key)):
            raise Failure("INVALID_REQUEST_KEY")
        return self.provision / (hashlib.sha256(key.encode()).hexdigest() + ".json")


def opener(path):
    p = Path(path)
    return os.open(p.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW), p.name


def put(journal, key, **extra):
    value = {"schema": 1, "key": key, "endpoint": "other-endpoint", "phase": "released"}
    value.update(extra)
    path = journal.path(key)
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
    with open(path, "xb") as stream:
        os.chmod(path, 0o600)
        stream.write(raw)
    return path


def run(module, scratch):
    started = time.monotonic_ns()
    records = []
    fixtures = 0
    def fresh(label):
        nonlocal fixtures
        fixtures += 1
        p = scratch / ("%02d_" % fixtures + label)
        p.mkdir(mode=0o700)
        return FixtureJournal(p)
    def scan(j):
        return module.scan_kernel_unknown_locked(j, "current", "selected-endpoint",
                    open_status_parent=opener, failure_type=Failure)
    def check(name, body):
        if time.monotonic_ns() - started >= WORK_NS:
            raise Failure("QUALIFICATION_DEADLINE")
        t = time.monotonic_ns()
        try:
            detail = body()
            records.append({"name": name, "passed": True, "detail": detail,
                            "elapsed_ns": time.monotonic_ns() - t})
        except BaseException as exc:
            records.append({"name": name, "passed": False,
                            "error_type": type(exc).__name__,
                            "error_code": getattr(exc, "code", None),
                            "elapsed_ns": time.monotonic_ns() - t})
            raise
    def expect_failure(j, expected):
        try:
            scan(j)
        except Failure as exc:
            assert exc.code == expected, (exc.code, expected)
            return {"expected_error": expected}
        raise AssertionError("expected failure did not occur")

    def empty():
        r = scan(fresh("empty"))
        assert r["complete"] and r["records"] == 0 and not r["blocked"] and r["read_bytes"] == 0
        return r
    def boundary():
        j = fresh("count1024")
        for i in range(1024): put(j, "key%04d" % i)
        r = scan(j)
        assert r["records"] == 1024 and len(r["pages"]) == 4 and not r["blocked"]
        return r
    def beyond_page(blocked):
        j = fresh("count1033_" + str(int(blocked)))
        for i in range(1033): put(j, "key%04d" % i)
        if blocked:
            last = sorted(j.provision.glob("*.json"))[-1]
            value = json.loads(last.read_bytes())
            value.update(endpoint="selected-endpoint", phase="kernel_unknown")
            last.write_text(json.dumps(value), encoding="utf-8")
        r = scan(j)
        assert r["records"] == 1033 and len(r["pages"]) == 5
        assert r["blocked"] is blocked and r["conflict_count"] == int(blocked)
        return r
    def predicate():
        j = fresh("predicate")
        put(j, "current", endpoint="selected-endpoint", phase="kernel_unknown")
        put(j, "unknown_other_endpoint", phase="kernel_unknown")
        put(j, "same_released", endpoint="selected-endpoint", phase="released")
        put(j, "same_release_unknown", endpoint="selected-endpoint", phase="release_unknown")
        r = scan(j)
        assert r["complete"] and not r["blocked"]
        put(j, "actual_conflict", endpoint="selected-endpoint", phase="kernel_unknown")
        r = scan(j)
        assert r["complete"] and r["conflict_count"] == 1
        return r

    def schema_bad():
        j = fresh("schema")
        put(j, "bad", schema=2)
        return expect_failure(j, "PROVISIONING_JOURNAL_INVALID")
    def key_path_bad():
        j = fresh("key_path")
        path = put(j, "original")
        value = json.loads(path.read_bytes())
        value["key"] = "different"
        path.write_text(json.dumps(value), encoding="utf-8")
        return expect_failure(j, "PROVISIONING_JOURNAL_INVALID")
    def mode_bad():
        j = fresh("mode")
        os.chmod(put(j, "bad"), 0o644)
        return expect_failure(j, "STATE_FILE_NOT_PRIVATE")
    def hardlink_bad():
        j = fresh("hardlink")
        path = put(j, "bad")
        os.link(path, j.provision / "second-link")
        return expect_failure(j, "STATE_FILE_NOT_PRIVATE")
    def symlink_bad():
        j = fresh("symlink")
        target = put(j, "target")
        os.symlink(target.name, j.provision / "symlink.json")
        return expect_failure(j, "STATE_FILE_NOT_PRIVATE")
    def record_cap():
        j = fresh("record_cap")
        path = put(j, "large")
        with open(path, "r+b") as f: f.truncate(module.MAX_RECORD_BYTES + 1)
        return expect_failure(j, "STATE_TOO_LARGE")
    def byte_cap():
        j = fresh("byte_cap")
        for i in range(5): put(j, "large%d" % i, padding="x" * 900000)
        return expect_failure(j, "PROVISIONING_HISTORY_BYTE_LIMIT")
    def entry_cap():
        j = fresh("entry_cap")
        for i in range(module.MAX_ENTRIES + 1): put(j, "key%04d" % i)
        return expect_failure(j, "PROVISIONING_HISTORY_ENTRY_LIMIT")
    def deadline():
        j = fresh("deadline")
        with patch.object(module.time, "monotonic_ns", side_effect=[0, module.WORK_NS]):
            return expect_failure(j, "PROVISIONING_HISTORY_SCAN_DEADLINE")
    def changed(namespace):
        j = fresh("changed_" + str(int(namespace)))
        path = put(j, "before")
        original_read = module.os.read
        did_change = False
        def read_and_change(fd, count):
            nonlocal did_change
            raw = original_read(fd, count)
            if not did_change:
                did_change = True
                if namespace:
                    put(j, "added")
                else:
                    with open(path, "ab") as f: f.write(b" ")
            return raw
        with patch.object(module.os, "read", side_effect=read_and_change):
            return expect_failure(j, "PROVISIONING_HISTORY_CHANGED")
    def directory_identity():
        j = fresh("named_directory")
        other = fresh("other_directory")
        def wrong_opener(path):
            return os.open(other.provision, os.O_RDONLY | os.O_DIRECTORY), Path(path).name
        try:
            module.scan_kernel_unknown_locked(j, "current", "selected-endpoint",
                    open_status_parent=wrong_opener, failure_type=Failure)
        except Failure as exc:
            assert exc.code == "PROVISIONING_HISTORY_DIRECTORY_UNSAFE"
            return {"expected_error": exc.code}
        raise AssertionError("directory substitution accepted")

    cases = [
        ("empty_complete", empty), ("legacy_count_1024", boundary),
        ("complete_count_1033", lambda: beyond_page(False)),
        ("conflict_beyond_original_1024", lambda: beyond_page(True)),
        ("exact_original_conflict_predicate", predicate),
        ("schema_rejected", schema_bad), ("key_path_rejected", key_path_bad),
        ("private_mode_required", mode_bad), ("single_link_required", hardlink_bad),
        ("symlink_rejected", symlink_bad), ("original_record_cap", record_cap),
        ("aggregate_byte_cap", byte_cap), ("namespace_entry_cap", entry_cap),
        ("work_deadline", deadline), ("record_change_detected", lambda: changed(False)),
        ("namespace_change_detected", lambda: changed(True)),
        ("named_directory_identity", directory_identity),
    ]
    first_error = None
    try:
        for name, body in cases: check(name, body)
    except BaseException as exc:
        first_error = {"type": type(exc).__name__, "code": getattr(exc, "code", None)}
    return {
        "schema": "hepta.colab.history-scan-offline-qualification.v1",
        "passed": first_error is None and len(records) == 17
                  and all(r["passed"] for r in records),
        "cases_expected": 17, "cases_recorded": len(records),
        "cases": records, "first_error": first_error,
        "elapsed_ns": time.monotonic_ns() - started,
        "fixture_directories": fixtures,
        "scope": "new synthetic files only; not provider or bind qualification",
        "cloud_calls": 0, "credential_reads": 0,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--helper", required=True, type=Path)
    parser.add_argument("--scratch", required=True, type=Path)
    parser.add_argument("--result", required=True, type=Path)
    args = parser.parse_args()
    if not __debug__:
        raise Failure("ASSERTIONS_DISABLED")
    os.umask(0o077)
    helper_raw = args.helper.read_bytes()
    if hashlib.sha256(helper_raw).hexdigest() != HELPER_SHA256:
        raise Failure("HELPER_SOURCE_PIN")
    args.scratch.mkdir(mode=0o700, exist_ok=False)
    spec = importlib.util.spec_from_file_location("frozen_history_scan", args.helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = run(module, args.scratch)
    if args.helper.read_bytes() != helper_raw:
        result["passed"] = False
        result["first_error"] = {"type": "SourceChanged", "code": "HELPER_SOURCE_CHANGED"}
    raw = (json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n").encode()
    if len(raw) > 32768:
        raise Failure("RESULT_OUTPUT_CAP")
    with open(args.result, "xb") as stream:
        stream.write(raw)
    print(json.dumps({"passed": result["passed"], "cases": result["cases_recorded"],
                      "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
