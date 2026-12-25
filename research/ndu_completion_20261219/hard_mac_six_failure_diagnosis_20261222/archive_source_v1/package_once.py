"""One create-only archive of both saved diagnostics; bytes only, no replay."""
import time
START_NS = time.monotonic_ns()
START_CPU = time.process_time_ns()
from hashlib import sha1, sha256
from pathlib import Path
import json
import os
import resource
import stat
import sys
import tarfile

SOURCE = Path("/home/qian-qi/.cache/ndu-hard-mac-six-failure-diagnostic-archive-source-282018167c22-v1/source_v1")
OUTPUT = Path("/home/qian-qi/.cache/ndu-hard-mac-six-failure-diagnostic-archive-result-282018167c22-v1")
PUBLIC_H = Path("/home/qian-qi/.cache/ndu-hard-mac-six-failure-diagnostic-archive-control-282018167c22-v1/ACTUAL_H_PUBLIC.json")
PYTHON = Path("/usr/bin/python3.14")
PYTHON_PIN = {"bytes": 7477160, "sha256": "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"}
CHUNK, PART = 65536, 196608
READ_CAP, WRITE_CAP, FILE_CAP = 512 * 1024 ** 2, 96 * 1024 ** 2, 192
START_FREE, KEEP_FREE = 512 * 1024 ** 2, 256 * 1024 ** 2
COST = {"bytes_read": 0, "bytes_written": 0, "read_calls": 0, "write_calls": 0,
        "fsync_attempts": 0, "fsync_returned": 0, "files_created": 0, "read_by_scope": {}}
PINS = {}
OUTPUT_OWNED = False
CLEANUP_ERRORS = []


def need(ok, rule):
    if not ok:
        raise ValueError(rule)


def check(cleanup=False):
    need(time.monotonic_ns() - START_NS < (175 if cleanup else 150) * 10 ** 9, "byte_work_deadline")
    need(os.statvfs(OUTPUT if OUTPUT.exists() else OUTPUT.parent).f_bavail *
         os.statvfs(OUTPUT if OUTPUT.exists() else OUTPUT.parent).f_frsize >= KEEP_FREE, "keep_free_bytes")


def wire(value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False) + "\n").encode("utf-8")
    need(len(raw) <= 1024 ** 2, "metadata_bytes")
    return raw


def stamp(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def sync(fd, cleanup=False):
    check(cleanup)
    need(COST["fsync_attempts"] < 1024, "fsync_call_cap")
    COST["fsync_attempts"] += 1
    os.fsync(fd)
    COST["fsync_returned"] += 1


def sync_dir(path, cleanup=False):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        sync(fd, cleanup)
    finally:
        os.close(fd)


def mkdir(path):
    global OUTPUT_OWNED
    check()
    path.mkdir(mode=0o700)
    if path == OUTPUT:
        OUTPUT_OWNED = True
    sync_dir(path.parent)


class Reader:
    def __init__(self, path, expected, scope, cap=32 * 1024 ** 2):
        check()
        self.path, self.expected, self.scope = Path(path), expected, scope
        need(self.path.resolve(strict=True) == self.path, "canonical_input")
        self.before = self.path.lstat()
        need(stat.S_ISREG(self.before.st_mode) and self.before.st_nlink == 1, "single_regular_input")
        need(0 <= self.before.st_size <= cap, "input_file_cap")
        if expected is not None and "bytes" in expected:
            need(self.before.st_size == expected["bytes"], "input_size")
        self.stream = os.fdopen(os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW), "rb")
        try:
            need(stamp(os.fstat(self.stream.fileno())) == stamp(self.before), "opened_input_identity")
        except Exception:
            self.stream.close()
            raise
        self.size, self.digest = 0, sha256()
        self.blob = sha1(b"blob " + str(self.before.st_size).encode() + b"\0")

    def read(self, n=CHUNK):
        check()
        need(type(n) is int and 0 <= n <= CHUNK, "bounded_read")
        need(COST["bytes_read"] + n <= READ_CAP, "byte_read_cap")
        COST["read_calls"] += 1
        data = self.stream.read(n)
        COST["bytes_read"] += len(data)
        COST["read_by_scope"][self.scope] = COST["read_by_scope"].get(self.scope, 0) + len(data)
        self.size += len(data)
        need(self.size <= self.before.st_size, "no_input_growth")
        self.digest.update(data)
        self.blob.update(data)
        return data

    def identity(self):
        return {"bytes": self.size, "sha256": self.digest.hexdigest(), "git_blob_sha1": self.blob.hexdigest()}

    def __enter__(self):
        return self

    def __exit__(self, typ, value, traceback):
        try:
            if typ is None:
                need(self.size == self.before.st_size and self.read(1) == b"", "complete_input_read")
                pin = self.identity()
                need(self.expected is None or all(pin[k] == v for k, v in self.expected.items()), "input_SHA")
                need(stamp(os.fstat(self.stream.fileno())) == stamp(self.before)
                     and stamp(self.path.lstat()) == stamp(self.before), "stable_input_bytes")
        finally:
            self.stream.close()


