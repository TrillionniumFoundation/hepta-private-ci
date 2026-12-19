"""Transport-only recovery of one immutable original Actions artifact."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import resource
import shutil
import stat
import sys
import time
import types
import urllib.error
import urllib.request

PREFIX = "experiments/multimodal_output_portfolio/control/continuation_20261217/step_projection_recovery/priority_transport/artifact_recovery_20261217"
SELF = PREFIX+"/inspect_original_priority_artifact.py"
MANIFEST = PREFIX+"/RUN_PRIORITY_ARTIFACT_RECOVERY_20261217.json"
WORKFLOW = ".github/workflows/ndu-priority-artifact-recovery.yml"
CORE = PREFIX+"/frozen_archive_reader.py"
PHASE = PREFIX+"/frozen_priority_phase.py"
ORIGINAL = PREFIX+"/original_RUN_PRIORITY_INTERFACES_20261217.json"
PROTOCOL = PREFIX+"/PROTOCOL_ZH.md"
CORE_BLOB = "311e9e9d6a0c68e875b2ddb1a8740d3b8296189b"
PHASE_BLOB = "b6e6ffa8e1fad77d9f23b217582d38409198567e"
ORIGINAL_BLOB = "83012e9931be1957551425aa2f5e04e299a115ad"
REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
API = "https://api.github.com/repos/"+REPOSITORY+"/actions/artifacts/17158357988"
EXPECTED = {"artifact_id": 17158357988, "run_id": 50141019854, "run_attempt": 1,
            "artifact_name": "ndu-priority-interfaces-50141019854-1",
            "archive_bytes": 2794076,
            "archive_sha256": "0b1c9674d422d015094729220d4905c05aab849d9c6224e15e07d0e4b520ceed",
            "source_commit": "e226be5debb3fce0dff3cfe1c3c8c70bae51695f"}
MIB = 1024**2
PARENT_WALL, CHILD_WALL, OUTPUT_CAP = 150.0, 120.0, 72*MIB
SOURCE_CAP, JSON_CAP, LOG_CAP = MIB, 2*MIB, 256*1024


class Rejected(Exception):
    pass


def need(value, code):
    if not value:
        raise Rejected(code)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def read_small(path, cap):
    need(path.is_file() and not path.is_symlink() and path.stat().st_size <= cap,
         "EXPECTED_BOUNDED_ORDINARY_FILE")
    raw = path.read_bytes()
    need(len(raw) <= cap, "READ_BYTE_CAP")
    return raw


def write_json(path, value, *, replacement=False):
    raw = (json.dumps(value, indent=2, allow_nan=False)+"\n").encode()
    need(len(raw) <= JSON_CAP, "JSON_PUBLICATION_CAP")
    with path.open("wb" if replacement else "xb") as stream:
        stream.write(raw)
    return identity(raw)


def load_pinned(path, blob, label):
    raw = read_small(path, SOURCE_CAP)
    need(identity(raw)["git_blob"] == blob, "BOOTSTRAP_SOURCE_IDENTITY")
    module = types.ModuleType(label)
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def limits():
    need(sys.platform.startswith("linux") and platform.python_version() == "3.12.16"
         and sys.flags.isolated == 1 and sys.flags.optimize == 0, "FROZEN_PYTHON_PROFILE")
    allowed = os.sched_getaffinity(0)
    need(bool(allowed), "NO_ALLOWED_CPU")
    os.sched_setaffinity(0, {min(allowed)})
    nice = os.getpriority(os.PRIO_PROCESS, 0)
    need(nice <= 15, "NICE_ALREADY_ABOVE_PROFILE")
    os.nice(15-nice)
    resource.setrlimit(resource.RLIMIT_AS, (256*MIB, 256*MIB))
    resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    observed = {"affinity": sorted(os.sched_getaffinity(0)),
                "nice": os.getpriority(os.PRIO_PROCESS, 0),
                "address_space_limit": list(resource.getrlimit(resource.RLIMIT_AS)),
                "cpu_limit": list(resource.getrlimit(resource.RLIMIT_CPU)),
                "core_limit": list(resource.getrlimit(resource.RLIMIT_CORE)),
                "python": sys.version, "isolated": sys.flags.isolated,
                "optimize": sys.flags.optimize, "scope": "per process; not aggregate cgroup memory"}
    need(len(observed["affinity"]) == 1 and observed["nice"] == 15, "CPU_PROFILE_NOT_OBSERVED")
    return observed


def sources(repository, core, destination=None):
    raw = read_small(repository/MANIFEST, SOURCE_CAP)
    manifest = core.decode(raw)
    need(manifest["schema"] == "hepta.priority-original-artifact-recovery.frozen-run.v1"
         and manifest["original_artifact"] == EXPECTED, "FROZEN_TRANSPORT_MANIFEST")
    files = manifest["files"]
    need(set(files) == {SELF, CORE, PHASE, ORIGINAL, PROTOCOL, WORKFLOW}
         and manifest["source_count"] == len(files) == 6, "EXACT_TRANSPORT_SOURCE_CLOSURE")
    records, total = {}, 0
    for name, pin in files.items():
        path = repository/name
        need(PurePosixPath(name).as_posix() == name and not Path(name).is_absolute()
             and ".." not in Path(name).parts and path.resolve() == path, "SOURCE_CANONICAL_PATH")
        data = read_small(path, SOURCE_CAP)
        records[name] = identity(data)
        need(records[name] == pin, "FROZEN_SOURCE_MISMATCH")
        total += len(data)
        if destination is not None:
            copied = destination/name
            copied.parent.mkdir(parents=True, exist_ok=True)
            with copied.open("xb") as stream:
                stream.write(data)
    need(total == manifest["source_payload_bytes"] and total <= SOURCE_CAP, "SOURCE_TOTAL")
    if destination is not None:
        path = destination/MANIFEST
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
    return records, identity(raw)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def api_request(token, core, deadline, *, redirect=False):
    url = API+("/zip" if redirect else "")
    core.checked_time(deadline)
    request = urllib.request.Request(url, headers={
        "Authorization": "Bearer "+token, "Accept": "application/vnd.github+json",
        "Accept-Encoding": "identity", "X-GitHub-Api-Version": "2026-03-10",
        "User-Agent": "Hepta-original-artifact-recovery/1"})
    opener = urllib.request.build_opener(NoRedirect())
    try:
        reply = opener.open(request, timeout=min(10.0, max(0.001, deadline-time.monotonic())))
    except urllib.error.HTTPError as error:
        if redirect and error.code == 302:
            try:
                location = error.headers.get("Location")
                core.endpoint(location)
                core.checked_time(deadline)
                return location
            finally:
                error.close()
        error.close()
        raise
    with reply:
        need(not redirect and reply.status == 200
             and reply.headers.get("Content-Encoding", "identity") == "identity", "API_RESPONSE_KIND")
        data = reply.read(128*1024+1)
        need(len(data) <= 128*1024, "API_METADATA_CAP")
    core.checked_time(deadline)
    return data


def safe_error(error, core):
    known = isinstance(error, Rejected) or (core is not None and isinstance(error, core.Rejected))
    return {"type": type(error).__name__, "code": str(error) if known else "EXTERNAL_OR_IO_EXCEPTION",
            "http_status": error.code if isinstance(error, urllib.error.HTTPError) else None,
            "errno": getattr(error, "errno", None)}


def diagnostics(core, target, records, deadline):
    names = ["execution_identity.json"]
    for gate in ("integration", "scope"):
        names += [gate+"_launcher_receipt.json", gate+"_launcher.stdout", gate+"_launcher.stderr",
                  gate+"_gate/receipt.json", gate+"_gate/stdout.txt", gate+"_gate/stderr.txt",
                  gate+"_gate/"+("fixtures/verification.json" if gate == "scope" else "verification.json")]
    emitted = 0
    for name in names:
        core.checked_time(deadline)
        entry = {"path": name, "available": name in records, "original_bytes_unchanged": True}
        if name in records:
            entry["identity"] = records[name]
            if records[name]["bytes"] <= JSON_CAP:
                raw = read_small(target/name, JSON_CAP)
                need(core.identity(raw) == records[name], "DIAGNOSTIC_MEMBER_CHANGED")
                text = raw.decode("utf-8", errors="replace")
                width = min(len(text), 32768)
                while True:
                    entry.update(text=text if width >= len(text) else text[:width//2]+"\n[TRUNCATED]\n"+text[-width//2:],
                                 truncated=width < len(text), text_is_escaped_display=True)
                    line = "ORIGINAL_ARTIFACT_EVIDENCE "+json.dumps(entry, ensure_ascii=True)
                    if len(line.encode()) <= 12288:
                        break
                    width //= 2
                    need(width > 0, "DIAGNOSTIC_LINE_CAP")
            else:
                entry["display_omitted_reason"] = "file exceeds 2MiB; full original retained"
        line = "ORIGINAL_ARTIFACT_EVIDENCE "+json.dumps(entry, ensure_ascii=True)
        emitted += len(line.encode())+1
        need(emitted <= 196608, "DIAGNOSTIC_TOTAL_CAP")
        print(line, flush=True)
    return emitted


def child(repository, out):
    started, core = time.monotonic(), None
    deadline = started+CHILD_WALL
    report = {"schema": "hepta.priority-original-artifact-recovery.read.v1", "integrity_complete": False,
              "original_artifact": EXPECTED, "gate_reexecution": False, "scientific_executions": 0,
              "archived_code_executed": False, "automatic_retries": 0, "wall_seconds": CHILD_WALL}
    out.mkdir()
    try:
        report["observed_limits"] = limits()
        core = load_pinned(repository/CORE, CORE_BLOB, "fixed_archive_reader")
        before, manifest = sources(repository, core)
        report["source_before"], report["transport_manifest"] = before, manifest
        run_raw = read_small(repository/ORIGINAL, SOURCE_CAP)
        need(core.identity(run_raw)["git_blob"] == ORIGINAL_BLOB, "ORIGINAL_RUN_IDENTITY")
        run = core.decode(run_raw)
        need(run["source_count"] == len(run["files"]) == 36, "ORIGINAL_36_SOURCES")
        token = os.environ.pop("GITHUB_TOKEN", "")
        need(bool(token) and "\n" not in token and "\r" not in token, "API_TOKEN_UNAVAILABLE")
        metadata_raw = api_request(token, core, deadline)
        with (out/"api_artifact_metadata.json").open("xb") as stream:
            stream.write(metadata_raw)
        meta = core.decode(metadata_raw)
        need(meta["id"] == EXPECTED["artifact_id"] and meta["name"] == EXPECTED["artifact_name"]
             and meta["size_in_bytes"] == EXPECTED["archive_bytes"] and meta["expired"] is False
             and meta["digest"] == "sha256:"+EXPECTED["archive_sha256"]
             and meta["workflow_run"]["id"] == EXPECTED["run_id"]
             and meta["workflow_run"]["head_sha"] == EXPECTED["source_commit"], "API_ARTIFACT_IDENTITY")
        url = api_request(token, core, deadline, redirect=True)
        token = ""
        report["download_host"] = core.endpoint(url).hostname
        request = dict(EXPECTED, download_url=url)
        archive = core.download(request, out, deadline)
        request.pop("download_url")
        url = ""
        target, records = core.unpack(archive, out, deadline)
        report["gate_receipts_reported"] = core.validate(target, records, run, run_raw, request)
        for name, pin in records.items():
            need(core.file_identity(target/name, deadline) == pin, "MEMBER_CHANGED_AFTER_READ")
        archive_pin = core.file_identity(archive, deadline)
        need(archive_pin["bytes"] == EXPECTED["archive_bytes"]
             and archive_pin["sha256"] == EXPECTED["archive_sha256"], "FINAL_ARCHIVE_IDENTITY")
        after, final_manifest = sources(repository, core)
        need(after == before and final_manifest == manifest, "SOURCES_CHANGED")
        report.update(archive=archive_pin, files=records, source_after=after, frozen_sources_verified=36,
                      diagnostic_bytes=diagnostics(core, target, records, deadline), integrity_complete=True)
        core.checked_time(deadline)
    except Exception as error:
        report.update(integrity_complete=False, error=safe_error(error, core))
    report.update(elapsed_seconds=time.monotonic()-started,
                  max_self_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    report["integrity_complete"] = report["integrity_complete"] and time.monotonic() <= deadline
    write_json(out/"reader_receipt.json", report)
    if time.monotonic() > deadline:
        report.update(integrity_complete=False, late_after_receipt=True)
        write_json(out/"reader_receipt.json", report, replacement=True)
    print(json.dumps({"transport_integrity_complete": report["integrity_complete"],
                      "original_gate_status_is_separate": True, "error": report.get("error")}), flush=True)
    if report["integrity_complete"] and time.monotonic() > deadline:
        report.update(integrity_complete=False, late_after_stdout=True,
                      elapsed_seconds=time.monotonic()-started)
        write_json(out/"reader_receipt.json", report, replacement=True)
    return 0 if report["integrity_complete"] else 1


def relay_original_stdout(out, record, core, deadline):
    path = out/"transport.stdout"
    if not path.is_file():
        return {"available": False}
    raw = read_small(path, LOG_CAP)
    expected = record["child_phase"].get("logs", {}).get("stdout")
    need(expected == {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
         "CAPTURED_STDOUT_IDENTITY")
    total = 0
    for original_line in raw.decode("utf-8", errors="replace").splitlines():
        core.checked_time(deadline)
        line = "RECOVERED_ORIGINAL_EVIDENCE "+json.dumps({"captured_line": original_line})
        total += len(line.encode())+1
        if total > 512*1024:
            print('RECOVERED_ORIGINAL_EVIDENCE {"display_truncated":true,"full_stdout_retained":true}')
            return {"available": True, "bytes_displayed_at_most": 512*1024, "truncated": True}
        print(line, flush=True)
    return {"available": True, "bytes_displayed": total, "truncated": False}


def inventory(out, core, deadline):
    records, total = {}, 0
    for path in sorted(out.rglob("*")):
        core.checked_time(deadline)
        kind = path.lstat().st_mode
        need(not stat.S_ISLNK(kind), "OUTPUT_SYMLINK")
        if stat.S_ISDIR(kind):
            continue
        need(stat.S_ISREG(kind), "OUTPUT_SPECIAL_FILE")
        name = path.relative_to(out).as_posix()
        need(name not in ("recovery_inventory.json", "recovery_receipt.json"), "FINAL_FILE_ALREADY_EXISTS")
        records[name] = core.file_identity(path, deadline)
        total += records[name]["bytes"]
        need(total <= OUTPUT_CAP-4*MIB, "PREPUBLICATION_OUTPUT_CAP")
    return {"schema": "hepta.priority-original-artifact-recovery.inventory.v1",
            "files": records, "bytes_excluding_inventory_receipt": total,
            "new_uploaded_zip_independently_verified": False}


def parent(repository, out):
    started, core, owned = time.monotonic(), None, False
    deadline, record = started+PARENT_WALL, {
        "schema": "hepta.priority-original-artifact-recovery.supervisor.v1", "passed": False,
        "original_artifact": EXPECTED, "scientific_executions": 0, "gate_reexecution": False,
        "automatic_retries": 0, "parent_wall_seconds": PARENT_WALL, "child_wall_seconds": CHILD_WALL}
    try:
        need(repository == repository.resolve() and out == out.resolve()
             and out.parent.is_dir() and not out.exists(), "CREATE_ONLY_CANONICAL_OUTPUT")
        out.mkdir()
        owned = True
        need(Path(__file__).resolve() == repository/SELF, "SOURCE_ENTRY_PATH")
        record["observed_limits"] = limits()
        core = load_pinned(repository/CORE, CORE_BLOB, "fixed_archive_reader")
        need(os.environ.get("GITHUB_REPOSITORY") == REPOSITORY
             and os.environ.get("GITHUB_RUN_ATTEMPT") == "1"
             and os.environ.get("GITHUB_EVENT_NAME") == "push", "ONE_PUSH_ATTEMPT_REQUIRED")
        need(shutil.disk_usage(out).free >= OUTPUT_CAP, "INSUFFICIENT_FREE_SPACE_OBSERVED")
        snapshot = out/"source"
        record["source_before"], record["transport_manifest"] = sources(repository, core, snapshot)
        with (out/"RUN_PRIORITY_ARTIFACT_RECOVERY_20261217.json").open("xb") as stream:
            stream.write(read_small(repository/MANIFEST, SOURCE_CAP))
        write_json(out/"execution_identity.json", {
            "commit": os.environ["GITHUB_SHA"], "run_id": os.environ["GITHUB_RUN_ID"],
            "attempt": os.environ["GITHUB_RUN_ATTEMPT"], "original_artifact": EXPECTED,
            "transport_manifest": record["transport_manifest"]})
        phase = load_pinned(snapshot/PHASE, PHASE_BLOB, "fixed_transport_phase")
        allowed = ("PATH", "HOME", "LANG", "LC_ALL", "SSL_CERT_FILE", "SSL_CERT_DIR", "GITHUB_TOKEN")
        environment = {name: os.environ[name] for name in allowed if name in os.environ}
        environment.update(PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1", CUDA_VISIBLE_DEVICES="",
                           OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
        os.environ.pop("GITHUB_TOKEN", None)
        record["child_phase"] = phase.run_phase(
            [sys.executable, "-I", "-B", str(snapshot/SELF), "--child", "--repository", str(snapshot),
             "--output", str(out/"original_read")], environment=environment,
            logs={key: out/("transport."+key) for key in ("stdout", "stderr")},
            deadline=min(deadline, time.monotonic()+CHILD_WALL+5), cap=LOG_CAP)
        environment.pop("GITHUB_TOKEN", None)
        record["diagnostic_relay"] = relay_original_stdout(out, record, core, deadline)
        receipt_path = out/"original_read/reader_receipt.json"
        if receipt_path.is_file():
            raw = read_small(receipt_path, JSON_CAP)
            result = core.decode(raw)
            record["reader_receipt"] = identity(raw)
            record["original_gate_receipts_reported"] = result.get("gate_receipts_reported")
            need(result["schema"] == "hepta.priority-original-artifact-recovery.read.v1"
                 and result["original_artifact"] == EXPECTED
                 and result["integrity_complete"] is True, "ORIGINAL_ARCHIVE_READ_INCOMPLETE")
        else:
            raise Rejected("READER_RECEIPT_MISSING")
        need(record["child_phase"]["complete"], "TRANSPORT_CHILD_OR_RESOURCE_FAILURE")
        record["passed"] = True
    except Exception as error:
        record.update(passed=False, error=safe_error(error, core))
    if owned:
        try:
            need(core is not None, "PINNED_READER_NOT_LOADED")
            after, manifest = sources(repository, core)
            staged, staged_manifest = sources(out/"source", core)
            need(after == staged == record["source_before"]
                 and manifest == staged_manifest == record["transport_manifest"], "FINAL_SOURCE_IDENTITY")
            record["source_after"] = after
            record["inventory"] = write_json(out/"recovery_inventory.json", inventory(out, core, deadline))
        except Exception as error:
            record.update(passed=False, finalization_error=safe_error(error, core))
        record.update(elapsed_seconds=time.monotonic()-started,
                      max_parent_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      max_child_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
        record["passed"] = record["passed"] and time.monotonic() <= deadline
        write_json(out/"recovery_receipt.json", record)
        if time.monotonic() > deadline:
            record.update(passed=False, late_after_receipt=True)
            write_json(out/"recovery_receipt.json", record, replacement=True)
    print(json.dumps({"transport_passed": record["passed"], "original_gates_not_reexecuted": True,
                      "original_gate_receipts_reported": record.get("original_gate_receipts_reported"),
                      "error": record.get("error"), "finalization_error": record.get("finalization_error")}))
    if record["passed"] and time.monotonic() > deadline:
        record.update(passed=False, late_after_stdout=True,
                      elapsed_seconds=time.monotonic()-started)
        write_json(out/"recovery_receipt.json", record, replacement=True)
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    arguments = parser.parse_args()
    raise SystemExit((child if arguments.child else parent)(
        arguments.repository.absolute(), arguments.output.absolute()))
