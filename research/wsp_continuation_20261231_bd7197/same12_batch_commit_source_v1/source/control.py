"""Stdlib once-owner controls; contains no experimental arithmetic or model code."""
import hashlib
import importlib.abc
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import time

KEY = "wsp-bd719729-same12-matched-execution-v5-batch-commit-r1"
PERSISTENT_BASE = "/home/qian-qi/HeptaRuntimeTasks/wsp-same12-batch-commit-bd719729-r1"
PERSISTENT_PACKAGE = PERSISTENT_BASE + "/package"
PERSISTENT_INPUT_ROOT = PERSISTENT_BASE + "/private_inputs"
PERSISTENT_ARTIFACT_ROOT = PERSISTENT_BASE + "/artifacts"
MIB = 1 << 20
INPUT_NAMES = ("ORIGINAL_STAGE_A.zip", "SOURCE_PACKAGE.zip", "RUNTIME_EXPECTED.json",
               "FINAL_SOURCE_REVIEW.json", "ROOT_ADMISSION.json")
ORIGINAL_ARCHIVE = {"bytes": 748086, "sha256": "6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e"}
RESOURCE = {
    "worker_work_seconds": 515, "worker_exit_observation_seconds": 525,
    "worker_cpu_soft": 480, "worker_cpu_hard": 488, "worker_as_bytes": 512 << 20,
    "owner_success_seconds": 540, "owner_alarm_seconds": 570,
    "owner_cpu_soft": 20, "owner_cpu_hard": 22, "owner_as_bytes": 256 << 20,
    "external_success_seconds": 600, "external_cleanup_seconds": 1, "cpu_threads": 1, "minimum_nice": 15,
    "file_bytes": 4 << 20, "science_file_bytes": 3 << 20,
    "science_total_bytes": 20 << 20, "science_files": 480,
    "run_total_bytes": 23 << 20, "run_files": 512,
    "bundle_source_bytes": 27 << 20, "artifacts_total_bytes": 32 << 20,
    "log_bytes": 1 << 20, "artifact_parts": 8,
    "journal_records": 20000
}

class EvidenceLimit(RuntimeError):
    """Fatal evidence limit; never silently converted to a completed arm."""

def need(ok, code):
    if not ok:
        raise ValueError(code)

def same_type_value(left, right):
    if type(left) is not type(right):
        return False
    if type(left) is dict:
        return left.keys() == right.keys() and all(same_type_value(left[k], right[k]) for k in left)
    if type(left) in (tuple, list):
        return len(left) == len(right) and all(same_type_value(a,b) for a,b in zip(left,right))
    return left == right

def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def json_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")

def loads(raw):
    need(type(raw) is bytes and len(raw) <= RESOURCE["file_bytes"], "JSON_SIZE")
    def pairs(items):
        result = {}
        for k, v in items:
            need(k not in result, "DUPLICATE_JSON_KEY")
            result[k] = v
        return result
    def bad(value):
        raise ValueError("NONFINITE_JSON_" + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)

def relative(name):
    need(type(name) is str and 0 < len(name) <= 240, "RELATIVE_NAME")
    p = PurePosixPath(name)
    need(not p.is_absolute() and str(p) == name and all(v not in ("", ".", "..") for v in p.parts),
         "SAFE_RELATIVE_NAME")
    return name

def safe_path(path):
    p = Path(path)
    need(p.is_absolute() and not p.is_symlink(), "ABSOLUTE_NONLINK")
    for parent in p.parents:
        need(not parent.is_symlink(), "NONLINK_PARENT")
    return p

def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def read(path, expected=None, maximum=None):
    maximum = RESOURCE["file_bytes"] if maximum is None else maximum
    p = safe_path(path)
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= maximum, "REGULAR_SINGLE_LINK_BOUNDED")
        chunks, count = [], 0
        while True:
            block = os.read(fd, min(65536, maximum + 1 - count))
            if not block:
                break
            chunks.append(block); count += len(block)
            need(count <= maximum, "READ_CAP")
        after, named = os.fstat(fd), p.lstat()
        keys = ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode","st_nlink")
        need(all(getattr(before,k)==getattr(after,k)==getattr(named,k) for k in keys),
             "STABLE_INPUT_FILE")
        raw = b"".join(chunks)
        need(len(raw) == before.st_size, "COMPLETE_READ")
        if expected is not None:
            need(same_type_value(digest(raw), expected), "FILE_BYTE_IDENTITY")
        return raw
    finally:
        os.close(fd)