def inspect(path, expected, scope, small=False):
    chunks = []
    with Reader(path, expected, scope, 1024 ** 2 if small else 32 * 1024 ** 2) as reader:
        while block := reader.read():
            if small:
                chunks.append(block)
        pin = reader.identity()
    return (b"".join(chunks), pin) if small else pin


class Writer:
    def __init__(self, path, size, cleanup=False):
        check(cleanup)
        need(COST["files_created"] < FILE_CAP, "output_file_cap")
        self.path, self.size, self.used, self.cleanup = Path(path), size, 0, cleanup
        self.digest, self.blob = sha256(), sha1(b"blob " + str(size).encode() + b"\0")
        self.stream = self.path.open("xb")
        COST["files_created"] += 1

    def write(self, data):
        check(self.cleanup)
        need(type(data) is bytes and self.used + len(data) <= self.size, "fixed_output_extent")
        need(COST["bytes_written"] + len(data) <= WRITE_CAP, "byte_write_cap")
        COST["write_calls"] += 1
        n = self.stream.write(data)
        need(n == len(data), "complete_write")
        COST["bytes_written"] += n
        self.used += n
        self.digest.update(data)
        self.blob.update(data)
        return n

    def tell(self):
        return self.used

    def __enter__(self):
        return self

    def __exit__(self, typ, value, traceback):
        errors = []
        try:
            self.stream.flush()
            sync(self.stream.fileno(), self.cleanup or typ is not None)
            if typ is None:
                need(self.used == self.size, "full_output_extent")
                PINS[self.path.relative_to(OUTPUT).as_posix()] = {
                    "bytes": self.used, "sha256": self.digest.hexdigest(), "git_blob_sha1": self.blob.hexdigest()}
        except Exception as exc:
            errors.append(exc)
        for close in (self.stream.close, lambda: sync_dir(self.path.parent, self.cleanup or typ is not None)):
            try:
                close()
            except Exception as exc:
                errors.append(exc)
        if errors:
            CLEANUP_ERRORS.extend({"path": str(self.path), "type": type(e).__name__, "message": str(e)}
                                  for e in errors)
            if typ is None:
                raise errors[0]
            value.add_note("output cleanup failed: " + str(errors[0]))


def put(name, raw, cleanup=False):
    with Writer(OUTPUT / name, len(raw), cleanup) as writer:
        writer.write(raw)


def source_gate(expected):
    paths = set(p.name for p in SOURCE.iterdir())
    need(paths == {"package_once.py", "INPUT_BINDINGS.json", "PROTOCOL_ZH.md",
                   "PUBLIC_H_TEMPLATE.json", "SOURCE_FREEZE.json", "REQUEST_NOT_RUN.json",
                   "GROUPS.json", "MANIFEST.json"} and not any(p.is_symlink() for p in SOURCE.iterdir()),
         "exact_source_inventory")
    raw, pin = inspect(SOURCE / "SOURCE_FREEZE.json", {"sha256": expected}, "source", True)
    freeze = json.loads(raw)
    need(freeze["schema"] == "ndu.six-diagnostic.archive-source-freeze.v1"
         and freeze["root"] == str(SOURCE), "source_freeze_contract")
    for name, identity in freeze["files"].items():
        need(Path(name).name == name and name in paths, "flat_source_name")
        inspect(SOURCE / name, identity, "source")
    need(Path(sys.executable).resolve(strict=True) == PYTHON and sys.flags.isolated
         and sys.flags.no_site and sys.dont_write_bytecode, "fixed_isolated_python")
    inspect(PYTHON, PYTHON_PIN, "interpreter")
    return pin


