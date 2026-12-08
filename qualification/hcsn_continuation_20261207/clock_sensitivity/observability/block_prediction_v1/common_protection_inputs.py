"""One-shot supplement to the unchanged original 32-NPZ byte reader.

The original eight arrays per point are unchanged. Three more exact arrays
come from the SAME verified direction NPZ buffer, never from another fit.
"""
import ast
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import time
import zipfile

import numpy as np

INPUT_BYTES = 29853
INPUT_SHA = "d1f0603e0cc6463fbac5fdc305ccdd26c023790e2fe1634930688f67d12b6a5b"
ADDITIONS = {"lower": ("raw_cholesky_L", (75, 75)),
             "tangent": ("fixed_horizontal_T", (84, 75)),
             "cached_total_gradient": ("original_horizontal_gradient", (75,))}


def original_reader_module():
    specification = importlib.util.spec_from_file_location("frozen_original_gn_reader",
        Path(__file__).with_name("gn_protection_inputs.py"))
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


class CommonProtectionReader:
    def __init__(self, cost, audit):
        self.cost, self.audit = cost, audit
        self.module = original_reader_module()
        self.base = self.module.FrozenDirectionReader(cost, audit)
        self.state, self.index = "NEW", 0
        self.plan = None

    def prepare(self, source):
        if self.state != "NEW":
            raise RuntimeError("common reader preparation is one-shot including failure")
        self.state = "PREPARATION_ATTEMPTED"
        began, cpu = time.perf_counter(), time.process_time()
        try:
            raw = self.base.read(Path(source) / "COMMON_PROTECTION_INPUTS.json", INPUT_BYTES, INPUT_SHA, "metadata")
            self.plan = json.loads(raw)
            if self.plan["schema"] != "hepta.common-protection-gradient-original-inputs.v1" or \
                tuple(p["point"] for p in self.plan["points"]) != self.module.ROSTER:
                raise ValueError("frozen complete supplemental point roster required")
            if self.plan["base_input"]["sha256"] != self.module.INPUT_SHA:
                raise ValueError("supplement cannot replace the original reader contract")
            old = self.base.prepare(source)
            for point, original in zip(self.plan["points"], old["points"]):
                before = original["original_initial"]
                baseline = [before["J"], *before["risk_per_view_family"][0], *before["risk_per_view_family"][1], before["mesh"]]
                if point["original_direction_checkpoint"] != original["checkpoints"]["direction"] or \
                    point["baseline_six_items"] != baseline:
                    raise ValueError("same original K20 point and complete direction checkpoint required")
                desc = {d["alias"]: d for d in point["additional_arrays"]}
                if set(desc) != set(ADDITIONS) or len(point["additional_arrays"]) != 3:
                    raise ValueError("exact supplemental three-array roster required")
                record = self.base.records[point["point"], "direction"]
                for alias, (key, shape) in ADDITIONS.items():
                    original_desc = next(d for d in record["array_index"] if d["key"] == key)
                    if desc[alias] != {"alias": alias, "checkpoint": "direction", **original_desc} or \
                        original_desc["shape"] != list(shape) or original_desc["dtype"] != "float64":
                        raise ValueError("supplement differs from the complete original archived array")
            self.state = "READY_ALL_ORIGINAL_BYTES_VERIFIED"
            return self.plan
        finally:
            self.base.add("common_prepare_wall_seconds_including_base", time.perf_counter() - began)
            self.base.add("common_prepare_CPU_seconds_including_base", time.process_time() - cpu)
            self.audit["common_reader_state"] = self.state

    def load_next(self, retained):
        if self.state != "READY_ALL_ORIGINAL_BYTES_VERIFIED" or self.index >= 8:
            raise RuntimeError("one complete attempt per original point required")
        point = self.plan["points"][self.index]
        self.index += 1  # A failed base or supplemental decode consumes the point.
        self.audit["common_point_decode_attempts"] = self.index
        original = self.base.load_next(retained)
        if original["point"] != point["point"]:
            raise ValueError("original and supplemental point order differ")
        began, cpu = time.perf_counter(), time.process_time()
        try:
            for desc in point["additional_arrays"]:
                alias = desc["alias"]
                key, shape = ADDITIONS[alias]
                self.base.add("selected_array_attempts", 1)
                buffer = self.base.payloads[point["point"], "direction"]
                with zipfile.ZipFile(io.BytesIO(buffer)) as archive:
                    with archive.open(key + ".npy") as stream:
                        raw = stream.read(desc["bytes"] + 4109)
                self.base.add("selected_npy_member_bytes_decompressed", len(raw))
                if raw[:6] != b"\x93NUMPY" or raw[6:8] not in (b"\x01\x00", b"\x02\x00"):
                    raise ValueError("bounded original NPY version required")
                start = 10 if raw[6:8] == b"\x01\x00" else 12
                size = struct.unpack("<H" if start == 10 else "<I", raw[8:start])[0]
                if size > 4096 or len(raw) != start + size + desc["bytes"]:
                    raise ValueError("exact complete supplemental NPY length required")
                header = ast.literal_eval(raw[start:start + size].decode("ascii"))
                if header != {"descr": "<f8", "fortran_order": False, "shape": shape}:
                    raise ValueError("supplemental original FP64 C-order shape differs")
                payload = raw[start + size:]
                observed = hashlib.sha256(payload).hexdigest()
                self.base.add("decoded_raw_bytes_hashed", len(payload))
                if observed != desc["raw_sha256"]:
                    raise ValueError("complete original supplemental bytes differ")
                array = np.frombuffer(payload, dtype="<f8").reshape(shape).copy(order="C")
                retained[alias] = array
                self.base.add("decoded_arrays", 1)
                self.base.add("decoded_raw_array_bytes_supplement", array.nbytes)
                self.base.add("decoded_raw_bytes", array.nbytes)
                self.base.add("decoded_supervised_cache_positions_excluding_r", array.size)
                self.base.add("input_finite_check_positions", array.size)
                self.audit["decoded_arrays"].append({"point": point["point"], "alias": alias,
                    "key": key, "shape": list(shape), "dtype": array.dtype.str,
                    "raw_bytes": array.nbytes, "raw_sha256": observed})
                if not np.isfinite(array).all():
                    raise ArithmeticError("supplemental original array is nonfinite")
            for array in retained.values():
                array.flags.writeable = False
            return point, original
        finally:
            self.base.add("supplement_decode_wall_seconds", time.perf_counter() - began)
            self.base.add("supplement_decode_CPU_seconds", time.process_time() - cpu)
            self.audit["common_point_decode_attempts"] = self.index
