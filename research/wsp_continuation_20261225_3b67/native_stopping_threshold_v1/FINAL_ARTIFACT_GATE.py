#!/usr/bin/env python3
"""Read-only final directory gate; no HIA, oracle, numeric or model imports.

A reviewer pins the original H start request and authoritative completed status.
This program checks those exact bytes; it does not authenticate a copied status
independently of the reviewer/connector that supplied its pin.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

LIMIT = 32 * 1024 * 1024
FILE_LIMIT = 8 * 1024 * 1024
MAX_ENTRIES = 4096
SCHEMA = "hepta.stopping-threshold.final-artifact-gate-request.v1"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def identity(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def absolute(path):
    p = Path(path)
    need(p.is_absolute() and str(p) == path and p.resolve(strict=True) == p,
         "ordinary absolute path with no symlink components")
    return p


def pinned(path, expected):
    p = absolute(path)
    before = p.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
         before.st_size <= FILE_LIMIT, "bounded single-link regular input")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        need(identity(os.fstat(fd)) == identity(before), "input changed before open")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(FILE_LIMIT + 1)
        need(len(raw) <= FILE_LIMIT and identity(os.fstat(fd)) == identity(before),
             "input changed while read")
    finally:
        os.close(fd)
    need(identity(p.lstat()) == identity(before) and pin(raw) == expected,
         "input identity differs")
    return raw


def safe_relative(name):
    p = Path(name)
    need(type(name) is str and len(name.encode()) <= 1024 and not p.is_absolute()
         and p.parts and all(part not in ("", ".", "..") for part in p.parts)
         and str(p) == name, "ordinary relative member")
    return p


def snapshot(root, limit=LIMIT):
    """Complete stable read of a small ordinary directory; no mutation.

    The parameter exists for tiny boundary fixtures. The production entry calls
    this helper with the constant LIMIT and accepts no request limit override.
    """
    root = absolute(str(root))
    need(stat.S_ISDIR(root.lstat().st_mode), "output must be an ordinary directory")
    records, total = {}, 0
    def walk(fd, relative, depth):
        nonlocal total
        need(depth <= 32, "bounded directory depth")
        opened = os.fstat(fd)
        need(stat.S_ISDIR(opened.st_mode), "ordinary directory descriptor")
        key = str(relative) if relative.parts else "."
        records[key] = {"kind": "directory", "stat": identity(opened)}
        with os.scandir(fd) as entries:
            names = sorted(entry.name for entry in entries)
        for name in names:
            child_rel = relative / name
            safe_relative(str(child_rel))
            need(len(records) < MAX_ENTRIES, "bounded entry count")
            before = os.stat(name, dir_fd=fd, follow_symlinks=False)
            if stat.S_ISDIR(before.st_mode):
                child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW |
                                os.O_CLOEXEC, dir_fd=fd)
                try:
                    need(identity(os.fstat(child)) == identity(before),
                         "directory changed before open")
                    walk(child, child_rel, depth + 1)
                finally:
                    os.close(child)
            else:
                need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
                     "symlink, hardlink or special output refused")
                total += before.st_size
                need(before.st_size <= FILE_LIMIT, "single output exceeds 8 MiB")
                need(total <= limit, "complete output including RESULT exceeds limit")
                child = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
                                dir_fd=fd)
                try:
                    need(identity(os.fstat(child)) == identity(before),
                         "file changed before open")
                    digest, seen = hashlib.sha256(), 0
                    while True:
                        chunk = os.read(child, 65536)
                        if not chunk:
                            break
                        seen += len(chunk)
                        need(seen <= before.st_size, "output grew during read")
                        digest.update(chunk)
                    need(seen == before.st_size and identity(os.fstat(child)) ==
                         identity(before), "output changed while read")
                    records[str(child_rel)] = {"kind": "file", "stat": identity(before),
                                              "bytes": seen, "sha256": digest.hexdigest()}
                finally:
                    os.close(child)
            need(identity(os.stat(name, dir_fd=fd, follow_symlinks=False)) ==
                 identity(before), "output entry changed after read")
        with os.scandir(fd) as entries:
            need(sorted(entry.name for entry in entries) == names,
                 "directory members changed during read")
        need(identity(os.fstat(fd)) == identity(opened), "directory changed during read")
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = root.lstat()
        need(identity(os.fstat(fd)) == identity(before), "root changed before scan")
        walk(fd, Path(), 0)
        need(identity(root.lstat()) == identity(before), "root changed after scan")
    finally:
        os.close(fd)
    return {"records": records, "total_regular_file_bytes": total,
            "regular_files": sum(row["kind"] == "file" for row in records.values()),
            "snapshot_sha256": hashlib.sha256(canonical(records)).hexdigest()}


def same_snapshots(first, second):
    need(first == second, "file set, size, metadata or payload changed between scans")


def terminal_gate(terminal, producer):
    need(terminal.get("job_id") == producer["job_id"] and
         terminal.get("launch_nonce") == producer["launch_nonce"], "producer identity")
    need(terminal.get("state") == "succeeded" and type(terminal.get("exit_code")) is int
         and terminal["exit_code"] == 0, "producer did not succeed")
    for key in ("output_complete", "output_durable", "terminal_publication_confirmed"):
        need(terminal.get(key) is True, "trusted terminal incomplete: " + key)
    need(terminal.get("cancelled") is False and terminal.get("timed_out") is False,
         "cancelled or timed out producer")


def result_gate(result, stage, protocol_pin, operation_key):
    expected = {"compile": ("hepta.stopping-threshold.compile-only-result.v1", "completed"),
                "qualification": ("hepta.native-stopping-threshold-qualification-result.v1", "complete")}
    schema, phase = expected[stage]
    need(result.get("schema") == schema and result.get("passed") is True and
         result.get("phase") == phase and result.get("protocol") == protocol_pin,
         "completed result/source identity")
    need(not result.get("cleanup_errors") and not result.get("failures") and
         not result.get("after_error") and not result.get("artifact_limit_exceeded"),
         "failed cleanup or input gate")
    if stage == "compile":
        need(result.get("operation_key") == operation_key and
             result.get("all_source_bytes_unchanged") is True, "compile after gate")
    else:
        need(result.get("original_evidence_after") == "all pinned files unchanged" and
             result.get("pinned_inputs_after") ==
             "all reached source, evidence, dependency and control pins unchanged",
             "qualification after gate")


def assess(request, gate_path):
    need(request.get("schema") == SCHEMA and request.get("reviewed_authorized") is True,
         "reviewed exact gate request")
    inputs = {}
    def read(spec):
        raw = pinned(spec["path"], {k: spec[k] for k in ("bytes", "sha256")})
        inputs[spec["path"]] = {k: spec[k] for k in ("bytes", "sha256")}
        return raw
    need(request["gate_source"]["path"] == str(gate_path.resolve()), "actual gate source")
    read(request["gate_source"])
    stage = request["stage"]
    need(stage in ("compile", "qualification"), "fixed stopping-threshold stage")
    leaf, runner, approval_name = (("compile_q1", "COMPILE.py", "ROOT_COMPILE_APPROVAL.json")
        if stage == "compile" else ("run_q1", "QUALIFY.py", "ROOT_QUALIFICATION_APPROVAL.json"))
    source = absolute(request["source_root"])
    root = absolute(request["output_root"])
    need(root == source / leaf, "fixed output path")
    receipt = Path(request["receipt_path"])
    need(receipt.is_absolute() and receipt.parent.resolve(strict=True) == receipt.parent
         and receipt != root and root not in receipt.parents and not receipt.exists(),
         "create-only receipt must be outside measured output")
    expected_key = "wsp25-3b67-native-stopping-threshold-" + (
        "compile-v1-q1" if stage == "compile" else "qualification-v1-q1")
    start = json.loads(read(request["producer_start_request"]))
    need(start.get("host") == "rog" and start.get("idempotency_key") == expected_key and
         start.get("cwd") == str(source) and start.get("executable") == "/usr/bin/python3",
         "original producer request")
    args = start["args"]
    need(args[:4] == ["-I", "-S", "-B", str(source / runner)] and len(args) == 14,
         "original producer argv")
    pairs = dict(zip(args[4::2], args[5::2]))
    need(len(pairs) == 5 and set(pairs) == {"--protocol", "--protocol-sha256", "--approval",
                                        "--approval-sha256", "--approval-bytes"}, "producer options")
    protocol_raw = read(request["protocol"])
    protocol = json.loads(protocol_raw)
    need(pairs["--protocol"] == request["protocol"]["path"] and
         pairs["--protocol-sha256"] == pin(protocol_raw)["sha256"] and
         protocol["operation_key"] == expected_key, "producer protocol identity")
    need(pairs["--approval"] == str(source / approval_name), "fixed producer approval")
    approval_spec = {"path": pairs["--approval"], "bytes": int(pairs["--approval-bytes"]),
                     "sha256": pairs["--approval-sha256"]}
    approval = json.loads(read(approval_spec))
    need(approval.get("approved") is True and approval.get("operation_key") == expected_key
         and approval.get("protocol") == pin(protocol_raw) and
         approval.get("runner") == protocol["new_sources"][runner], "producer approval binding")
    terminal = json.loads(read(request["producer_terminal"]))
    terminal_gate(terminal, request["producer_identity"])
    manifest = json.loads(read(request["source_manifest"]))
    need(request["source_manifest"]["path"] == str(source / "SOURCE_BUNDLE_MANIFEST.json")
         and manifest.get("schema") == "hepta.stopping-threshold.source-bundle-manifest.v1" and
         type(manifest.get("file_count")) is int and
         len(manifest["files"]) == manifest["file_count"] and
         1 <= manifest["file_count"] <= 256, "original source bundle manifest")
    for name, expected in manifest["files"].items():
        read({"path": str(source / safe_relative(name)), **expected})
    for name, expected in protocol["new_sources"].items():
        read({"path": str(source / safe_relative(name)), **expected})
    need(request["result"]["path"] == str(root / "RESULT.json"), "final result inside measured root")
    result_raw = read(request["result"])
    result_gate(json.loads(result_raw), stage, pin(protocol_raw), expected_key)
    first = snapshot(root)
    second = snapshot(root)
    same_snapshots(first, second)
    need({k: second["records"]["RESULT.json"][k] for k in ("bytes", "sha256")} ==
         pin(result_raw), "directory contains the pinned final RESULT")
    for path, expected in inputs.items():
        pinned(path, expected)
    return {"passed": True, "complete_output_including_result_limit_bytes": LIMIT,
            "complete_output": second, "producer_identity": request["producer_identity"],
            "inputs": inputs, "input_pins_after": True,
            "scope": "closed producer plus two stable read-only directory scans; no quota or replay",
            "new_HIA_oracle_Core_native_model_calls": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", required=True)
    parser.add_argument("--request-sha256", required=True)
    args = parser.parse_args()
    need(sys.flags.isolated and sys.flags.no_site, "use -I -S -B")
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU, (15, 20))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
    def expire(*_):
        raise TimeoutError("metadata gate deadline")
    signal.signal(signal.SIGALRM, expire)
    signal.alarm(30)
    started = time.monotonic()
    request_path = absolute(args.request)
    request_raw = request_path.read_bytes()
    need(len(request_raw) <= 65536 and hashlib.sha256(request_raw).hexdigest() ==
         args.request_sha256, "exact request bytes")
    request = json.loads(request_raw)
    receipt = Path(request["receipt_path"])
    measured = Path(request["output_root"])
    need(receipt.is_absolute() and receipt.parent.resolve(strict=True) == receipt.parent and
         receipt != measured and measured not in receipt.parents, "external receipt location")
    result = {"schema": "hepta.stopping-threshold.final-artifact-gate-result.v1", "passed": False,
              "request": pin(request_raw), "new_HIA_oracle_Core_native_model_calls": 0,
              "failure_artifacts_deleted": False, "automatic_rerun": False}
    try:
        result.update(assess(request, Path(__file__)))
        pinned(str(request_path), pin(request_raw))
    except BaseException as error:
        result.update(passed=False, error={"type": type(error).__name__, "message": str(error)})
    finally:
        signal.alarm(0)
        result["wall_seconds"] = time.monotonic() - started
        raw = canonical(result) + b"\n"
        need(len(raw) <= FILE_LIMIT, "bounded gate receipt")
        with receipt.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    print(json.dumps({"passed": result["passed"], "receipt": pin(raw)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
