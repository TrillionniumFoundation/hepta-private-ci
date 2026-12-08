"""One-shot reader for the frozen, existing eight-direction diagnostic inputs.

No fit, objective, direction or matrix contraction is implemented here.
All array bytes come from the same buffers whose complete NPZ hashes passed.
"""
import ast
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import time
import zipfile

import numpy as np

INPUT_SHA = "d17a35a109ba0846d2c2afddee20a3210061d426117533a2203d9d30ef20cc6d"
INPUT_BYTES = 297432
REMOTE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
ROSTER = tuple(f"{seed}__{model}__{backend}" for seed in (930823, 930827)
    for model in (860201, 860203) for backend in ("hcsn", "ordinary_linear"))
SPECS = {
    "Qa": ("curvature", "a_QR_return_0", (994, 26)),
    "r": ("curvature", "r", (3976,)),
    "Fh": ("qr", "F_T", (3976, 75)),
    "Ch": ("qr", "QaT_Fh_reshaped", (26, 300)),
    "Dh": ("qr", "Tt_D", (75, 104)),
    "direction": ("direction", "capped_direction", (75,)),
    "target_scale": ("initial", "frozen_units__target_scale", (4,)),
    "output_scale": ("initial", "frozen_units__output_scale", (4,)),
}


class FrozenDirectionReader:
    def __init__(self, cost, audit):
        self.cost, self.audit = cost, audit
        self.state, self.point_index = "NEW", 0
        self.plan, self.payloads, self.records = None, {}, {}
        audit["input_reads"] = []
        audit["decoded_arrays"] = []

    def add(self, name, value):
        self.cost[name] = self.cost.get(name, 0) + value

    def read(self, path, expected_bytes, expected_sha, kind):
        began = time.perf_counter()
        entry = {"path": str(path), "kind": kind, "expected_bytes": expected_bytes,
            "expected_sha256": expected_sha, "status": "ATTEMPTED"}
        self.audit["input_reads"].append(entry)
        self.add(f"{kind}_read_attempts", 1)
        try:
            # Read at most the known complete object's length plus one byte.
            # A replaced, larger object is refused rather than read unboundedly.
            with path.open("rb") as stream:
                raw = stream.read(expected_bytes + 1)
            actual_sha = hashlib.sha256(raw).hexdigest()
            entry.update({"observed_bytes": len(raw), "observed_sha256": actual_sha,
                "observed_prefix_only_if_oversized": len(raw) > expected_bytes})
            self.add(f"{kind}_bytes_read", len(raw))
            self.add(f"{kind}_bytes_hashed", len(raw))
            if len(raw) != expected_bytes or actual_sha != expected_sha:
                raise ValueError("complete frozen input byte identity differs")
            entry["status"] = "VERIFIED_COMPLETE_BYTES"
            return raw
        except BaseException as error:
            entry.update({"status": "REFUSED", "error_type": type(error).__name__, "error": str(error)})
            raise
        finally:
            entry["seconds"] = time.perf_counter() - began
            self.add(f"{kind}_read_and_hash_seconds", entry["seconds"])

    def prepare(self, source_directory):
        if self.state != "NEW":
            raise RuntimeError("reader preparation is one-shot including failure")
        self.state = "PREPARATION_ATTEMPTED"
        began, cpu = time.perf_counter(), time.process_time()
        try:
            if sys.byteorder != "little":
                raise ValueError("original little-endian runtime required")
            raw = self.read(Path(source_directory) / "GN_DIRECTION_PROTECTION_INPUTS.json",
                INPUT_BYTES, INPUT_SHA, "metadata")
            self.plan = json.loads(raw)
            if self.plan["schema"] != "hepta.original-GN-protection-direction-plan-inputs.v1" or \
                tuple(point["point"] for point in self.plan["points"]) != ROSTER:
                raise ValueError("complete frozen eight-point roster required")
            indices = {}
            for phase, pin in self.plan["original_archive_indices"].items():
                path = REMOTE / Path(pin["path"]).parts[-2] / "INDEX.json"
                index = json.loads(self.read(path, pin["bytes"], pin["sha256"], "metadata"))
                indices[phase] = {item["name"]: item for item in index["members"]}
                if len(indices[phase]) != len(index["members"]):
                    raise ValueError("duplicate original archive member")
            for point in self.plan["points"]:
                for label, checkpoint in point["checkpoints"].items():
                    directory = Path(checkpoint["remote_directory"])
                    relative = directory.relative_to(REMOTE)
                    if ".." in relative.parts:
                        raise ValueError("frozen original path leaves its run root")
                    loaded = {}
                    for name in ("MANIFEST.json", "INTENT.json", "RECORD.json"):
                        pin = checkpoint["metadata"][name]
                        prior = indices[checkpoint["phase"]][str(relative / name)]
                        if (pin["bytes"], pin["sha256"]) != (prior["size"], prior["sha256"]):
                            raise ValueError("checkpoint metadata differs from complete archive")
                        loaded[name] = json.loads(self.read(directory / name, pin["bytes"], pin["sha256"], "metadata"))
                    manifest = loaded["MANIFEST.json"]
                    if loaded["INTENT.json"] != checkpoint["original_intent"] or \
                        manifest["intent_sha256"] != checkpoint["metadata"]["INTENT.json"]["sha256"]:
                        raise ValueError("original intent differs")
                    for name in ("INTENT.json", "RECORD.json"):
                        pin = checkpoint["metadata"][name]
                        if manifest["members"][name] != {"sha256": pin["sha256"], "bytes": pin["bytes"]}:
                            raise ValueError("original journal chain differs")
                    npz = checkpoint["npz"]
                    prior = indices[checkpoint["phase"]][str(relative / "ARRAYS.npz")]
                    if manifest["members"]["ARRAYS.npz"] != npz or \
                        (npz["bytes"], npz["sha256"]) != (prior["size"], prior["sha256"]):
                        raise ValueError("original complete NPZ pin differs")
                    key = point["point"], label
                    self.payloads[key] = self.read(directory / "ARRAYS.npz", npz["bytes"], npz["sha256"], "npz")
                    self.records[key] = loaded["RECORD.json"]
                    with zipfile.ZipFile(io.BytesIO(self.payloads[key])) as archive:
                        wanted = [item["key"] + ".npy" for item in self.records[key]["array_index"]]
                        if len(wanted) != len(set(wanted)) or sorted(archive.namelist()) != sorted(wanted):
                            raise ValueError("full NPZ roster differs; no unlisted member accepted")
            if self.cost["npz_read_attempts"] != 32 or self.cost["npz_bytes_read"] != 48806968:
                raise ValueError("fixed original NPZ verification budget differs")
            self.state = "READY_ALL_ORIGINAL_BYTES_VERIFIED"
            return self.plan
        finally:
            self.add("input_preparation_wall_seconds", time.perf_counter() - began)
            self.add("input_preparation_CPU_seconds", time.process_time() - cpu)
            self.audit["reader_state"] = self.state

    def load_next(self, retained):
        if self.state != "READY_ALL_ORIGINAL_BYTES_VERIFIED" or self.point_index >= len(ROSTER):
            raise RuntimeError("original point can be decoded only once in fixed order")
        point = self.plan["points"][self.point_index]
        self.point_index += 1  # Failed decode also consumes this point's attempt.
        began, cpu = time.perf_counter(), time.process_time()
        try:
            descriptors = {item["alias"]: item for item in point["selected_arrays"]}
            if len(descriptors) != 8 or set(descriptors) != set(SPECS):
                raise ValueError("exact eight selected original arrays required")
            for alias, (label, key, shape) in SPECS.items():
                self.add("selected_array_attempts", 1)
                desc = descriptors[alias]
                original = next(item for item in self.records[point["point"], label]["array_index"] if item["key"] == key)
                if desc["checkpoint"] != label or any(desc[name] != original[name]
                    for name in ("key", "shape", "dtype", "bytes", "raw_sha256")):
                    raise ValueError("selected array differs from full original journal")
                with zipfile.ZipFile(io.BytesIO(self.payloads[point["point"], label])) as archive:
                    with archive.open(key + ".npy") as stream:
                        member = stream.read(desc["bytes"] + 4097 + 12)
                self.add("selected_npy_member_bytes_decompressed", len(member))
                if member[:6] != b"\x93NUMPY" or member[6:8] not in (b"\x01\x00", b"\x02\x00"):
                    raise ValueError("frozen NPY v1/v2 header required")
                start = 10 if member[6:8] == b"\x01\x00" else 12
                length = struct.unpack("<H" if start == 10 else "<I", member[8:start])[0]
                if length > 4096 or len(member) != start + length + desc["bytes"]:
                    raise ValueError("bounded complete NPY member required")
                header = ast.literal_eval(member[start:start + length].decode("ascii"))
                if header != {"descr": "<f8", "fortran_order": False, "shape": shape} or \
                    desc["shape"] != list(shape) or desc["dtype"] != "float64":
                    raise ValueError("original FP64 shape dtype C-order differs")
                payload = member[start + length:]
                observed = hashlib.sha256(payload).hexdigest()
                self.add("decoded_raw_bytes_hashed", len(payload))
                if observed != desc["raw_sha256"]:
                    raise ValueError("complete raw array bytes differ")
                array = np.frombuffer(payload, dtype="<f8").reshape(shape).copy(order="C")
                retained[alias] = array  # Preserve the returned array before any later failure.
                self.add("decoded_arrays", 1)
                self.add("decoded_raw_bytes", array.nbytes)
                self.add("input_finite_check_positions", array.size)
                if alias == "r":
                    self.add("decoded_saved_data_residual_positions", 2048)
                    self.add("decoded_saved_other_residual_positions", 1928)
                else:
                    self.add("decoded_supervised_cache_positions_excluding_r", array.size)
                self.audit["decoded_arrays"].append({"point": point["point"], "alias": alias,
                    "key": key, "shape": list(shape), "dtype": array.dtype.str,
                    "raw_bytes": array.nbytes, "raw_sha256": observed})
                if not np.isfinite(array).all():
                    raise ArithmeticError("original array is not finite; no substitute allowed")
            return point
        finally:
            self.add("input_decode_wall_seconds", time.perf_counter() - began)
            self.add("input_decode_CPU_seconds", time.process_time() - cpu)
            self.audit["point_decode_attempts"] = self.point_index
