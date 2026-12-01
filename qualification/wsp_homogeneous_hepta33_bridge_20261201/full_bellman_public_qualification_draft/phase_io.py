"""DRAFT ordinary phase IO for the fixed public Hepta33 qualification.
No subprocess, provider, mathematical oracle, model, retry or cleanup authority.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import time

SCHEMA = "hepta33-integrated-public-owner-protocol-v1"
FROZEN = "FROZEN_FOR_ONE_PUBLIC_RUN"
CASES = ("grid_complete_33", "nongrid_weighted_alias_complete")
ROOT = Path(__file__).absolute().parent.parent
PHASE_STARTED_WALL = time.monotonic()
PHASE_STARTED_CPU = time.process_time()


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")


def parse_json(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=no_duplicates,
                      parse_constant=lambda s: (_ for _ in ()).throw(ValueError("NONFINITE_JSON")))


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def regular(path, cap, expected=None):
    path = Path(path)
    st = path.lstat()
    if path.is_symlink() or not path.is_file() or st.st_size > cap:
        raise ValueError("REGULAR_BOUNDED_FILE")
    with path.open("rb") as handle:
        data = handle.read(cap + 1)
    if len(data) != st.st_size or len(data) > cap:
        raise ValueError("WHOLE_FILE_RETURN")
    observed = pin(data)
    if expected is not None and observed != expected:
        raise ValueError("WHOLE_FILE_PIN")
    return data


def directory_sync(path):
    descriptor = os.open(str(path), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def fresh_directory(path):
    path = Path(path)
    if not path.is_absolute():
        raise ValueError("ABSOLUTE_PHASE_OUTPUT")
    path.mkdir(exist_ok=False)
    directory_sync(path)
    directory_sync(path.parent)
    return path


def save(path, raw, cap):
    if len(raw) > cap:
        raise ValueError("RETURNED_BYTES_CAP_BEFORE_WRITE")
    path = Path(path)
    with path.open("xb", buffering=0) as handle:
        offset = 0
        while offset < len(raw):
            count = handle.write(memoryview(raw)[offset:])
            if not count:
                raise OSError("SHORT_WRITE_WITHOUT_PROGRESS")
            offset += count
        os.fsync(handle.fileno())
    directory_sync(path.parent)
    return pin(raw)


class PhaseBudget:
    def __init__(self):
        self.cpu_limit, self.wall_limit = 5, 15
        self.last = None
        self.checks = 0

    def set_limits(self, limits):
        if set(limits) != {"cpu_seconds", "wall_seconds"}:
            raise ValueError("PHASE_LIMIT_KEYS")
        cpu, wall = limits["cpu_seconds"], limits["wall_seconds"]
        if type(cpu) not in (int, float) or type(wall) not in (int, float):
            raise ValueError("PHASE_LIMIT_TYPES")
        if not math.isfinite(cpu) or not math.isfinite(wall) or not 0 < cpu <= 300 or not 0 < wall <= 600:
            raise ValueError("PHASE_LIMITS")
        self.cpu_limit, self.wall_limit = cpu, wall

    def observed(self):
        return {"process_cpu_seconds": time.process_time() - PHASE_STARTED_CPU,
                "wall_seconds": time.monotonic() - PHASE_STARTED_WALL,
                "includes": "phase_io import completion onward; outer phase wait observes all process cost",
                "children": "none started by this Python phase",
                "final_receipt_write_and_exit_tail": "not measured here; observed by ordinary outer owner"}

    def check(self, stage, record=None):
        self.checks += 1
        self.last = {"stage": stage, "record": record, "checks": self.checks,
                     "observed": self.observed()}
        cost = self.last["observed"]
        if cost["process_cpu_seconds"] > self.cpu_limit or cost["wall_seconds"] > self.wall_limit:
            raise RuntimeError("PYTHON_PHASE_BUDGET")
        return cost


def load_protocol(path, sha256, phase, budget):
    if len(sha256) != 64 or any(c not in "0123456789abcdef" for c in sha256):
        raise ValueError("PROTOCOL_SHA256")
    raw = regular(Path(path), 1 << 20)
    if hashlib.sha256(raw).hexdigest() != sha256:
        raise ValueError("PROTOCOL_WHOLE_SHA256")
    protocol = parse_json(raw)
    if (protocol.get("schema") != SCHEMA or protocol.get("status") != FROZEN
            or protocol.get("source_bindings_complete") is not True
            or protocol.get("artifact_capacity_proof_reviewed") is not True
            or protocol.get("cases") != list(CASES)):
        raise ValueError("UNFROZEN_PUBLIC_QUALIFICATION")
    limits = protocol["python_phase_limits"][phase]
    budget.set_limits(limits)
    sources = protocol.get("source_files")
    if type(sources) is not dict or not sources or len(sources) > 128:
        raise ValueError("SOURCE_MAP")
    required = {
        "full_bellman_public_qualification_draft/phase_io.py",
        "full_bellman_public_qualification_draft/public_fixture.py",
        "full_bellman_public_qualification_draft/prepare_inputs.py",
        "full_bellman_public_qualification_draft/exact_reference.py",
        "full_bellman_public_qualification_draft/wire_readback.py",
        "full_bellman_public_qualification_draft/input_auth.py",
        "full_bellman_public_qualification_draft/reference_cli.py",
        "rn85_fee_public_qualification_draft/reference85.py",
    }
    if not required.issubset(sources):
        raise ValueError("PYTHON_CLOSURE_MISSING")
    total = 0
    for name, expected in sources.items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts or str(relative) != name:
            raise ValueError("SOURCE_RELATIVE_PATH")
        source = ROOT / relative
        if ROOT not in source.resolve().parents:
            raise ValueError("SOURCE_ROOT_ESCAPE")
        data = regular(source, 1 << 20, expected)
        total += len(data)
        if total > 8 << 20:
            raise ValueError("SOURCE_TOTAL_BYTES")
        budget.check("SOURCE_WHOLE_AUTHENTICATION", {"path": name, "pin": expected})
    return protocol, pin(raw)


class Journal:
    """One create-only stream; complete records fsync before a posterior gate."""
    def __init__(self, path, cap, record_cap, budget):
        self.path = Path(path)
        self.handle = self.path.open("xb", buffering=0)
        directory_sync(self.path.parent)
        self.cap, self.record_cap, self.budget = cap, record_cap, budget
        self.offset, self.count = 0, 0
        self.digest = hashlib.sha256()
        self.current = None

    def append(self, tag, value):
        record = {"index": self.count, "tag": tag, "value": value}
        raw = json_bytes(record)
        self.current = {"index": self.count, "tag": tag, "offset": self.offset, "pin": pin(raw),
                        "write_confirmed": 0}
        if len(raw) > self.record_cap or self.offset + len(raw) > self.cap:
            raise ValueError("JOURNAL_CAP")
        while self.current["write_confirmed"] < len(raw):
            p = self.current["write_confirmed"]
            n = self.handle.write(memoryview(raw)[p:])
            if not n:
                raise OSError("JOURNAL_WRITE_NO_PROGRESS")
            self.current["write_confirmed"] += n
            self.digest.update(raw[p:p+n])
            self.offset += n
        os.fsync(self.handle.fileno())
        self.count += 1
        location = {"file": self.path.name, "offset": self.current["offset"], **pin(raw),
                    "record_index": record["index"]}
        # The original record is complete on disk before a time/cost refusal.
        self.budget.check("JOURNAL_RECORD_RETAINED", {
            "file": self.path.name, "offset": self.offset, "records": self.count})
        return location

    def finish(self):
        os.fsync(self.handle.fileno())
        self.handle.close()
        directory_sync(self.path.parent)
        return {"file": self.path.name, "bytes": self.offset, "sha256": self.digest.hexdigest(),
                "records": self.count}

    def close_failed(self):
        if not self.handle.closed:
            self.handle.close()


def load_six_inputs(case_dir, name):
    case_dir = Path(case_dir)
    if not case_dir.is_absolute() or name not in CASES:
        raise ValueError("CASE_INPUT_PATH")
    manifest_raw = regular(case_dir / "INPUT_MANIFEST.json", 16384)
    manifest = parse_json(manifest_raw)
    expected_names = {"CAPSULE.bin", "ROOT_WORDS.bin", "MODEL_DEFINITION.json",
                      "PUBLIC_DEFINITION.json", "INITIAL_CONTROLLER.json"}
    if (manifest.get("schema") != "hepta33-two-public-law-original-bytes-v1"
            or manifest.get("case") != name or set(manifest.get("files", {})) != expected_names
            or manifest.get("synthetic_only") is not True
            or manifest.get("original_checkpoint_or_quality_authority") is not False):
        raise ValueError("PUBLIC_INPUT_MANIFEST")
    files = {n: regular(case_dir / n, 131072, manifest["files"][n]) for n in expected_names}
    files["INPUT_MANIFEST.json"] = manifest_raw
    names = ("MODEL_DEFINITION.json", "PUBLIC_DEFINITION.json", "INITIAL_CONTROLLER.json")
    digest_pins = [hashlib.sha256(files[n]).hexdigest() for n in names]
    if manifest.get("source_pins") != digest_pins:
        raise ValueError("PUBLIC_SOURCE_PINS")
    return files, {"model": bytes.fromhex(digest_pins[0]), "public": bytes.fromhex(digest_pins[1]),
                   "root_state_provenance": bytes.fromhex(digest_pins[2])}
