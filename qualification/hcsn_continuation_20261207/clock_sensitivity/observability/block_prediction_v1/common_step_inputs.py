"""Exact existing K20/target inputs plus the eight sealed common directions."""
import hashlib
import json
import os
from pathlib import Path
import struct
import time

import joint_step_inputs as base

REMOTE, ROSTER = base.REMOTE, base.ROSTER
INPUT_BYTES = 30410
INPUT_SHA = "caf8ca2dd5d6c81904eec174e507f739d7dec5fc0e7e4de47c6f536ce9e0458f"
SHAPES = {"mapped_direction": (28, 3), "six_original_unit_directional_dots": (6,), "raw_machine_dot_guards": (6,)}


class CommonStepReader:
    def __init__(self, cost, audit):
        self.base = base.JointStepReader(cost, audit)
        self.cost, self.audit, self.state = cost, audit, "NEW"
        self.plan = None

    @property
    def point_index(self):
        return self.base.point_index

    def prepare(self, directory, retained):
        if self.state != "NEW":
            raise RuntimeError("complete common input preparation is one-shot, including failure")
        self.state = "PREPARATION_ATTEMPTED"
        began, cpu = time.perf_counter(), time.process_time()
        try:
            if os.path.lexists(REMOTE / "observability_train_v1"):
                raise ValueError("original UNKNOWN output path present, including symlink")
            inherited = self.base.prepare(directory, retained)
            common = json.loads(self.base.read(Path(directory) / "COMMON_STEP_INPUTS.json",
                {"bytes": INPUT_BYTES, "sha256": INPUT_SHA}, "metadata"))
            if common["schema"] != "hepta.sealed-common-direction-joint-finite-step-inputs.v1" or \
                    tuple(point["point"] for point in common["points"]) != ROSTER or \
                    common["old_exact_base_inputs"] != {"bytes": base.INPUT_BYTES, "sha256": base.INPUT_SHA}:
                raise ValueError("fixed original common and baseline input contracts")
            pin = common["common_archive_index"]
            index = json.loads(self.base.read(Path(pin["remote_path"]), pin, "metadata"))
            indexed = {item["name"]: item for item in index["members"]}
            if len(indexed) != len(index["members"]):
                raise ValueError("unique complete original common archive index")
            pin = common["common_results"]
            result = json.loads(self.base.read(Path(pin["remote_path"]), pin, "metadata"))
            member = indexed[str(Path(pin["remote_path"]).relative_to(REMOTE))]
            if (pin["bytes"], pin["sha256"]) != (member["size"], member["sha256"]) or \
                    result["source_commit"] != common["common_source_commit"] or \
                    result["source_manifest_sha256"] != common["common_source_manifest_sha256"] or \
                    not result["all_8_full_support_sequences_completed"] or result["unexpected_stage_failure"] or \
                    not result["original_UNKNOWN_output_absent_after"]:
                raise ValueError("complete unquarantined original direction result required")
            points = []
            for original, sealed, row in zip(inherited["points"], common["points"], result["rows"], strict=True):
                if original["point"] != sealed["point"] or row["point"] != sealed["point"] or \
                        row["status"] != "APPROXIMATE_COMMON_DESCENT_PROPOSAL" or row["completed_support_masks"] != list(range(1, 64)):
                    raise ValueError("same eight points and all 63 preceding original support returns")
                path = Path(sealed["remote_directory"])
                relative = path.relative_to(REMOTE)
                if ".." in relative.parts:
                    raise ValueError("original common directory escapes root")
                loaded = {}
                for name, pin in sealed["metadata"].items():
                    member = indexed[str(relative / name)]
                    if (pin["bytes"], pin["sha256"]) != (member["size"], member["sha256"]):
                        raise ValueError("original common checkpoint metadata identity")
                    loaded[name] = json.loads(self.base.read(path / name, pin, "metadata"))
                record, manifest, post = loaded["RECORD.json"], loaded["MANIFEST.json"], loaded["POST.json"]
                if loaded["INTENT.json"] != sealed["original_intent"] or \
                        loaded["INTENT.json"]["source_commit"] != common["common_source_commit"] or \
                        loaded["INTENT.json"]["source_manifest_sha256"] != common["common_source_manifest_sha256"] or \
                        (loaded["INTENT.json"]["point"], loaded["INTENT.json"]["stage"]) != (sealed["point"], "final_direction") or \
                        manifest["intent_sha256"] != sealed["metadata"]["INTENT.json"]["sha256"] or \
                        post["checkpoint"] != sealed["original_final_post"]["checkpoint"] or \
                        post["checkpoint"]["manifest_sha256"] != sealed["metadata"]["MANIFEST.json"]["sha256"] or \
                        row["checkpoints"][-1] != sealed["original_final_post"] or \
                        post["previous"] != loaded["INTENT.json"]["previous"] or \
                        record["record"]["original_previous"] != loaded["INTENT.json"]["previous"] or \
                        post["status"] != record["record"]["status"] or \
                        record["record"]["selected_mask"] != sealed["selected_support_mask"] or \
                        record["record"]["status"] != "APPROXIMATE_COMMON_DESCENT_PROPOSAL":
                    raise ValueError("original direction intent, complete return and post-event binding")
                for name in ("INTENT.json", "RECORD.json"):
                    if manifest["members"][name] != sealed["metadata"][name]:
                        raise ValueError("original common journal member bytes")
                member = indexed[str(relative / "ARRAYS.npz")]
                if manifest["members"]["ARRAYS.npz"] != sealed["npz"] or \
                        sealed["npz"] != {"bytes": member["size"], "sha256": member["sha256"]}:
                    raise ValueError("whole original common NPZ identity")
                key = sealed["point"] + "/common_direction"
                self.base.payloads[key] = self.base.read(path / "ARRAYS.npz", sealed["npz"], "npz")
                self.base.records[key] = record
                self.base.zip_roster(key, [item["key"] + ".npy" for item in record["array_index"]])
                points.append({**original, "common_direction_evidence": sealed, "common_gradient_dot": sealed["common_gradient_dot"]})
            if self.cost["npz_read_attempts"] != 25 or self.cost["npz_bytes_read"] != common["complete_npz_bytes"]:
                raise ValueError("fixed whole baseline/common NPZ read budget")
            if self.cost["metadata_read_attempts"] != 88 or self.cost["metadata_bytes_read"] != 11186058:
                raise ValueError("fixed complete baseline/common metadata read budget")
            self.plan = {"schema": "hepta.common-direction-finite-step-composed-inputs.v1", "points": points,
                "common": common, "original": inherited}
            self.state = "READY"
            return self.plan
        finally:
            self.audit["common_reader_state"] = self.state
            self.base.add("common_preparation_wall_seconds_including_base", time.perf_counter() - began)
            self.base.add("common_preparation_CPU_seconds_including_base", time.process_time() - cpu)

    def load_next(self, retained):
        if self.state != "READY" or self.point_index >= 8:
            raise RuntimeError("fixed common point cannot be retried")
        point = self.plan["points"][self.point_index]
        original, target = self.base.load_next(retained)
        if original["point"] != point["point"]:
            raise ValueError("same original point consumption")
        key = point["point"] + "/common_direction"
        descriptors = {item["key"]: item for item in point["common_direction_evidence"]["selected_arrays"]}
        if set(descriptors) != set(SHAPES) or len(descriptors) != 3:
            raise ValueError("exact three common arrays required")
        original_descriptors = {item["key"]: item for item in self.base.records[key]["array_index"]}
        for name, shape in SHAPES.items():
            if descriptors[name] != original_descriptors[name]:
                raise ValueError("common descriptor differs from complete original record")
            self.base.decode(key, descriptors[name], shape, retained, "common_" + name, "common_supervised_direction")
        dots, guards = retained["common_six_original_unit_directional_dots"], retained["common_raw_machine_dot_guards"]
        self.base.add("common_admission_scalar_positions", 12)
        if not ((dots < guards) & (guards < 0)).all() or struct.pack("<d", float(dots[0])) != struct.pack("<d", point["common_gradient_dot"]):
            raise ValueError("same exact original approximate descent scalars, without regeneration")
        return point, target

    def postcheck(self, point, retained):
        began, cpu = time.perf_counter(), time.process_time()
        try:
            for descriptor in point["common_direction_evidence"]["selected_arrays"]:
                raw = retained["common_" + descriptor["key"]].tobytes(order="C")
                self.base.add("common_direction_postcheck_bytes_hashed", len(raw))
                if len(raw) != descriptor["bytes"] or hashlib.sha256(raw).hexdigest() != descriptor["raw_sha256"]:
                    raise ValueError("sealed direction changed during finite trials")
        finally:
            self.base.add("common_direction_postcheck_wall_seconds", time.perf_counter() - began)
            self.base.add("common_direction_postcheck_CPU_seconds", time.process_time() - cpu)