def describe(path, maximum=512 << 20):
    p = safe_path(path)
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= maximum, "RUNTIME_REGULAR_CAP")
        count, h = 0, hashlib.sha256()
        while True:
            block = os.read(fd, 1 << 20)
            if not block: break
            count += len(block); need(count <= maximum, "RUNTIME_READ_CAP"); h.update(block)
        after, named = os.fstat(fd), p.lstat()
        keys = ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode")
        need(all(getattr(before,k)==getattr(after,k)==getattr(named,k) for k in keys)
             and count == before.st_size, "RUNTIME_STABLE_COMPLETE")
        return {"path": str(p), "bytes": count, "sha256": h.hexdigest()}
    finally:
        os.close(fd)

def observed_io(observer, kind, operation, *args, **kwargs):
    if observer is None:
        return operation(*args, **kwargs)
    return observer.run_io(kind, operation, *args, **kwargs)

def create(path, raw, maximum=None, observer=None):
    maximum = RESOURCE["file_bytes"] if maximum is None else maximum
    need(type(raw) is bytes and len(raw) <= maximum, "CREATE_BOUNDED_BYTES")
    p = safe_path(path)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            written = observed_io(observer, "named_write", os.write, fd, view)
            need(written > 0, "WRITE_PROGRESS")
            view = view[written:]
        observed_io(observer, "named_fsync", os.fsync, fd)
    finally:
        os.close(fd)
    observed_io(observer, "named_dir_fsync", fsync_dir, p.parent)
    need(observed_io(observer, "named_readback", read, p, maximum=maximum) == raw,
         "EXACT_DURABLE_READBACK")
    return digest(raw)

def source_check(package, freeze, verify=True):
    need(str(safe_path(package)) == PERSISTENT_PACKAGE, "EXACT_PERSISTENT_PACKAGE")
    need(freeze["schema"] == "hepta.same12.source-freeze.v5"
         and freeze["execution_id"] == KEY, "SOURCE_FREEZE_IDENTITY")
    files = freeze["files"]
    need(type(files) is dict and 1 <= len(files) <= 96, "SOURCE_COUNT")
    found = {}
    for name, expected in sorted(files.items()):
        relative(name)
        raw = read(Path(package)/name, expected if verify else None)
        found[name] = digest(raw)
    return found

def storage_observation(package):
    need(str(safe_path(package)) == PERSISTENT_PACKAGE, "FIXED_PERSISTENT_ROG_STORAGE")
    value = os.statvfs(package)
    return {"package": PERSISTENT_PACKAGE, "private_input_root": PERSISTENT_INPUT_ROOT,
            "artifact_root": PERSISTENT_ARTIFACT_ROOT,
            "available_bytes_this_read": value.f_bavail * value.f_frsize,
            "minimum_before_owner_and_worker_bytes": 64 << 20,
            "concurrent_space_reservation_claimed": False,
            "library_checkpoint_uploads_performed_here": False}

