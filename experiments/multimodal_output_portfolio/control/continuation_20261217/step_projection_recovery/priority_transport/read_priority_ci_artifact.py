"""Read one original Actions ZIP; no archived code is imported or executed."""
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import re
import resource
import shutil
import stat
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

MAX_BYTES, MAX_INPUT, MAX_MEMBERS = 32 * 1024**2, 128 * 1024, 8192
WALL_SECONDS, SOCKET_SECONDS = 120.0, 10.0
RUN_BLOB = "83012e9931be1957551425aa2f5e04e299a115ad"
RUN_NAME = "RUN_PRIORITY_INTERFACES_20261217.json"
WORKFLOW = ".github/workflows/ndu-priority-interfaces-engineering.yml"
TASK_NAME = "ndu-priority-ci-artifact-20261217-v1"


class Rejected(Exception):
    pass


def need(value, code):
    if not value:
        raise Rejected(code)


def checked_time(deadline):
    need(time.monotonic() <= deadline, "WALL_DEADLINE_EXCEEDED")


def pairs(items):
    value = {}
    for key, item in items:
        need(key not in value, "DUPLICATE_JSON_KEY")
        value[key] = item
    return value


def decode(raw):
    def invalid(_):
        raise Rejected("NONFINITE_JSON")
    def finite_float(text):
        value = float(text)
        need(math.isfinite(value), "NONFINITE_JSON")
        return value
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid, parse_float=finite_float)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def file_identity(path, deadline):
    size = path.stat().st_size
    sha, blob, seen = hashlib.sha256(), hashlib.sha1(b"blob "+str(size).encode()+b"\0"), 0
    with path.open("rb") as stream:
        while True:
            checked_time(deadline)
            block = stream.read(65536)
            if not block:
                break
            seen += len(block)
            need(seen <= MAX_BYTES, "FILE_BYTE_CAP")
            sha.update(block)
            blob.update(block)
    need(seen == size, "FILE_SIZE_CHANGED")
    return {"bytes": seen, "sha256": sha.hexdigest(), "git_blob": blob.hexdigest()}


def endpoint(url):
    need(type(url) is str and len(url) <= 32768, "URL_TYPE_OR_LENGTH")
    parsed = urllib.parse.urlsplit(url)
    need(parsed.scheme == "https" and parsed.hostname and not parsed.username
         and not parsed.password and not parsed.fragment
         and parsed.port in (None, 443), "HTTPS_DOWNLOAD_URL_REQUIRED")
    return parsed


