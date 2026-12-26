#!/usr/bin/env python3
"""One fixed offline26 child; retain original streams and every failure."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import resource
import signal
import stat
import subprocess
import sys
import time
import traceback
import zipfile

PYTHON_SHA256 = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
GIT_PREFIX = "experiments/multimodal_output_portfolio/cloud_readiness_20261226/failure_diagnostics_qualification_v2"
MAX_SOURCE_BYTES = 2097152
MAX_OUTPUT_BYTES = 1048576
MAX_ZIP_BYTES = 4194304
CHILD_SECONDS = 30
CASES = (
    "C01_timeout", "C02_tls", "C03_cached_auth", "C04_cached_private",
    "C05_account_identity", "C06_unknown_private", "C07_inventory_phase", "C08_readiness_phase",
    "K01_dns", "K02_timeout", "K03_os", "K04_json", "K05_url_private", "K06_refresh_unknown",
    "G01_colab", "G02_kaggle", "G03_extra_private", "G04_wrong_provider", "G05_invalid_enum", "G06_bool_errno",
    "L01_colab", "L02_kaggle", "L03_legacy_cursor", "L04_probe_colab", "L05_probe_kaggle",
    "L06_bad_diagnostic_original_failure",
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def write_new(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def save(path, value):
    write_new(path, canonical(value))


def regular(path, limit):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > limit:
        raise ValueError("Regular bounded original file required")
    data = path.read_bytes()
    if len(data) != info.st_size:
        raise ValueError("File changed while reading")
    return data


def source_admission(root, publication):
    data = regular(root / "SOURCE_MANIFEST.json", MAX_SOURCE_BYTES)
    manifest = json.loads(data)
    if manifest.get("schema") != "cloud-readiness-offline26.source.v2":
        raise ValueError("Fixed source schema required")
    rows = manifest.get("files")
    if type(rows) is not list or not 1 <= len(rows) <= 128:
        raise ValueError("Bounded source rows required")
    source = {"SOURCE_MANIFEST.json": data}
    for row in rows:
        name = row["path"]
        parts = PurePosixPath(name)
        if (type(name) is not str or str(parts) != name or parts.is_absolute()
                or any(part in ("", ".", "..") or not re.fullmatch(r"[A-Za-z0-9_.-]+", part) for part in parts.parts)
                or name in source):
            raise ValueError("Unique safe source path required")
        raw = regular(root / name, MAX_SOURCE_BYTES)
        if len(raw) != row["bytes"] or sha(raw) != row["sha256"]:
            raise ValueError("Frozen source member mismatch")
        source[name] = raw
    present = []
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError("Source symlink forbidden")
        if path.is_file():
            present.append(path.relative_to(root).as_posix())
    if set(present) != set(source) or sum(map(len, source.values())) > MAX_SOURCE_BYTES:
        raise ValueError("Exact bounded source directory required")
    receipt_raw = regular(publication, MAX_SOURCE_BYTES)
    receipt = json.loads(receipt_raw)
    if (receipt.get("schema") != "cloud-readiness-offline26.actual-publication.v2"
            or receipt.get("source_manifest_sha256") != sha(data)
            or receipt.get("git_prefix") != GIT_PREFIX
            or not re.fullmatch(r"[0-9a-f]{40}", str(receipt.get("commit")))
            or not re.fullmatch(r"[0-9a-f]{40}", str(receipt.get("tree")))):
        raise ValueError("Actual fixed publication receipt required")
    received = receipt.get("files")
    if type(received) is not list or len(received) != len(source):
        raise ValueError("Every exact Git source identity required")
    seen = set()
    for row in received:
        name = row["relative_path"]
        if name in seen or name not in source:
            raise ValueError("Unique publication source path required")
        seen.add(name)
        raw = source[name]
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if (row.get("git_path") != GIT_PREFIX + "/" + name or row.get("bytes") != len(raw)
                or row.get("sha256") != sha(raw) or row.get("git_blob_sha1") != blob):
            raise ValueError("Actual Git source binding mismatch")
    return source, receipt, receipt_raw


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
    resource.setrlimit(resource.RLIMIT_AS, (201326592, 201326592))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1048576, 1048576))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if hasattr(os, "sched_getaffinity"):
        affinity = os.sched_getaffinity(0)
        os.sched_setaffinity(0, {min(affinity)})


def read_jsonl(path):
    raw = regular(path, MAX_OUTPUT_BYTES)
    if raw and not raw.endswith(b"\n"):
        raise ValueError("Incomplete JSONL tail")
    return raw, [json.loads(line) for line in raw.splitlines()]


def validate(output, process):
    result = json.loads(regular(output / "child" / "RESULT.json", MAX_OUTPUT_BYTES))
    guard = json.loads(regular(output / "runtime" / "GUARD_RESULT.json", MAX_OUTPUT_BYTES))
    case_raw, cases = read_jsonl(output / "child" / "CASES.jsonl")
    returns_raw, returns = read_jsonl(output / "child" / "RAW_RETURNS.jsonl")
    intents = [row["case"] for row in returns if row.get("role") == "case_intent"]
    names = [row.get("name") for row in cases]
    if names != list(CASES) or intents != list(CASES) or not all(row.get("passed") is True for row in cases):
        raise ValueError("Exact 26 retained assertions required")
    if len(returns) != 64 or [row.get("sequence") for row in returns] != list(range(1, 65)):
        raise ValueError("Exact complete raw-return prefix required")
    expected_roles = {}
    for name in CASES:
        if name.startswith("C"):
            expected_roles[name] = ["case_intent", "colab_main_raw_return", "colab_main_parsed_return"]
        elif name.startswith("K"):
            expected_roles[name] = ["case_intent", "kaggle_request_raw_refusal"]
        elif name.startswith("G"):
            expected_roles[name] = ["case_intent", "projection_raw_return"]
        elif name in ("L04_probe_colab", "L05_probe_kaggle"):
            expected_roles[name] = ["case_intent", "probe_raw_return"]
        else:
            expected_roles[name] = ["case_intent", "injected_provider_raw_return", "launcher_raw_refusal"]
    for name, roles in expected_roles.items():
        if [row["role"] for row in returns if row.get("case") == name] != roles:
            raise ValueError("Raw return roles or ordering mismatch")
    if (process["returncode"] != 0 or process["timed_out"] or result.get("passed") is not True
            or result.get("case_count") != 26 or result.get("observation_count") != 64
            or result.get("failure") is not None or guard.get("passed") is not True
            or guard.get("error") is not None or guard["observations"]["blocked_events"]):
        raise ValueError("Successful child, complete result and isolated guard all required")
    for key in ("network_calls", "official_entry_invocations", "credential_reads", "resource_allocations", "science_runs"):
        if type(result.get(key)) is not int or result[key] != 0:
            raise ValueError("Forbidden real activity or unknown counter")
    return {"passed": True, "assertions": 26, "raw_records": 64,
            "case_bytes": len(case_raw), "case_sha256": sha(case_raw),
            "raw_bytes": len(returns_raw), "raw_sha256": sha(returns_raw),
            "result_sha256": sha(regular(output / "child" / "RESULT.json", MAX_OUTPUT_BYTES)),
            "guard_sha256": sha(regular(output / "runtime" / "GUARD_RESULT.json", MAX_OUTPUT_BYTES)),
            "scope": "No provider/credential/model call; synthetic actual source branches only"}


def archive(output):
    items = []
    total_result = 0
    for path in sorted(output.rglob("*")):
        if path.is_symlink():
            raise ValueError("Output symlink forbidden")
        if path.is_file():
            name = path.relative_to(output).as_posix()
            raw = regular(path, MAX_SOURCE_BYTES)
            if not name.startswith("source_snapshot/"):
                total_result += len(raw)
            items.append((name, raw))
    if total_result > MAX_OUTPUT_BYTES:
        raise ValueError("Fixed output capacity exceeded")
    manifest = {"schema": "cloud-readiness-offline26.original-files.v2",
                "files": [{"path": name, "bytes": len(raw), "sha256": sha(raw)} for name, raw in items]}
    manifest_raw = canonical(manifest)
    write_new(output / "FILE_MANIFEST.json", manifest_raw)
    items.append(("FILE_MANIFEST.json", manifest_raw))
    archive_path = output.parent / (output.name + ".original.zip")
    with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as bundle:
        for name, raw in items:
            bundle.writestr(name, raw)
    with zipfile.ZipFile(archive_path) as bundle:
        if bundle.namelist() != [name for name, _ in items] or bundle.testzip() is not None:
            raise ValueError("Archive member list or CRC mismatch")
        for name, raw in items:
            returned = bundle.read(name)
            if returned != raw or sha(returned) != sha(raw):
                raise ValueError("Archive original bytes mismatch")
    raw = regular(archive_path, MAX_ZIP_BYTES)
    return {"path": str(archive_path), "bytes": len(raw), "sha256": sha(raw),
            "members": len(items), "all_members_sha_crc_verified": True,
            "file_manifest_sha256": sha(manifest_raw)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--publication", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.absolute()
    if output.exists():
        raise FileExistsError("Fixed first output already exists; no alternate key or output")
    if output.parent.resolve() != output.parent:
        raise ValueError("Owned symlink-free output parent required")
    output.mkdir(mode=0o700, parents=False)
    started = time.monotonic()
    process, validation, error, archive_record = None, None, None, None
    try:
        executable = Path(sys.executable).resolve()
        if sha(executable.read_bytes()) != PYTHON_SHA256 or sys.version_info[:3] != (3, 14, 4):
            raise ValueError("Frozen Python executable/version mismatch")
        source, receipt, receipt_raw = source_admission(args.source.resolve(), args.publication)
        for name, raw in source.items():
            write_new(output / "source_snapshot" / name, raw)
        write_new(output / "PUBLICATION.original.json", receipt_raw)
        save(output / "ADMISSION.json", {"schema": "cloud-readiness-offline26.admission.v2",
             "commit": receipt["commit"], "tree": receipt["tree"],
             "source_manifest_sha256": receipt["source_manifest_sha256"],
             "executable": str(executable), "executable_sha256": PYTHON_SHA256,
             "source_members": len(source), "source_bytes": sum(map(len, source.values())),
             "candidate_installed_changes": 0, "installed_sources_read_by_child": False})
        runtime = output / "runtime"
        runtime.mkdir(mode=0o700)
        home = runtime / "home"
        home.mkdir(mode=0o700)
        command = [str(executable), "-I", "-S", "-B",
                   str(output / "source_snapshot" / "executor" / "offline_child.py"),
                   "--source", str(output / "source_snapshot"),
                   "--output", str(output / "child"), "--runtime", str(runtime)]
        save(output / "CHILD_REQUEST.json", {"args": command, "wall_seconds": CHILD_SECONDS,
             "cpu_soft_hard": [20, 25], "address_space_bytes": 201326592,
             "file_size_limit": 1048576, "cpu_affinity": "minimum CPU inherited from owned job"})
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        child_started = time.monotonic()
        timed_out = False
        with (output / "stdout.original").open("xb") as stdout, (output / "stderr.original").open("xb") as stderr:
            child = subprocess.Popen(command, cwd=runtime,
                env={"PATH": "/usr/bin:/bin", "HOME": str(home), "LANG": "C.UTF-8",
                     "PYTHONDONTWRITEBYTECODE": "1"},
                stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                start_new_session=True, preexec_fn=limits)
            try:
                returncode = child.wait(timeout=CHILD_SECONDS)
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(child.pid, signal.SIGKILL)
                returncode = child.wait(timeout=5)
            for stream in (stdout, stderr):
                stream.flush()
                os.fsync(stream.fileno())
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        process = {"returncode": returncode, "timed_out": timed_out,
                   "wall_seconds": time.monotonic() - child_started,
                   "cpu_user_seconds": after.ru_utime - before.ru_utime,
                   "cpu_system_seconds": after.ru_stime - before.ru_stime,
                   "stdout": {"bytes": (output / "stdout.original").stat().st_size,
                              "sha256": sha(regular(output / "stdout.original", MAX_OUTPUT_BYTES)), "eof": True},
                   "stderr": {"bytes": (output / "stderr.original").stat().st_size,
                              "sha256": sha(regular(output / "stderr.original", MAX_OUTPUT_BYTES)), "eof": True}}
        save(output / "PROCESS.json", process)
        validation = validate(output, process)
        save(output / "VALIDATION.json", validation)
    except BaseException as exc:
        error = {"type": type(exc).__name__, "traceback": traceback.format_exc()}
        save(output / "ERROR.original.json", error)
        traceback.print_exc()
    summary = {"schema": "cloud-readiness-offline26.outer-result.v2",
               "passed": error is None and validation is not None,
               "error": error, "process": process, "validation": validation,
               "wall_before_archive": time.monotonic() - started,
               "installed_mutations": 0, "official_readiness_calls": 0,
               "new_network_calls": 0, "models_executed": 0}
    save(output / "OUTER_RESULT.json", summary)
    try:
        archive_record = archive(output)
    except BaseException as exc:
        save(output / "ARCHIVE_ERROR.original.json", {"type": type(exc).__name__,
             "traceback": traceback.format_exc()})
        traceback.print_exc()
        return 1
    final = {"schema": "cloud-readiness-offline26.complete-receipt.v2",
             "passed": summary["passed"], "archive": archive_record,
             "wall_seconds": time.monotonic() - started, "retry_attempts": 0}
    save(output.parent / (output.name + ".receipt.json"), final)
    print(json.dumps(final, sort_keys=True))
    return 0 if final["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