def bind(package, config_sha):
    package = safe_path(package)
    storage = storage_observation(package)
    need(storage["available_bytes_this_read"] >= storage["minimum_before_owner_and_worker_bytes"],
         "PERSISTENT_FREE_SPACE_PREFLIGHT")
    cfg_raw = read(package/"EXECUTION_CONFIG.json")
    need(hashlib.sha256(cfg_raw).hexdigest() == config_sha, "CONFIG_PIN")
    cfg = loads(cfg_raw)
    need(cfg["schema"] == "hepta.same12.execution-config.v5" and cfg["execution_id"] == KEY
         and cfg["automatic_retry"] is False and same_type_value(cfg["resources"], RESOURCE),
         "EXACT_EXECUTION_CONFIG")
    root = safe_path(cfg["private_input_root"])
    need(str(package) == PERSISTENT_PACKAGE and str(root) == PERSISTENT_INPUT_ROOT
         and str(safe_path(cfg["artifact_root"])) == PERSISTENT_ARTIFACT_ROOT,
         "PERSISTENT_RUN_AND_ARTIFACT_PATHS")
    need(set(p.name for p in root.iterdir()) == set(INPUT_NAMES), "EXACT_FIVE_PRIVATE_INPUTS")
    need(set(cfg["inputs"]) == set(INPUT_NAMES), "EXACT_INPUT_DESCRIPTORS")
    inputs = {name: read(root/name, cfg["inputs"][name]) for name in INPUT_NAMES}
    need(sum(len(v) for v in inputs.values()) <= 4*MIB, "SELF_PRIVATE_INPUT_TOTAL")
    need(digest(inputs["ORIGINAL_STAGE_A.zip"]) == ORIGINAL_ARCHIVE, "ORIGINAL_TRAIN_ARCHIVE")
    freeze_raw = read(package/"SOURCE_FREEZE.json")
    need(hashlib.sha256(freeze_raw).hexdigest() == cfg["source_freeze_sha256"], "FREEZE_PIN")
    freeze = loads(freeze_raw)
    before = source_check(package, freeze)
    admission = loads(inputs["ROOT_ADMISSION.json"])
    review = loads(inputs["FINAL_SOURCE_REVIEW.json"])
    runtime = loads(inputs["RUNTIME_EXPECTED.json"])
    need(admission["schema"] == "hepta.same12.root-admission.v5"
         and admission["execution_id"] == KEY and admission["mode"] == "science"
         and admission["scientific_execution_admitted"] is True
         and admission["source_freeze_sha256"] == cfg["source_freeze_sha256"]
         and admission["source_review_sha256"] == hashlib.sha256(inputs["FINAL_SOURCE_REVIEW.json"]).hexdigest()
         and admission["runtime_expected_sha256"] == hashlib.sha256(inputs["RUNTIME_EXPECTED.json"]).hexdigest()
         and admission["entry_source_sha256"] == cfg["entry_source_sha256"], "ROOT_ONLY_ADMISSION")
    need(review["schema"] == "hepta.same12.final-source-review.v5"
         and review["review_pass"] is True
         and review["source_freeze_sha256"] == cfg["source_freeze_sha256"]
         and review["entry_source_sha256"] == cfg["entry_source_sha256"], "FINAL_REVIEW_BINDING")
    need(runtime["schema"] == "hepta.same12.runtime-expected.v5"
         and runtime["qualified_by_root"] is True, "ROOT_RUNTIME_QUALIFICATION")
    need(type(cfg["external_owner"]) is dict
         and cfg["external_owner"]["kind"] == "ROOT_REVIEWED_LOCAL_TIMEOUT"
         and cfg["external_owner"]["success_seconds"] == RESOURCE["external_success_seconds"]
         and cfg["external_owner"]["cleanup_seconds"] == RESOURCE["external_cleanup_seconds"]
         and same_type_value(admission["external_owner"], cfg["external_owner"]),
         "ROOT_REVIEWED_EXTERNAL_OWNER_BINDING")
    need(same_type_value(digest(read(cfg["entry_path"], maximum=262144)),
                         freeze["files"]["source/entry.py"])
         and cfg["entry_source_sha256"] == freeze["files"]["source/entry.py"]["sha256"]
         and cfg["entry_source_bytes"] == freeze["files"]["source/entry.py"]["bytes"],
         "EXACT_FROZEN_ENTRY")
    metadata_raw = read(package/"metadata_once/RESULT.private.json")
    need(hashlib.sha256(metadata_raw).hexdigest() == admission["metadata_result_sha256"],
         "ACTUAL_METADATA_RESULT_PIN")
    metadata = loads(metadata_raw)
    need(metadata["schema"] == "hepta.same12.metadata-result.v5"
         and metadata["execution_id"] == KEY and metadata["metadata_pass"] is True
         and metadata["source_freeze"] == digest(freeze_raw)
         and metadata["runtime"]["stable_identity"] == runtime["stable_identity"]
         and metadata["runtime"]["observed_file_manifest"] == runtime["observed_file_manifest"],
         "SAME_ACTUAL_METADATA_RUNTIME_BINDING")
    request_raw = read(package/"ROOT_EXTERNAL_REQUEST.json")
    need(hashlib.sha256(request_raw).hexdigest() == cfg["external_owner"]["request_sha256"],
         "EXTERNAL_REQUEST_ORIGINAL_BYTES")
    request = loads(request_raw)
    need(request["execution_id"] == KEY and same_type_value(
         {k:v for k,v in cfg["external_owner"].items() if k != "request_sha256"},
         request["external_owner"]), "EXACT_EXTERNAL_OWNER_FIELDS")
    timeout_descriptor = cfg["external_owner"]["timeout_binary"]
    need(same_type_value(describe(timeout_descriptor["path"], maximum=32<<20),
                         timeout_descriptor), "EXTERNAL_TIMEOUT_BINARY_PIN")
    verify_source_package(package, freeze_raw, freeze, inputs["SOURCE_PACKAGE.zip"])
    return cfg, inputs, freeze, before, admission, runtime

