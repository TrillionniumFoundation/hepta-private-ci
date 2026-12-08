"""Read only the frozen original TRAIN, K20 state and mapped GN directions."""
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

INPUT_SHA = "e47076116b667ca85c5d675cf7324ebd7ce2d9d8a41b8553fccba53bc2d032c5"
INPUT_BYTES = 100939
REMOTE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
ROSTER = tuple(f"{seed}__{model}__{backend}" for seed in (930823, 930827)
    for model in (860201, 860203) for backend in ("hcsn", "ordinary_linear"))
INITIAL = {"original_model__basis": (28, 3), "original_model__heads": (8, 3, 4),
    "original_model__slow": (2, 4), "frozen_units__channel": (28,), "frozen_units__full_scale": (226,),
    "frozen_units__target_scale": (4,), "frozen_units__output_scale": (4,),
    "initial__coefficients": (8, 28, 4), "initial__slow_head": (2, 4),
    "initial__prediction_q": (512, 4), "initial__data_residual_q": (512, 4),
    "initial__mesh_prediction_q": (256, 4), "initial__penalty_parameters": (904,)}


class JointStepReader:
    def __init__(self, cost, audit):
        self.cost, self.audit = cost, audit
        self.state, self.point_index = "NEW", 0
        self.plan, self.payloads, self.records, self.targets = None, {}, {}, {}
        audit.update({"input_reads": [], "decoded_arrays": [], "complete_npz_member_rosters": []})

    def add(self, name, value):
        self.cost[name] = self.cost.get(name, 0) + value

    def read(self, path, pin, kind):
        began, cpu = time.perf_counter(), time.process_time()
        row = {"path": str(path), "kind": kind, "expected": pin, "status": "ATTEMPTED"}
        self.audit["input_reads"].append(row)
        self.add(kind + "_read_attempts", 1)
        try:
            with path.open("rb") as stream:
                raw = stream.read(pin["bytes"] + 1)
            sha = hashlib.sha256(raw).hexdigest()
            self.add(kind + "_bytes_read", len(raw))
            self.add(kind + "_bytes_hashed", len(raw))
            row.update({"observed_bytes": len(raw), "observed_sha256": sha})
            if len(raw) != pin["bytes"] or sha != pin["sha256"]:
                raise ValueError("frozen complete byte identity differs")
            row["status"] = "VERIFIED_COMPLETE_BYTES"
            return raw
        except BaseException as error:
            row.update({"status": "REFUSED", "error": repr(error)})
            raise
        finally:
            row.update({"wall_seconds": time.perf_counter() - began, "CPU_seconds": time.process_time() - cpu})
            self.add(kind + "_read_hash_wall_seconds", row["wall_seconds"])
            self.add(kind + "_read_hash_CPU_seconds", row["CPU_seconds"])

    def zip_roster(self, key, expected=None, count=None):
        with zipfile.ZipFile(io.BytesIO(self.payloads[key])) as archive:
            names = archive.namelist()
        if len(names) != len(set(names)) or any(not n.endswith(".npy") or "/" in n for n in names) or \
                (expected is not None and sorted(names) != sorted(expected)) or \
                (count is not None and len(names) != count):
            raise ValueError("complete frozen NPZ roster differs")
        self.audit["complete_npz_member_rosters"].append({"archive": key, "members": names})

    def prepare(self, source_directory, retained):
        if self.state != "NEW":
            raise RuntimeError("preparation is one-shot including failure")
        self.state = "PREPARATION_ATTEMPTED"
        began, cpu = time.perf_counter(), time.process_time()
        try:
            if sys.byteorder != "little" or (REMOTE / "observability_train_v1").exists():
                raise ValueError("original runtime or UNKNOWN artifact guard differs")
            self.plan = json.loads(self.read(Path(source_directory) / "JOINT_STEP_INPUTS.json",
                {"bytes": INPUT_BYTES, "sha256": INPUT_SHA}, "metadata"))
            if self.plan["schema"] != "hepta.original-GN-joint-finite-step-inputs.v1" or \
                    tuple(p["point"] for p in self.plan["points"]) != ROSTER:
                raise ValueError("complete eight original points required")
            pin = self.plan["original_gn_archive_index"]
            index = json.loads(self.read(Path(pin["remote_path"]), pin, "metadata"))
            members = {m["name"]: m for m in index["members"]}
            if len(members) != len(index["members"]):
                raise ValueError("duplicate complete archive member")
            pin = self.plan["original_gn_results"]
            self.read(Path(pin["remote_path"]), pin, "metadata")
            train = self.plan["train"]
            directory = Path(train["remote_directory"])
            loaded = {name: json.loads(self.read(directory / name, pin, "metadata"))
                for name, pin in train["metadata"].items()}
            if loaded["MANIFEST.json"]["TRAIN.npz"] != train["npz"]["sha256"] or \
                    loaded["RESULTS.json"]["array_count"] != train["complete_array_count"] or \
                    loaded["MANIFEST.json"]["RESULTS.json"] != train["metadata"]["RESULTS.json"]["sha256"]:
                raise ValueError("complete original TRAIN metadata binding")
            self.payloads["TRAIN"] = self.read(directory / "TRAIN.npz", train["npz"], "npz")
            self.zip_roster("TRAIN", count=train["complete_array_count"])
            for point in self.plan["points"]:
                for label, checkpoint in point["checkpoints"].items():
                    directory = Path(checkpoint["remote_directory"])
                    relative = directory.relative_to(REMOTE)
                    if ".." in relative.parts:
                        raise ValueError("original path leaves its frozen root")
                    loaded = {}
                    for name, pin in checkpoint["metadata"].items():
                        member = members[str(relative / name)]
                        if (pin["bytes"], pin["sha256"]) != (member["size"], member["sha256"]):
                            raise ValueError("complete archive checkpoint identity")
                        loaded[name] = json.loads(self.read(directory / name, pin, "metadata"))
                    manifest, record = loaded["MANIFEST.json"], loaded["RECORD.json"]
                    if loaded["INTENT.json"] != checkpoint["original_intent"] or \
                            manifest["intent_sha256"] != checkpoint["metadata"]["INTENT.json"]["sha256"]:
                        raise ValueError("original checkpoint intent")
                    for name in ("INTENT.json", "RECORD.json"):
                        pin = checkpoint["metadata"][name]
                        if manifest["members"][name] != {"bytes": pin["bytes"], "sha256": pin["sha256"]}:
                            raise ValueError("complete original journal chain")
                    pin = checkpoint["npz"]
                    member = members[str(relative / "ARRAYS.npz")]
                    if manifest["members"]["ARRAYS.npz"] != pin or \
                            (pin["bytes"], pin["sha256"]) != (member["size"], member["sha256"]):
                        raise ValueError("original NPZ archive identity")
                    key = point["point"] + "/" + label
                    self.payloads[key] = self.read(directory / "ARRAYS.npz", pin, "npz")
                    self.records[key] = record
                    self.zip_roster(key, [d["key"] + ".npy" for d in record["array_index"]])
                if self.records[point["point"] + "/initial"]["record"]["initial"] != point["original_initial"] or \
                        self.records[point["point"] + "/direction"]["record"]["gradient_dot"] != point["original_gradient_dot"]:
                    raise ValueError("original scalar baseline and direction binding")
            if self.cost["npz_read_attempts"] != 17 or self.cost["npz_bytes_read"] != 28441249:
                raise ValueError("complete original NPZ byte budget")
            for seed, desc in zip((930823, 930827), train["selected_targets"], strict=True):
                if desc["key"] != f"{seed}__target_10":
                    raise ValueError("original target roster")
                self.targets[seed] = self.decode("TRAIN", desc, (64, 4, 4), retained, desc["key"], "target")
            self.state = "READY"
            return self.plan
        finally:
            self.audit["reader_state"] = self.state
            self.add("input_preparation_wall_seconds", time.perf_counter() - began)
            self.add("input_preparation_CPU_seconds", time.process_time() - cpu)

    def decode(self, archive_key, desc, shape, retained, alias, category):
        began, cpu = time.perf_counter(), time.process_time()
        self.add("selected_array_attempts", 1)
        try:
            with zipfile.ZipFile(io.BytesIO(self.payloads[archive_key])) as archive:
                with archive.open(desc["key"] + ".npy") as stream:
                    member = stream.read(desc["bytes"] + 4109)
            self.add("selected_npy_member_bytes_decompressed", len(member))
            if member[:6] != b"\x93NUMPY" or member[6:8] not in (b"\x01\x00", b"\x02\x00"):
                raise ValueError("original NPY v1/v2 required")
            start = 10 if member[6:8] == b"\x01\x00" else 12
            length = struct.unpack("<H" if start == 10 else "<I", member[8:start])[0]
            if length > 4096 or len(member) != start + length + desc["bytes"]:
                raise ValueError("bounded complete NPY member")
            header = ast.literal_eval(member[start:start + length].decode("ascii"))
            if header != {"descr": "<f8", "fortran_order": False, "shape": shape} or \
                    desc["shape"] != list(shape) or desc["dtype"] != "float64":
                raise ValueError("original FP64 C-order shape")
            payload = member[start + length:]
            sha = hashlib.sha256(payload).hexdigest()
            self.add("decoded_raw_bytes_hashed", len(payload))
            if sha != desc["raw_sha256"]:
                raise ValueError("complete original array byte identity")
            value = np.frombuffer(payload, dtype="<f8").reshape(shape).copy(order="C")
            retained[alias] = value
            self.add("decoded_arrays", 1)
            self.add("decoded_bytes", value.nbytes)
            self.add("decoded_" + category + "_positions", value.size)
            self.add("input_finite_check_positions", value.size)
            self.audit["decoded_arrays"].append({"archive": archive_key, "alias": alias, "category": category,
                "key": desc["key"], "shape": list(shape), "bytes": value.nbytes, "raw_sha256": sha})
            if not np.isfinite(value).all():
                raise ArithmeticError("original finite array required; no replacement")
            return value
        finally:
            self.add("input_decode_wall_seconds", time.perf_counter() - began)
            self.add("input_decode_CPU_seconds", time.process_time() - cpu)

    def load_next(self, retained):
        if self.state != "READY" or self.point_index >= 8:
            raise RuntimeError("fixed original point can be attempted only once")
        point = self.plan["points"][self.point_index]
        self.point_index += 1
        descriptors = {(d["checkpoint"], d["key"]): d for d in point["selected_arrays"]}
        required = {("initial", k): v for k, v in INITIAL.items()}
        required["direction", "mapped_direction"] = (28, 3)
        if set(descriptors) != set(required) or len(descriptors) != 14:
            raise ValueError("exact original model/units/output/direction roster")
        for (label, key), shape in required.items():
            archive = point["point"] + "/" + label
            desc = descriptors[label, key]
            original = next(d for d in self.records[archive]["array_index"] if d["key"] == key)
            if any(desc[k] != original[k] for k in ("key", "shape", "dtype", "bytes", "raw_sha256")):
                raise ValueError("selected descriptor differs from complete journal")
            self.decode(archive, desc, shape, retained, key, "supervised_state")
        for dt, desc in zip(("0.025", "0.0125"), point["native_arrays"], strict=True):
            if desc["key"] != point["point"] + "__" + dt + "__aligned":
                raise ValueError("fixed paired native TRAIN views")
            self.decode("TRAIN", desc, (64, 4, 226), retained, "native_" + dt, "native_state")
        return point, self.targets[point["seed"]]