def inputs(plan):
    pins = {}
    for version, root in plan["roots"].items():
        root = Path(root)
        wanted = {x["name"] for x in plan["members"] if x["version"] == version}
        need(root.resolve(strict=True) == root and root.is_dir()
             and {x.name for x in root.iterdir()} == wanted, "complete_original_directory")
    for row in plan["members"]:
        need(row["path"] == plan["roots"][row["version"]] + "/" + row["name"]
             and Path(row["name"]).name == row["name"]
             and row["archive_path"] == row["version"] + "/" + row["name"], "fixed_member_path")
        pin = inspect(row["path"], {"bytes": row["bytes"], "sha256": row["sha256"]}, "originals")
        pins[row["archive_path"]] = pin
    for version, root in plan["roots"].items():
        row = next(x for x in plan["members"] if x["version"] == version and x["name"] == "MANIFEST.json")
        raw, _ = inspect(row["path"], {"bytes": row["bytes"], "sha256": row["sha256"]}, "originals", True)
        expected = {x["name"]: {"bytes": x["bytes"], "sha256": x["sha256"]}
                    for x in plan["members"] if x["version"] == version and x["name"] != "MANIFEST.json"}
        need(json.loads(raw) == expected, "complete_original_manifest")
    return pins


def public_control(expected):
    raw, pin = inspect(PUBLIC_H, {"sha256": expected}, "public_H", True)
    need(len(raw) <= 16384, "public_H_bytes")
    doc = json.loads(raw)
    need(raw == wire(doc), "canonical_single_line_public_H")
    need(set(doc) == {"schema", "jobs"} and doc["schema"] == "ndu.six-diagnostic.public-H.v1"
         and set(doc["jobs"]) == {"v1", "v2"}, "public_H_schema")
    fixed = {"v1": ("1a2a68b9cc5-d253-18906", 1), "v2": ("1a2a6a0b239-d253-18b82", 0)}
    flags = {"output_complete", "output_durable", "terminal_publication_confirmed", "stdout_eof", "stderr_eof"}
    for version, (job, code) in fixed.items():
        row = doc["jobs"][version]
        need(set(row) == flags | {"host", "job_id", "request_digest", "exit_code"}, "public_H_whitelist")
        need(row["host"] == "rog" and row["job_id"] == job and type(row["exit_code"]) is int
             and row["exit_code"] == code and all(row[k] is True for k in flags), "actual_original_H")
        digest = row["request_digest"]
        need(type(digest) is str and len(digest) == 64 and all(c in "0123456789abcdef" for c in digest),
             "actual_request_digest")
    return raw, pin


class Parts:
    def __init__(self, rows):
        self.rows, self.index, self.pending = rows, 0, b""
        self.size, self.digest = 0, sha256()

    def read(self, n):
        need(type(n) is int and 0 <= n <= CHUNK, "bounded_reassembly_read")
        while len(self.pending) < n and self.index < len(self.rows):
            row = self.rows[self.index]
            data, pin = inspect(OUTPUT / row["path"], row["identity"], "parts", True)
            need(pin == row["identity"], "complete_part_git_blob")
            self.pending += data
            self.index += 1
        data, self.pending = self.pending[:n], self.pending[n:]
        self.size += len(data)
        self.digest.update(data)
        return data

    def finish(self, expected):
        while self.read(CHUNK):
            pass
        need(self.index == len(self.rows) and not self.pending
             and self.size == expected["bytes"] and self.digest.hexdigest() == expected["sha256"],
             "complete_reassembled_archive")


def inventory():
    observed = {}
    for directory, dirs, names in os.walk(OUTPUT, followlinks=False):
        check()
        need(not any((Path(directory) / n).is_symlink() for n in dirs), "output_directory_symlink")
        for name in names:
            path = Path(directory) / name
            rel = path.relative_to(OUTPUT).as_posix()
            need(rel in PINS, "no_unregistered_output")
            observed[rel] = inspect(path, PINS[rel], "output_readback")
    need(observed == PINS and len(observed) <= FILE_CAP
         and sum(p["bytes"] for p in observed.values()) <= WRITE_CAP, "complete_output_inventory")
    return observed