def verify_source_package(package, freeze_raw, freeze, raw_zip):
    import io
    import zipfile
    need(len(raw_zip) <= MIB, "SOURCE_ZIP_ONE_MIB")
    with zipfile.ZipFile(io.BytesIO(raw_zip)) as archive:
        names = archive.namelist()
        expected = set(freeze["files"]) | {"SOURCE_FREEZE.json"}
        need(len(names) == len(set(names)) and set(names) == expected, "EXACT_SOURCE_ZIP_MEMBERS")
        total = 0
        for item in archive.infolist():
            relative(item.filename)
            mode = item.external_attr >> 16
            need(not item.is_dir() and stat.S_ISREG(mode) and stat.S_IMODE(mode) == 0o600
                 and item.file_size <= RESOURCE["file_bytes"], "REGULAR_FROZEN_ZIP_SOURCE")
            total += item.file_size
            need(total <= 3*MIB, "SOURCE_ZIP_DECOMPRESSED_CAP")
            raw = archive.read(item)
            target = freeze_raw if item.filename == "SOURCE_FREEZE.json" else read(
                Path(package)/item.filename, freeze["files"][item.filename])
            need(raw == target, "SOURCE_ZIP_EXACT_ORIGINAL_BYTES")
    return {"members": len(names), "bytes": total, "all_original_bytes_equal": True}

