"""Create-only full-state capsules. External research pins do not grant CURRENT."""
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import struct
import time

import numpy as np

from kinetic_state import KineticState, SCHEMA as STATE_SCHEMA
from kinetic_state_values import bits_equal, digest, records
from original_cut import FILES, decoded

SCHEMA = "hepta.complete-native-kinetic-capsule.v1"
ORIGINALS = {"ORIGIN-ANCHOR.json": "ANCHOR.json", "ORIGIN-CONTRACT.json": "capsule/CONTRACT.json",
    "ORIGIN-MANIFEST.json": "capsule/MANIFEST.json"}
MEMBERS = {*ORIGINALS, "CONTRACT.json", "arrays.npz"}
MAX_FILE = 8 * 1024 * 1024


def empty_capsule_cost():
    return {name: 0 for name in ("read_bytes", "written_bytes", "decoded_arrays", "decoded_array_bytes",
        "source_bytes", "array_hash_bytes", "save_attempts", "restore_attempts", "save_seconds",
        "save_cpu_seconds", "restore_seconds", "restore_cpu_seconds")}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def parsed(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate capsule JSON key")
            result[key] = value
        return result
    def invalid(value):
        raise ValueError("nonfinite capsule JSON constant: " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def read_file(path, cost):
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as handle:
        before = os.fstat(handle.fileno())
        if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= MAX_FILE:
            raise ValueError("bounded regular capsule file required")
        raw = handle.read(MAX_FILE + 1)
        cost["read_bytes"] += len(raw)
        after = os.fstat(handle.fileno())
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        if any(getattr(before, field) != getattr(after, field) for field in fields) or len(raw) != before.st_size:
            raise ValueError("capsule file changed while read")
        return raw


def write_file(path, raw, cost):
    with path.open("xb") as handle:
        count = handle.write(raw)
        cost["written_bytes"] += count
        if count != len(raw):
            raise OSError("partial capsule file write")
        handle.flush()
        os.fsync(handle.fileno())


def source_check(root, expected, cost):
    root = Path(root).resolve(strict=True)
    if not isinstance(expected, dict) or not expected:
        raise ValueError("complete frozen source manifest required")
    for name, identity in sorted(expected.items()):
        path = (root / name).resolve(strict=True)
        if not path.is_relative_to(root):
            raise ValueError("capsule source escaped the frozen snapshot")
        raw = path.read_bytes()
        cost["source_bytes"] += len(raw)
        if sha(raw) != identity:
            raise ValueError("capsule numerical source differs: " + name)


def save(directory, state, source_root, source_pins, capture, state_cost, cost):
    began, cpu = time.perf_counter(), time.process_time()
    cost["save_attempts"] += 1
    try:
        source_check(source_root, source_pins, cost)
        metadata, arrays = state.snapshot(state_cost)
        capture.update({"saved__" + name: value for name, value in arrays.items()})
        original = metadata.pop("original_documents")
        directory = Path(directory)
        # No failure handler writes here: an already existing directory is
        # rejected without touching any previous run's records.
        directory.mkdir(parents=True, exist_ok=False)
        for filename, member in ORIGINALS.items():
            body = original[member]
            if len(body) != FILES[member][0] or sha(body) != FILES[member][1]:
                raise ValueError("complete original document identity")
            write_file(directory / filename, body, cost)
        contract = {"schema": SCHEMA, "state": metadata, "arrays": records(arrays, cost),
            "source_sha256": source_pins, "original_documents": {name: FILES[member][1] for name, member in ORIGINALS.items()},
            "native_authority": "UNANCHORED", "adoption": False, "new_full_head": None}
        contract_raw = encoded(contract)
        capture["serialized_contract_bytes"] = contract_raw
        write_file(directory / "CONTRACT.json", contract_raw, cost)
        with (directory / "arrays.npz").open("xb") as handle:
            try:
                np.savez_compressed(handle, **arrays)
            finally:
                cost["written_bytes"] += handle.tell()
            handle.flush()
            os.fsync(handle.fileno())
        members = {name: read_file(directory / name, cost) for name in sorted(MEMBERS)}
        manifest = {name: {"bytes": len(raw), "sha256": sha(raw)} for name, raw in members.items()}
        manifest_raw = encoded(manifest)
        capture["serialized_manifest_bytes"] = manifest_raw
        write_file(directory / "MANIFEST.json", manifest_raw, cost)
        if read_file(directory / "MANIFEST.json", cost) != manifest_raw:
            raise OSError("capsule manifest durable readback differs")
        receipt = {"schema": SCHEMA, "manifest_sha256": sha(manifest_raw),
            "coordinate_sha256": digest(metadata["state_contract"]), "tick": metadata["tick"],
            "history_digest": metadata["history_digest"], "authority": "UNANCHORED"}
        capture["save_readback_receipt"] = receipt
        descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        source_check(source_root, source_pins, cost)
        # This is an exact immutable research receipt, not a live owner anchor.
        return receipt
    finally:
        cost["save_seconds"] += time.perf_counter() - began
        cost["save_cpu_seconds"] += time.process_time() - cpu


class ColdReader:
    def __init__(self):
        self._attempted = False

    def restore(self, directory, expected, cut, source_root, source_pins, capture, load_cost, state_cost, cost):
        if self._attempted:
            raise RuntimeError("cold reader is one-shot, including failed attempts")
        self._attempted = True
        began, cpu = time.perf_counter(), time.process_time()
        cost["restore_attempts"] += 1
        try:
            if set(expected) != {"schema", "manifest_sha256", "coordinate_sha256", "tick", "history_digest", "authority"} or expected["schema"] != SCHEMA or expected["authority"] != "UNANCHORED":
                raise ValueError("exact external research receipt schema")
            directory = Path(directory)
            source_check(source_root, source_pins, cost)
            manifest_raw = read_file(directory / "MANIFEST.json", cost)
            capture["loaded_manifest_bytes"] = manifest_raw
            if sha(manifest_raw) != expected["manifest_sha256"]:
                raise ValueError("external complete manifest identity")
            manifest = parsed(manifest_raw)
            if set(manifest) != MEMBERS:
                raise ValueError("complete capsule file roster")
            bodies = {}
            for name, identity in manifest.items():
                raw = read_file(directory / name, cost)
                capture["loaded_bytes__" + name] = raw
                if identity != {"bytes": len(raw), "sha256": sha(raw)}:
                    raise ValueError("capsule whole member identity: " + name)
                bodies[name] = raw
            contract = parsed(bodies["CONTRACT.json"])
            if (set(contract) != {"schema", "state", "arrays", "source_sha256", "original_documents", "native_authority", "adoption", "new_full_head"}
                    or contract.get("schema") != SCHEMA or contract.get("source_sha256") != source_pins
                    or contract.get("native_authority") != "UNANCHORED" or contract.get("adoption") is not False
                    or contract.get("new_full_head") is not None):
                raise ValueError("state-only capsule profile/source/authority")
            for name, member in ORIGINALS.items():
                if len(bodies[name]) != FILES[member][0] or sha(bodies[name]) != FILES[member][1]:
                    raise ValueError("original complete provenance document changed")
            if contract["original_documents"] != {name: FILES[member][1] for name, member in ORIGINALS.items()}:
                raise ValueError("original document descriptor roster")
            metadata = contract["state"]
            if (metadata.get("failed") is not None or metadata.get("qualifying_complete_state") is not True
                    or metadata.get("native_authority") != "UNANCHORED"
                    or digest(metadata["state_contract"]) != expected["coordinate_sha256"]
                    or metadata["tick"] != expected["tick"] or metadata["history_digest"] != expected["history_digest"]):
                raise ValueError("state/clock/coordinate qualification differs")
            declaration = metadata["state_contract"]
            if declaration.get("schema") != STATE_SCHEMA:
                raise ValueError("complete native state schema")
            theta = struct.unpack("<d", bytes.fromhex(declaration["clock"]["theta_fp64_le"]))[0]
            arrays = decoded(bodies["arrays.npz"], 96, capture, "cold_arrays", cost)
            if records(arrays, cost) != contract["arrays"]:
                raise ValueError("every cold shape/dtype/raw byte must match")
            result = KineticState.from_cut(cut, declaration["original_context"]["id"], theta, capture, load_cost, state_cost)
            if declaration != result._meta or metadata["static_stamp"] != result._static:
                raise ValueError("clock/axis/parameter profile differs from actual reconstructed operator")
            roster = {"origin." + name for name in result._origin} | {"current." + name for name in result._a} | {"input.history"}
            if set(arrays) != roster or metadata["observed_origin_records"] != result._origin_meta["arrays"]:
                raise ValueError("complete current/original array closure")
            for name, original in result._origin.items():
                if not bits_equal(arrays["origin." + name], original):
                    raise ValueError("original cut state was replaced")
            for name, original in result._a.items():
                value = arrays["current." + name]
                if value.dtype != original.dtype or value.shape != original.shape:
                    raise ValueError("restored complete current state shape")
                if name.startswith(("fast.", "eligibility.", "slow.")):
                    result._a[name] = value.copy()
                    state_cost["copied_bytes"] += value.nbytes
                elif not bits_equal(value, original):
                    raise ValueError("restored static parameter/clock bytes differ")
            history = arrays["input.history"]
            if history.dtype != np.float64 or history.ndim != 3 or not 40 <= history.shape[1] <= 104 or not bits_equal(history[:, :40], result._history):
                raise ValueError("cold continuation replaced the original prefix")
            result._history = history.copy()
            state_cost["copied_bytes"] += history.nbytes
            result._tick, result._history_digest = metadata["tick"], metadata["history_digest"]
            capture.update({"cold_return__" + name: value for name, value in result._a.items()})
            result._admit(state_cost)
            source_check(source_root, source_pins, cost)
            return result
        finally:
            cost["restore_seconds"] += time.perf_counter() - began
            cost["restore_cpu_seconds"] += time.process_time() - cpu