def execute(plan, public_raw):
    before = inputs(plan)
    mkdir(OUTPUT)
    for name in ("parts", "core", "core/v1", "core/v2"):
        mkdir(OUTPUT / name)
    put("core/ACTUAL_H_PUBLIC.json", public_raw)
    results = {}
    for version in ("v1", "v2"):
        for name in ("RESULT.json", "MANIFEST.json"):
            row = next(x for x in plan["members"] if x["version"] == version and x["name"] == name)
            raw, _ = inspect(row["path"], {"bytes": row["bytes"], "sha256": row["sha256"]}, "originals", True)
            put("core/" + version + "/" + name, raw)
            if name == "RESULT.json":
                results[version] = json.loads(raw)
    need(results["v1"]["complete"] is False and results["v1"]["unresolved_incomplete"] is True
         and results["v1"]["first_error"]["message"] == "saved_algebra_operation_cap"
         and results["v2"]["complete"] is True and results["v2"]["evidence_closed"] is True
         and all(v is False for v in results["v2"]["original_acceptance"].values()),
         "failure_and_refold_success_scopes_preserved")
    with Writer(OUTPUT / "FULL_ORIGINALS.tar", plan["tar_bytes"]) as writer:
        with tarfile.open(fileobj=writer, mode="w", format=tarfile.USTAR_FORMAT) as archive:
            for row in plan["members"]:
                check()
                info = tarfile.TarInfo(row["archive_path"])
                info.size, info.mode, info.uid, info.gid, info.mtime = row["bytes"], 0o600, 0, 0, 0
                info.uname = info.gname = ""
                with Reader(row["path"], {"bytes": row["bytes"], "sha256": row["sha256"]}, "originals") as reader:
                    archive.addfile(info, reader)
    archive_pin = PINS["FULL_ORIGINALS.tar"]
    pieces = []
    with Reader(OUTPUT / "FULL_ORIGINALS.tar", archive_pin, "archive") as reader:
        for index in range(plan["parts"]):
            size = min(PART, plan["tar_bytes"] - index * PART)
            data = b""
            while len(data) < size:
                block = reader.read(min(CHUNK, size - len(data)))
                need(block, "archive_split_EOF")
                data += block
            name = "parts/part_" + str(index).zfill(4) + ".bin"
            put(name, data)
            pieces.append({"ordinal": index, "offset": index * PART, "path": name, "identity": PINS[name]})
    reassembled = Parts(pieces)
    checked = []
    with tarfile.open(fileobj=reassembled, mode="r|") as archive:
        for index, info in enumerate(archive):
            need(index < len(plan["members"]), "no_extra_archive_member")
            row = plan["members"][index]
            need(info.name == row["archive_path"] and info.isfile() and not info.pax_headers
                 and info.size == row["bytes"] and info.mode == 0o600 and info.uid == info.gid == 0
                 and info.mtime == 0 and info.uname == info.gname == "", "exact_archive_member")
            with archive.extractfile(info) as member:
                with Reader(row["path"], {"bytes": row["bytes"], "sha256": row["sha256"]}, "originals") as original:
                    remaining = row["bytes"]
                    while remaining:
                        n = min(CHUNK, remaining)
                        left, right = member.read(n), original.read(n)
                        need(len(left) == n and left == right, "reassembled_member_byte_equal")
                        remaining -= n
                    need(member.read(1) == b"", "member_EOF")
            checked.append(row["archive_path"])
    need(checked == [x["archive_path"] for x in plan["members"]], "all_26_originals_compared")
    reassembled.finish(archive_pin)
    after = inputs(plan)
    need(before == after, "all_original_inputs_unchanged")
    put("INPUT_IDENTITIES.json", wire({"before": before, "after": after, "all_members_byte_equal": checked}))
    put("PARTS.json", wire({"schema": "ndu.six-diagnostic.full-originals-parts.v1", "archive": archive_pin,
        "part_bytes": PART, "parts": pieces, "reassembly": {"bytes": reassembled.size,
        "sha256": reassembled.digest.hexdigest(), "members_byte_equal": checked},
        "archive_scope": "all 12 v1 and 14 v2 saved originals; gzip bytes copied without decompression"}))
    names = ["core/v1/RESULT.json", "core/v1/MANIFEST.json", "core/v2/RESULT.json", "core/v2/MANIFEST.json",
             "core/ACTUAL_H_PUBLIC.json", "INPUT_IDENTITIES.json", "PARTS.json", "RESULT.json",
             "PUBLICATION_PLAN.json", "OUTPUT_MANIFEST.json"]
    groups = [{"id": "core", "files": names, "text_added_lines": 10}]
    groups += [{"id": "parts_" + str(i // 32).zfill(2),
                "files": [x["path"] for x in pieces[i:i + 32]], "binary_files": len(pieces[i:i + 32])}
               for i in range(0, len(pieces), 32)]
    put("PUBLICATION_PLAN.json", wire({"schema": "ndu.six-diagnostic.publication-plan.v1", "groups": groups,
        "all_public_files": names + [x["path"] for x in pieces], "local_only": ["FULL_ORIGINALS.tar"],
        "prefix": "research/ndu_completion_20261219/hard_mac_six_failure_diagnosis_20261222/results_v1/",
        "git_executor": "root only; actual git numstat must remain below 500; no force or old ref replay"}))
    return archive_pin, checked


def main():
    need(len(sys.argv) == 3, "source_freeze_and_root_public_H_SHA_required")
    source_before = source_gate(sys.argv[1])
    raw, _ = inspect(SOURCE / "INPUT_BINDINGS.json", None, "source", True)
    plan = json.loads(raw)
    need(plan["output_root"] == str(OUTPUT) and plan["public_H_path"] == str(PUBLIC_H)
         and len(plan["members"]) == 26 and plan["tar_bytes"] == 31948800
         and plan["parts"] == 163 and plan["part_bytes"] == PART, "fixed_archive_plan")
    need(not OUTPUT.exists() and not OUTPUT.is_symlink(), "create_only_output_root")
    free = os.statvfs(OUTPUT.parent)
    need(free.f_bavail * free.f_frsize >= START_FREE, "start_free_bytes")
    public_raw, public_before = public_control(sys.argv[2])
    archive_pin, checked = execute(plan, public_raw)
    need(source_gate(sys.argv[1]) == source_before and public_control(sys.argv[2])[1] == public_before,
         "source_and_public_control_unchanged")
    put("RESULT.json", wire({"schema": "ndu.six-diagnostic.archive-result.v1", "complete": True,
        "originals": 26, "v1_originals": 12, "v2_originals": 14, "source_bytes": 31918133,
        "archive": archive_pin, "parts": 163, "member_byte_comparisons": len(checked),
        "original_v1_failure_preserved": True, "v2_success_is_saved_refold_only": True,
        "all_six_original_scientific_candidates_stay_rejected": True,
        "actual_packaging_cost": {**COST, "elapsed_ns_before_result": time.monotonic_ns() - START_NS,
            "process_cpu_ns_before_result": time.process_time_ns() - START_CPU,
            "maximum_RSS_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
        "cost_scope": "snapshot before RESULT/final output inventory; final H covers all packaging work",
        "new_model_gradient_LP_endpoint_or_algebra_runs": 0}))
    observed = inventory()
    put("OUTPUT_MANIFEST.json", wire({"schema": "ndu.six-diagnostic.archive-inventory.v1",
        "files": observed, "excludes_this_manifest": True, "source_freeze_sha256": sys.argv[1],
        "root_public_H_sha256": sys.argv[2]}))
    inspect(OUTPUT / "OUTPUT_MANIFEST.json", PINS["OUTPUT_MANIFEST.json"], "output_readback", True)
    check()
    need(COST["files_created"] == 174 and COST["bytes_written"] <= WRITE_CAP, "final_output_bound")
    print(json.dumps({"complete": True, "result": str(OUTPUT / "RESULT.json"),
          "archive": archive_pin, "parts": 163, "originals": 26, "final_cost": COST}), flush=True)
    check()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as first:
        failure = {"complete": False, "first_error": {"type": type(first).__name__, "message": str(first)},
                   "actual_packaging_cost": COST, "cleanup_errors": CLEANUP_ERRORS,
                   "preserve_partial_outputs": True, "automatic_retry": False}
        if OUTPUT_OWNED:
            try:
                put("FAILURE.json", wire(failure), cleanup=True)
            except Exception as cleanup:
                failure["failure_record_error"] = {"type": type(cleanup).__name__, "message": str(cleanup)}
        print(json.dumps(failure, sort_keys=True), file=sys.stderr, flush=True)
        raise SystemExit(1)