class TaskLoader(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Compile exactly frozen source bytes; no unbound task pyc import."""
    def __init__(self, package, freeze, observations):
        self.package, self.freeze, self.observations = Path(package), freeze, observations
    def locate(self, name):
        if name == "same12pkg": return "source/__init__.py", True
        if not name.startswith("same12pkg."): return None
        tail = name[len("same12pkg."):].replace(".", "/")
        direct = "source/"+tail+".py"
        nested = "source/"+tail+"/__init__.py"
        if direct in self.freeze["files"]: return direct, False
        if nested in self.freeze["files"]: return nested, True
        raise ImportError("UNFROZEN_TASK_MODULE_"+name)
    def find_spec(self, fullname, path=None, target=None):
        found = self.locate(fullname)
        if found is None: return None
        return importlib.util.spec_from_loader(fullname, self, is_package=found[1])
    def create_module(self, spec): return None
    def exec_module(self, module):
        relative_path, is_package = self.locate(module.__name__)
        need(relative_path not in ("source/control.py", "source/run_worker.py",
             "source/run_owner.py", "source/runtime_probe.py", "source/archive_parts.py",
             "source/entry.py", "source/prepare_local.py"),
             "TASK_IMPORT_CANNOT_REENTER_CONTROLLER")
        raw = read(self.package/relative_path, self.freeze["files"][relative_path])
        module.__file__ = str(self.package/relative_path)
        if is_package: module.__path__ = [str((self.package/relative_path).parent)]
        self.observations.append({"module": module.__name__, "path": relative_path, **digest(raw)})
        exec(compile(raw, module.__file__, "exec"), module.__dict__)

class Evidence:
    def __init__(self, root, encoder, observer=None):
        self.root, self.encoder = safe_path(root), encoder
        self.observer = observer
        need(self.root.is_dir(), "CREATED_EVIDENCE_DIRECTORY")
        self.bytes = self.files = self.ordinal = self.chunk = self.journal_bytes = 0
        self.fd = None
        self.written = {}

    def _reserve(self, extra, new_file=False):
        need(type(extra) is int and extra >= 0 and type(new_file) is bool,
             "EXACT_NONNEGATIVE_EVIDENCE_RESERVATION")
        if self.bytes + extra > RESOURCE["science_total_bytes"]:
            raise EvidenceLimit("SCIENCE_TOTAL_BYTES")
        if self.files + int(new_file) > RESOURCE["science_files"]:
            raise EvidenceLimit("SCIENCE_FILE_COUNT")

    def _charge(self, extra, new_file=False):
        # Charge the full attempted write before open/write. No refunds or retries.
        # On IO failure these are conservative bounds, not a physical inventory.
        self._reserve(extra, new_file)
        self.bytes += extra
        self.files += int(new_file)

    def save_bytes(self, name, raw):
        relative(name); need("/" not in name, "FLAT_SCIENCE_MEMBER")
        need(type(raw) is bytes and len(raw) <= RESOURCE["science_file_bytes"], "SCIENCE_MEMBER_SIZE")
        self._charge(len(raw), True)
        result = create(self.root/name, raw, RESOURCE["science_file_bytes"], self.observer)
        self.written[name] = result
        return result

    def save(self, name, value):
        return self.save_bytes(name, self.encoder(value))

    def _close_journal(self):
        if self.fd is not None:
            fd, self.fd = self.fd, None
            try:
                observed_io(self.observer, "journal_close_fsync", os.fsync, fd)
            finally:
                os.close(fd)
            observed_io(self.observer, "journal_dir_fsync", fsync_dir, self.root)
            name = "JOURNAL_%03d.private.jsonl" % self.chunk
            self.written[name] = digest(observed_io(
                self.observer, "journal_readback", read,
                self.root/name, maximum=RESOURCE["science_file_bytes"]))

    def emit(self, kind, payload):
        if self.ordinal >= RESOURCE["journal_records"]:
            raise EvidenceLimit("JOURNAL_RECORD_LIMIT")
        need(type(kind) is str and type(payload) is dict, "JOURNAL_EVENT_SCHEMA")
        raw = self.encoder({"ordinal": self.ordinal+1, "kind": kind,
                            "at_monotonic_ns": time.monotonic_ns(), "payload": payload})
        need(len(raw) <= RESOURCE["science_file_bytes"], "ONE_JOURNAL_RECORD_SIZE")
        new_chunk = self.fd is None or self.journal_bytes+len(raw) > RESOURCE["science_file_bytes"]
        self._reserve(len(raw), new_chunk)
        if new_chunk:
            self._close_journal()
        self._charge(len(raw), new_chunk)
        if new_chunk:
            self.chunk += 1; self.journal_bytes = 0
            name = "JOURNAL_%03d.private.jsonl" % self.chunk
            self.fd = os.open(
                self.root/name, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
        view = memoryview(raw)
        while view:
            n = observed_io(self.observer, "journal_write", os.write, self.fd, view)
            need(n > 0, "JOURNAL_WRITE_PROGRESS"); view = view[n:]
        observed_io(self.observer, "journal_fsync", os.fsync, self.fd)
        self.ordinal += 1; self.journal_bytes += len(raw)

    def close(self):
        self._close_journal()
        return {"files": self.files, "bytes": self.bytes, "journal_records": self.ordinal,
                "members": dict(self.written),
                "byte_file_counts": "PRECHARGED_ATTEMPT_BOUNDS; EXACT_ON_ALL_SUCCESS",
                "physical_tail_authority": "FINAL_BOUNDED_TREE_INVENTORY"}

def tree_inventory(root, byte_limit=None, file_limit=None):
    byte_limit = RESOURCE["run_total_bytes"] if byte_limit is None else byte_limit
    file_limit = RESOURCE["run_files"] if file_limit is None else file_limit
    root = safe_path(root)
    result, total = {}, 0
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(), "NO_EVIDENCE_SYMLINK")
        if p.is_dir(): continue
        name = str(p.relative_to(root)); relative(name)
        raw = read(p)
        total += len(raw)
        need(total <= byte_limit and len(result) < file_limit, "FINAL_TREE_SIZE_AND_COUNT")
        result[name] = digest(raw)
    return {"members": result, "files": len(result), "bytes": total}