class Redirect(urllib.request.HTTPRedirectHandler):
    def __init__(self):
        super().__init__()
        self.count = 0

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.count += 1
        need(self.count <= 3, "REDIRECT_LIMIT")
        endpoint(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(request, root, deadline):
    part = root / "download.partial"
    req = urllib.request.Request(request["download_url"], headers={
        "Accept-Encoding": "identity", "User-Agent": "Hepta-original-artifact-reader/1"})
    checked_time(deadline)
    opener = urllib.request.build_opener(Redirect())
    sha, count = hashlib.sha256(), 0
    with opener.open(req, timeout=min(SOCKET_SECONDS, max(0.001, deadline-time.monotonic()))) as reply:
        need(reply.status == 200 and reply.headers.get("Content-Encoding", "identity") == "identity",
             "DOWNLOAD_HTTP_STATUS_OR_ENCODING")
        length = reply.headers.get("Content-Length")
        if length is not None:
            need(int(length) == request["archive_bytes"], "HTTP_LENGTH_MISMATCH")
        with part.open("xb") as stream:
            while True:
                checked_time(deadline)
                block = reply.read1(65536)
                if not block:
                    break
                count += len(block)
                need(count <= request["archive_bytes"] and count <= MAX_BYTES, "DOWNLOAD_BYTE_CAP")
                stream.write(block)
                sha.update(block)
    checked_time(deadline)
    need(count == request["archive_bytes"] and sha.hexdigest() == request["archive_sha256"],
         "ARCHIVE_EXTERNAL_IDENTITY_MISMATCH")
    archive = root / "original.zip"
    need(not archive.exists(), "ARCHIVE_DESTINATION_EXISTS")
    part.rename(archive)
    return archive


def member_name(info):
    name = info.filename
    need(info.orig_filename == name and "\\" not in name and "\0" not in name
         and 0 < len(name) <= 1024 and re.fullmatch(r"[A-Za-z0-9_./-]+", name),
         "UNSAFE_ZIP_NAME")
    directory = info.is_dir()
    value = name[:-1] if directory else name
    path = PurePosixPath(value)
    need(not path.is_absolute() and path.as_posix() == value
         and all(x not in ("", ".", "..") for x in value.split("/")),
         "NONCANONICAL_ZIP_NAME")
    kind = stat.S_IFMT(info.external_attr >> 16)
    need(kind in ((0, stat.S_IFDIR) if directory else (0, stat.S_IFREG)),
         "ZIP_LINK_OR_SPECIAL_MEMBER")
    need(not info.flag_bits & 1 and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
         "ZIP_ENCRYPTION_OR_COMPRESSION")
    need(0 <= info.file_size <= MAX_BYTES and (not directory or info.file_size == 0),
         "ZIP_MEMBER_SIZE")
    return value, directory


def unpack(archive, root, deadline):
    target = root / "members"
    target.mkdir()
    records, aliases, files, total = {}, {}, set(), 0
    with zipfile.ZipFile(archive) as package:
        items = package.infolist()
        need(0 < len(items) <= MAX_MEMBERS, "ZIP_MEMBER_COUNT")
        entries, exact = [], set()
        for item in items:
            name, directory = member_name(item)
            need(item.filename not in exact, "DUPLICATE_ZIP_MEMBER")
            exact.add(item.filename)
            components = name.split("/")
            for end in range(1, len(components)+1):
                prefix = "/".join(components[:end])
                previous = aliases.setdefault(prefix.casefold(), prefix)
                need(previous == prefix, "CASE_INSENSITIVE_PATH_COLLISION")
            if not directory:
                need(name not in files, "DUPLICATE_ZIP_FILE")
                files.add(name)
                total += item.file_size
            entries.append((item, name, directory))
        need(total <= MAX_BYTES, "ZIP_EXPANDED_BYTE_CAP")
        for name in files:
            need(not any("/".join(name.split("/")[:i]) in files
                         for i in range(1, len(name.split("/")))), "ZIP_FILE_PARENT_COLLISION")
        for item, name, directory in entries:
            checked_time(deadline)
            if directory:
                need(name not in files, "ZIP_FILE_DIRECTORY_COLLISION")
                continue
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            sha = hashlib.sha256()
            blob = hashlib.sha1(b"blob "+str(item.file_size).encode()+b"\0")
            count = 0
            with package.open(item) as incoming, path.open("xb") as outgoing:
                while True:
                    checked_time(deadline)
                    block = incoming.read(65536)
                    if not block:
                        break
                    count += len(block)
                    need(count <= item.file_size, "ZIP_MEMBER_EXPANSION_MISMATCH")
                    outgoing.write(block)
                    sha.update(block)
                    blob.update(block)
            need(count == item.file_size, "ZIP_MEMBER_LENGTH_MISMATCH")
            records[name] = {"bytes": count, "sha256": sha.hexdigest(), "git_blob": blob.hexdigest()}
    return target, records


def anchored_json(target, name, records):
    raw = (target/name).read_bytes()
    need(len(raw) <= 2*1024**2 and identity(raw) == records[name], "JSON_MEMBER_IDENTITY")
    return decode(raw)


def validate(target, records, run, run_raw, request):
    inventory = anchored_json(target, "artifact_manifest.json", records)
    need(inventory["schema"] == "hepta.priority-interface-actions.artifact-inventory.v1",
         "ARTIFACT_MANIFEST_SCHEMA")
    declared = inventory["files"]
    need(type(declared) is dict and set(records) == set(declared) | {"artifact_manifest.json"},
         "EXACT_MEMBER_SET_MISMATCH")
    need(inventory["expected_zip_members"] == sorted(records), "EXPECTED_ZIP_MEMBERS_MISMATCH")
    for name, pin in declared.items():
        need(records[name] == pin, "ARTIFACT_MEMBER_IDENTITY")
    need(inventory["total_bytes_excluding_manifest"] == sum(pin["bytes"] for pin in declared.values()),
         "ARTIFACT_TOTAL_MISMATCH")
    need(inventory["source_inventory_status"] == "complete_on_runner", "SOURCE_ARCHIVE_INCOMPLETE")
    need((target/RUN_NAME).read_bytes() == run_raw, "RUN_MANIFEST_RAW_BYTES_MISMATCH")
    for name, pin in run["files"].items():
        need(records.get("source/"+name) == pin, "FROZEN_SOURCE_MISSING_OR_CHANGED")
    need("source/"+WORKFLOW in records, "HIDDEN_WORKFLOW_MISSING")
    event = anchored_json(target, "execution_identity.json", records)
    need(event["commit"] == request["source_commit"] and str(event["run_id"]) == str(request["run_id"])
         and str(event["attempt"]) == "1" and event["manifest"] == identity(run_raw)
         and event["source_code_commit"] == run["source_code_commit"], "CI_EXECUTION_IDENTITY_MISMATCH")
    reported = {}
    for name in ("integration", "scope"):
        path = name+"_gate/receipt.json"
        reported[name] = {"available": path in records}
        if path in records:
            value = anchored_json(target, path, records)
            reported[name].update(reported_passed=value.get("passed"), receipt=records[path])
    return reported


def main():
    started, root, owned = time.monotonic(), None, False
    deadline = started+WALL_SECONDS
    report = {"schema": "hepta.priority-ci-original-archive-read.v1", "integrity_complete": False,
              "archived_code_executed": False, "scientific_executions": 0,
              "wall_budget_seconds": WALL_SECONDS, "socket_timeout_seconds": SOCKET_SECONDS,
              "memory_limit_set_by_reader": False, "gate_reexecution": False}
    try:
        need(sys.flags.isolated == 1 and sys.flags.optimize == 0, "ISOLATED_NONOPTIMIZED_PYTHON_REQUIRED")
        raw_input = sys.stdin.buffer.read(MAX_INPUT+1)
        need(len(raw_input) <= MAX_INPUT, "INPUT_BYTE_CAP")
        request = decode(raw_input)
        need(set(request) == {"download_url", "archive_sha256", "archive_bytes", "run_id",
             "run_attempt", "artifact_id", "source_commit", "run_manifest_utf8"}, "INPUT_FIELDS")
        host = endpoint(request["download_url"]).hostname
        need(type(request["archive_bytes"]) is int and 0 < request["archive_bytes"] <= MAX_BYTES,
             "EXPECTED_ARCHIVE_SIZE")
        need(type(request["archive_sha256"]) is str and
             re.fullmatch("[0-9a-f]{64}", request["archive_sha256"]), "EXPECTED_ARCHIVE_SHA256")
        need(all(type(request[k]) is int and request[k] > 0 for k in ("run_id", "artifact_id"))
             and type(request["run_attempt"]) is int and request["run_attempt"] == 1, "ORIGINAL_RUN_IDENTIFIERS")
        need(type(request["source_commit"]) is str and re.fullmatch("[0-9a-f]{40}", request["source_commit"]),
             "EXPECTED_COMMIT")
        run_raw = request["run_manifest_utf8"].encode("utf-8")
        need(identity(run_raw)["git_blob"] == RUN_BLOB, "FROZEN_RUN_GIT_BLOB")
        run = decode(run_raw)
        need(run["source_count"] == len(run["files"]) == 36, "FROZEN_SOURCE_COUNT")
        own_path = Path(__file__).resolve(strict=True)
        own_raw = own_path.read_bytes()
        parent = Path.home().resolve() / "HeptaRuntimeTasks"
        if not parent.exists():
            parent.mkdir()
        need(parent.is_dir() and not parent.is_symlink() and parent.resolve() == parent,
             "TASK_PARENT_MUST_BE_ORDINARY_DIRECTORY")
        need(shutil.disk_usage(parent).free >= 2*MAX_BYTES+4*1024**2, "INSUFFICIENT_FREE_SPACE_OBSERVED")
        root = parent/TASK_NAME
        root.mkdir()
        owned = True
        with (root/"run_manifest.json").open("xb") as stream:
            stream.write(run_raw)
        with (root/"reader_source.py").open("xb") as stream:
            stream.write(own_raw)
        metadata = {k: v for k, v in request.items() if k not in ("download_url", "run_manifest_utf8")}
        metadata.update(download_host=host, run_manifest=identity(run_raw), reader_source=identity(own_raw))
        with (root/"request_metadata.json").open("x") as stream:
            stream.write(json.dumps(metadata, indent=2)+"\n")
        report["external_request_metadata"] = metadata
        archive = download(request, root, deadline)
        report["archive_identity_verified"] = True
        target, records = unpack(archive, root, deadline)
        report["zip_safety_verified"] = True
        report["gate_receipts_reported"] = validate(target, records, run, run_raw, request)
        for name, expected in records.items():
            need(file_identity(target/name, deadline) == expected, "EXTRACTED_MEMBER_CHANGED")
        final_zip = file_identity(archive, deadline)
        need(final_zip["bytes"] == request["archive_bytes"]
             and final_zip["sha256"] == request["archive_sha256"], "ARCHIVE_CHANGED_AFTER_READ")
        need(own_path.read_bytes() == own_raw and (root/"reader_source.py").read_bytes() == own_raw,
             "READER_SOURCE_CHANGED")
        report.update(archive=final_zip, files=records, frozen_sources_verified=36,
             retained_result_json={k:v for k,v in records.items() if
                 k.endswith(("receipt.json", "verification.json"))}, integrity_complete=True)
        checked_time(deadline)
    except Exception as error:
        report.update(integrity_complete=False, error_type=type(error).__name__,
             error_code=str(error) if isinstance(error, Rejected) else "EXTERNAL_OR_IO_EXCEPTION",
             http_status=error.code if isinstance(error, urllib.error.HTTPError) else None,
             errno=getattr(error, "errno", None))
    report.update(platform=platform.platform(), python=sys.version,
                  elapsed_wall_seconds=time.monotonic()-started,
                  ru_maxrss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  ru_maxrss_units="bytes" if sys.platform == "darwin" else
                      ("KiB" if sys.platform.startswith("linux") else "platform_defined"))
    report["integrity_complete"] = report["integrity_complete"] and time.monotonic() <= deadline
    if owned:
        receipt = root/"reader_receipt.json"
        try:
            with receipt.open("x") as stream:
                json.dump(report, stream, indent=2, allow_nan=False)
                stream.write("\n")
            if time.monotonic() > deadline:
                report.update(integrity_complete=False, deadline_observation="after receipt; failure-only rewrite")
                receipt.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
        except Exception as error:
            report.update(integrity_complete=False, receipt_write_error=type(error).__name__)
    print(json.dumps({"integrity_complete": report["integrity_complete"],
                     "task_directory": str(root) if root else None,
                     "gate_reexecution": False, "error_code": report.get("error_code")}))
    return 0 if report["integrity_complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
