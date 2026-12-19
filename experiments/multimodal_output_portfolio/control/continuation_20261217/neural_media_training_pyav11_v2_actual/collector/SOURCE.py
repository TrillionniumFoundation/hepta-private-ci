"""Frozen-byte export only: no science modules, network, subprocesses, or source writes."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import PurePosixPath
import resource
import signal
import stat
import sys
import time

START = time.monotonic()
DEADLINE = START + 50.0
BASE = "/home/qian-qi/HeptaRuntimeTasks"
SELF = BASE + "/ndu-training-output-byte-export-20261218-v1.py"
ROOT = BASE + "/ndu-neural-media-typed-v2-train-pyav11-v2/run_01"
PART_CAP, PACKAGE_CAP, MANIFEST_CAP = 49152, 130 << 20, 1 << 20
INPUT_CAP, FILE_CAP, REQUEST_CAP = 96 << 20, 4 << 20, 262144
MAX_FILES, MAX_PARTS, ROW_BYTES = 514, 3586, 32768
D_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
F_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
R = {"schema": "hepta.training-output-byte-export.v1", "complete": False,
     "source_run_success_authenticated_here": False,
     "science_executed": False, "network_requests": 0,
     "atomic_source_snapshot": False, "physical_extra_file_absence_verified": None,
     "readonly_lease_established": False, "power_loss_durability_verified": False,
     "source_files_modified": False, "parts": [], "files": []}
OUT_FD = None
PACKAGE_BYTES = 0
RESERVED_BYTES = 0
# One bounded JSONL row per independently read-back part.
PENDING = None


def need(value, reason):
    if not value:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def check():
    need(time.monotonic() < DEADLINE, "50-second shared checkpoint deadline")


def stop(_signum, _frame):
    raise TimeoutError("50-second data-export alarm")


def pairs(items):
    out = {}
    for key, value in items:
        need(key not in out, "duplicate JSON key")
        out[key] = value
    return out


def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def hex64(value):
    return type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def absolute(value):
    need(type(value) is str and value.startswith("/") and len(value) <= 4096
         and str(PurePosixPath(value)) == value and "\x00" not in value
         and all(p not in (".", "..") for p in value.split("/")[1:]), "canonical absolute path")
    return value


def relative(value):
    need(type(value) is str and 0 < len(value) <= 240 and value.isascii()
         and all(32 <= ord(c) < 127 for c in value) and "\\" not in value
         and not value.startswith("/") and all(p not in ("", ".", "..") for p in value.split("/")),
         "bounded canonical ASCII relative name")
    return value


def directory(path):
    absolute(path)
    fd = os.open("/", D_FLAGS)
    try:
        for part in path.split("/")[1:]:
            check()
            nxt = os.open(part, D_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = nxt
        return fd
    except BaseException:
        os.close(fd)
        raise


def version(info):
    value = ":".join(str(getattr(info, k)) for k in
        ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode", "st_nlink"))
    need(len(value) <= 192, "bounded decimal source version")
    return value


def observed_file(root_fd, name, count, digest):
    relative(name)
    parent = os.dup(root_fd)
    try:
        parts = name.split("/")
        for part in parts[:-1]:
            nxt = os.open(part, D_FLAGS, dir_fd=parent)
            os.close(parent)
            parent = nxt
        before = os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
             before.st_size == count and 0 <= count <= FILE_CAP, "regular single-link input size")
        fd = os.open(parts[-1], F_FLAGS, dir_fd=parent)
        with os.fdopen(fd, "rb") as stream:
            need(version(os.fstat(stream.fileno())) == version(before), "lstat/open identity changed")
            raw = stream.read(count + 1)
            after_fd = os.fstat(stream.fileno())
        after = os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)
        need(version(before) == version(after_fd) == version(after), "input stat changed while read")
        need(len(raw) == count and sha(raw) == digest, "full exact source byte identity")
        check()
        return raw, {"before": version(before), "after": version(after)}
    finally:
        os.close(parent)


def store_output(name, raw):
    global PACKAGE_BYTES, RESERVED_BYTES, PENDING
    need(OUT_FD is not None and "/" not in name and len(raw) <= MANIFEST_CAP
         and RESERVED_BYTES + len(raw) <= PACKAGE_CAP, "output package bound")
    RESERVED_BYTES += len(raw)  # Reserve even a failed partial write before any bytes are written.
    PENDING = name
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=OUT_FD)
    with os.fdopen(fd, "wb") as target:
        need(target.write(raw) == len(raw), "complete output write")
        target.flush()
    # Full independent readback verifies bytes present now; no fsync/power-loss claim.
    got, _ = observed_file(OUT_FD, name, len(raw), sha(raw))
    need(got == raw, "output byte readback")
    PACKAGE_BYTES += len(raw)
    PENDING = None
    return {"name": name, "bytes": len(raw), "sha256": sha(raw)}


def emit_file(index, raw):
    rows = 0
    for offset in range(0, max(1, len(raw)), ROW_BYTES):
        check()
        need(len(R["parts"]) < MAX_PARTS, "bounded JSONL part count")
        body = raw[offset:offset + ROW_BYTES]
        data = base64.b64encode(body).decode("ascii")
        line = encoded({"file_index": index, "offset": offset,
                        "bytes": len(body), "data_base64": data})
        need(len(line) <= PART_CAP and len(line) <= len(data)+128,
             "bounded exact JSONL framing")
        item = store_output("part_%04d.jsonl" % len(R["parts"]), line)
        need(len(encoded(item)) <= 128, "bounded part identity record")
        R["parts"].append(item)
        rows += 1
    return rows


def manifest_selection(raw, expected, manifest_item, mode):
    value = parse(raw)
    need(type(value) is dict and set(value) == {"schema", "files", "manifest_excludes_itself",
         "external_input_and_source_originals_excluded"}
         and value["schema"] == "hepta.neural-media.typed-v2.parent-artifacts.v1"
         and value["manifest_excludes_itself"] is True
         and value["external_input_and_source_originals_excluded"] is True,
         "actual frozen parent manifest structure")
    declared = value["files"]
    need(type(declared) is dict and 0 <= len(declared) <= MAX_FILES-1, "bounded manifest entries")
    selected, unbound = {manifest_item["name"]: manifest_item}, []
    for name, item in declared.items():
        relative(name)
        need(name != "ARTIFACT_MANIFEST.json", "manifest cannot list itself")
        valid = (type(item) is dict and set(item) == {"bytes", "sha256"}
                 and type(item["bytes"]) is int and 0 <= item["bytes"] <= FILE_CAP
                 and hex64(item["sha256"]))
        if valid:
            selected[name] = dict(item, name=name)
        else:
            need(mode == "failed_prefix", "complete mode requires every manifest identity")
            gap = {"name": name, "reason": "no complete bounded bytes/SHA identity"}
            need(len(encoded(gap)) <= 896, "bounded unbound entry")
            unbound.append(gap)
    want = [selected[name] for name in sorted(selected)]
    need(expected == want, "copy exactly all fully bound manifest entries plus manifest")
    if mode == "complete_run":
        need(len(expected) == 490 and not unbound, "complete-run expected 490-file inventory")
    need(len(expected)+len(unbound) <= MAX_FILES, "combined bound and unbound entry cap")
    return unbound

def run(args):
    global OUT_FD
    raw_request = sys.stdin.buffer.read(REQUEST_CAP + 1)
    need(len(raw_request) <= REQUEST_CAP and sha(raw_request) == args.input_sha256, "frozen full stdin")
    request = parse(raw_request)
    need(type(request) is dict and set(request) == {"schema", "source", "root", "output_dir",
         "files", "parent_manifest", "mode"}
         and request["schema"] == "hepta.training-output-byte-export-input.v1", "exact request schema")
    source = request["source"]
    need(type(source) is dict and set(source) == {"bytes", "sha256"} and type(source["bytes"]) is int
         and 0 < source["bytes"] <= 65536 and hex64(source["sha256"]), "frozen source identity")
    need(os.path.abspath(__file__) == SELF, "fixed exporter source path")
    parent = directory(BASE)
    try:
        _, source_version = observed_file(parent, SELF.rsplit("/", 1)[1], source["bytes"], source["sha256"])
    finally:
        os.close(parent)
    root, output = absolute(request["root"]), absolute(request["output_dir"])
    leaf = output.rsplit("/", 1)[1]
    need(root == ROOT and output.rsplit("/", 1)[0] == BASE
         and leaf.startswith("ndu-training-output-export-") and leaf.isascii()
         and len(leaf) <= 128 and all(c.isalnum() or c in "-_" for c in leaf),
         "fixed training run and independent fresh output")
    mode, expected = request["mode"], request["files"]
    need(mode in ("complete_run", "failed_prefix") and type(expected) is list
         and 1 <= len(expected) <= MAX_FILES, "bounded explicit manifest file set")
    names, total, rows = set(), 0, 0
    for item in expected:
        need(type(item) is dict and set(item) == {"name", "bytes", "sha256"}
             and type(item["bytes"]) is int and 0 <= item["bytes"] <= FILE_CAP
             and hex64(item["sha256"]), "exact expected file identity")
        name = relative(item["name"])
        need(name not in names, "duplicate expected name")
        names.add(name)
        total += item["bytes"]
        rows += max(1, (item["bytes"]+ROW_BYTES-1)//ROW_BYTES)
    need(total <= INPUT_CAP and rows <= MAX_PARTS, "96 MiB actual original set and exact part budget")
    package_upper = (4*total+2)//3 + 132*rows + MANIFEST_CAP
    need(package_upper <= PACKAGE_CAP, "base64 plus framing and manifest package bound")
    manifest_item = request["parent_manifest"]
    need(type(manifest_item) is dict and set(manifest_item) == {"name", "bytes", "sha256"}
         and manifest_item["name"] == "ARTIFACT_MANIFEST.json"
         and type(manifest_item["bytes"]) is int and 0 < manifest_item["bytes"] <= 131072
         and hex64(manifest_item["sha256"]) and manifest_item in expected,
         "actual parent manifest independently frozen and included")
    source_fd = directory(root)
    try:
        manifest_raw, manifest_version = observed_file(source_fd, manifest_item["name"],
                                                       manifest_item["bytes"], manifest_item["sha256"])
        unbound = manifest_selection(manifest_raw, expected, manifest_item, mode)
        parent = directory(BASE)
        try:
            os.mkdir(leaf, mode=0o700, dir_fd=parent)
            OUT_FD = os.open(leaf, D_FLAGS, dir_fd=parent)
        finally:
            os.close(parent)
        R.update(root=root, output_dir=output, input={"bytes":len(raw_request),"sha256":sha(raw_request)},
                 source=dict(source, path=SELF, observed_version=source_version),
                 parent_manifest=dict(manifest_item, observed_version=manifest_version), mode=mode,
                 unbound_manifest_entries=unbound, version_scheme="dev:ino:size:mtime_ns:ctime_ns:mode:nlink",
                 expected_file_count=len(expected), expected_source_bytes=total, expected_part_count=rows,
                 calculated_package_upper_bytes=package_upper,
                 limits={"input_bytes":INPUT_CAP,"single_input_bytes":FILE_CAP,"files":MAX_FILES,
                         "parts":MAX_PARTS,"part_bytes":PART_CAP,"package_bytes":PACKAGE_CAP,
                         "manifest_bytes":MANIFEST_CAP},
                 declared_input_is_explicit_manifest_selection=True)
        for index, item in enumerate(expected):
            R["pending_source"] = item["name"]
            raw, versions = observed_file(source_fd, item["name"], item["bytes"], item["sha256"])
            count = emit_file(index, raw)
            entry = dict(item, file_index=index, versions=versions, data_record_count=count)
            need(len(encoded(entry)) <= 896, "bounded file identity and version record")
            R["files"].append(entry)
            R["pending_source"] = None
        need(len(R["files"]) == len(expected) and len(R["parts"]) == rows, "complete selected set")
        check()
        R["complete"] = True
    finally:
        os.close(source_fd)

if __name__ == "__main__":
    code, manifest = 1, None
    signal.signal(signal.SIGALRM, stop)
    signal.setitimer(signal.ITIMER_REAL, 50.0)
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input-sha256", required=True)
        run(ap.parse_args())
        code = 0
    except BaseException as exc:
        R.update(complete=False, error_type=type(exc).__name__, error=str(exc)[:2048],
                 retained_incomplete_output=PENDING)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        R.update(elapsed_seconds=time.monotonic()-START,
                 cpu_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_utime +
                             resource.getrusage(resource.RUSAGE_SELF).ru_stime,
                 complete_part_bytes=PACKAGE_BYTES, reserved_output_bytes_before_manifest=RESERVED_BYTES)
        if OUT_FD is not None:
            try:
                rest = dict(R, parts=[], files=[], unbound_manifest_entries=[])
                need(len(encoded(rest)) <= 65536, "bounded non-array receipt fields")
                data = encoded(R)
                need(len(data) <= MANIFEST_CAP, "manifest bound")
                manifest = store_output("manifest.json", data)
            except BaseException as exc:
                code = 2
                R["publication_error"] = type(exc).__name__ + ": " + str(exc)[:1024]
            finally:
                os.close(OUT_FD)
        print(json.dumps({"schema":"hepta.training-output-byte-export-terminal.v1",
            "exit_code":code,"complete":code == 0 and R["complete"],"output_dir":R.get("output_dir"),
            "manifest":manifest,"package_bytes_verified":PACKAGE_BYTES,"package_bytes_reserved":RESERVED_BYTES,
            "completed_files":len(R["files"]),"complete_parts":len(R["parts"]),
            "error":R.get("publication_error",R.get("error"))}, sort_keys=True, allow_nan=False))
    raise SystemExit(code)
