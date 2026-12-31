"""Isolated CPU extraction through the unmodified pinned Laya loader.

No optimizer, model write, package substitution, service access, or sealed-label
reader. Full execution requires a separately admitted host process.
"""
import time

ENTRY_WALL = time.perf_counter()

import argparse
from contextlib import contextmanager
import gc
import hashlib
import importlib
import importlib.metadata
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import traceback

sys.dont_write_bytecode = True
MIB = 1024*1024
DEPENDENCY_NAMES = ("torch", "laya", "transformers", "tokenizers", "safetensors", "numpy")
FALLBACK_MAX_BYTES = 64*1024
SOURCE_PINS = {
    "__init__.py": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "integrity.py": "85b038abf31b281a6972d48ac2ed96c2124353f47c17316dcdb10b331de01694",
    "tokenizer.py": "23c270172ffa944060cce3bd0b3cda343da119ee16990d938b99b38f49e34770",
    "model.py": "64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d",
    "resident_model.py": "5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb",
    "dataset.py": "bdc75bbfbe2b6d6ff674d36b86ddc5502f263cb5cca7ba3f01fb9cb878fea22b",
}
BASE_ID = "24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7"
DATA_COUNTS = {"training": 32, "protection": 16, "development": 1}
DATA_PINS = {
    "training": "4fbb42cb01cfe474eaf3e1858ccb59ab5125bf3490326bd72e865613adc5ca62",
    "protection": "e27fb274c18065858f77e4e4bed5f2ee25c9dc76983d3c309b4d80ca325e7ffc",
    "development": "d1373a8319e422cb7626ff15ff428d54a77e77cc58bc9552d3559683ae1c2953",
}
BASELINES = {
    "configured_parent": "76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6",
    "latest_retained": "8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a",
}
ROW_FIELDS = {"sample_id", "horizon_sec", "anchor_ms", "state", "question"}
STATE_FIELDS = {"instrument", "anchor_ms", "reference_mid", "horizon_sec", "columns", "quotes", "quantity"}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def parse_json(raw):
    def unique(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON")))


def required_package_versions(execution):
    expected = execution.get("expected_package_versions")
    if type(expected) is not dict or set(expected) != set(DEPENDENCY_NAMES):
        raise ValueError("A complete six-package version lock is required")
    for name, value in expected.items():
        if type(value) is not str or not 1 <= len(value) <= 128 or any(ord(c) <= 32 or ord(c) == 127 for c in value):
            raise ValueError("Invalid frozen package version: "+name)
    return dict(expected)


def admit_package_versions(expected, receipt):
    expected = required_package_versions({"expected_package_versions": expected})
    observed = {}
    receipt.data["dependency_admission"] = {"expected": dict(expected), "observed": observed,
                                             "status": "IN_PROGRESS", "scientific_imports_started": False}
    try:
        for name in DEPENDENCY_NAMES:
            observed[name] = importlib.metadata.version(name)
    except BaseException as error:
        receipt.data["dependency_admission"].update(status="METADATA_UNAVAILABLE", error_type=type(error).__name__)
        raise
    mismatched = [name for name in DEPENDENCY_NAMES if observed[name] != expected[name]]
    if mismatched:
        receipt.data["dependency_admission"].update(status="REJECTED", mismatched=mismatched)
        raise ValueError("Frozen package versions differ: "+",".join(mismatched))
    receipt.data["dependency_admission"]["status"] = "ADMITTED"
    receipt.data["dependency_versions_validated"] = True
    return observed


def pinned_read(path, expected, limit=8*MIB):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("Pinned file is a symlink")
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
            raise ValueError("Pinned input is not a bounded regular file")
        raw = stream.read(limit+1)
        after = os.fstat(stream.fileno())
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    sha = hashlib.sha256(raw).hexdigest()
    if identity(before) != identity(after) or len(raw) > limit or (expected is not None and sha != expected):
        raise ValueError("Pinned bytes or read identity differ")
    return raw, {"sha256": sha, "bytes": len(raw), "path": str(path.resolve())}


class Receipt:
    def __init__(self, output):
        self.output = output
        self.data = {"schema": "pft.actual-row-feature-extraction.v1", "status": "RUNNING",
                     "stages": [], "artifacts": [], "model_loads": 0, "full_forwards": 0,
                     "model_load_attempts": 0, "full_forward_attempts": 0,
                      "validated_model_loads": 0, "validated_full_forwards": 0,
                      "returned_counter_fields": ["model_loads", "full_forwards"],
                      "counter_contract": "attempted, API-returned, and validated are distinct cumulative observations",
                      "dependency_versions_validated": False,
                      "terminal_recording_failed": False, "terminal_fallback_attempted": False,
                     "production_mutated": False, "optimizer_created": False,
                     "development_labels_read": False, "independent_evaluation_qualified": False,
                     "device_contract": "explicit original CPU scientific inference path"}

    @contextmanager
    def stage(self, name):
        start, cpu = time.perf_counter(), time.process_time()
        event = {"name": name, "status": "RUNNING"}
        self.data["stages"].append(event)
        try:
            yield
            event["status"] = "COMPLETED"
        except BaseException:
            event["status"] = "FAILED"
            raise
        finally:
            event.update(wall_seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-cpu)

    def npz(self, filename, arrays):
        import numpy as np
        buffer = io.BytesIO()
        np.savez_compressed(buffer, **arrays)
        raw = buffer.getvalue()
        total = sum(a["bytes"] for a in self.data["artifacts"])
        if len(raw) > 4*MIB or total+len(raw) > 8*MIB-256*1024:
            raise ValueError("Private CPU artifact byte budget exceeded")
        with (self.output/filename).open("xb") as stream:
            stream.write(raw)
        entry = {"name": filename, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                 "arrays": {k: {"shape": list(v.shape), "dtype": str(v.dtype)} for k, v in arrays.items()}}
        self.data["artifacts"].append(entry)
        return entry

    def terminal(self, status, error=None):
        if self.data["terminal_recording_failed"] or self.data["terminal_fallback_attempted"]:
            return False
        self.data["status"] = status
        if error:
            self.data["error"] = error
        usage = resource.getrusage(resource.RUSAGE_SELF)
        self.data["cost"] = {"process_cpu_seconds": usage.ru_utime+usage.ru_stime,
                             "entry_to_terminal_wall_seconds": time.perf_counter()-ENTRY_WALL,
                             "process_peak_rss_bytes": int(usage.ru_maxrss)*1024,
                              "wall_scope": "script entry through terminal snapshot, before encoding/write; parent receipt supplies whole-child startup and shutdown"}
        try:
            raw = canonical(self.data)+b"\n"
            if len(raw) > 256*1024 or sum(a["bytes"] for a in self.data["artifacts"])+len(raw) > 8*MIB:
                raise ValueError("Terminal receipt exceeds total artifact budget")
            with (self.output/"terminal.private.json").open("xb") as stream:
                if stream.write(raw) != len(raw):
                    raise OSError("Short terminal receipt write")
            return True
        except BaseException as write_error:
            self.data["status"] = "TERMINAL_RECORDING_FAILED"
            self.data["terminal_recording_failed"] = True
            self.data["terminal_requested_status"] = status
            self.data["terminal_write_error"] = {"type": type(write_error).__name__, "message": str(write_error)[:512]}
            self.terminal_fallback(status, write_error)
            return False

    def terminal_fallback(self, requested_status, write_error):
        # This transport has a separate bound and does not rewrite a partial file.
        # If stderr also fails, the outer process receipt must retain unknown fields.
        if self.data["terminal_fallback_attempted"]:
            raise RuntimeError("Terminal fallback was already attempted")
        self.data["terminal_fallback_attempted"] = True
        def observed_int(value):
            return value if type(value) is int and 0 <= value < 2**63 else None
        def observed_seconds(value):
            return value if type(value) in (int, float) and math.isfinite(value) and value >= 0 else None
        counter_names = ("model_load_attempts", "model_loads", "validated_model_loads",
                         "full_forward_attempts", "full_forwards", "validated_full_forwards")
        stages = self.data.get("stages", [])
        records = []
        for event in stages[-64:]:
            records.append({"name": str(event.get("name", ""))[:160],
                            "status": str(event.get("status", ""))[:32],
                            "wall_seconds": observed_seconds(event.get("wall_seconds")),
                            "cpu_seconds": observed_seconds(event.get("cpu_seconds"))})
        cost = self.data.get("cost", {})
        fallback = {"schema": "pft.feature-extraction-terminal-fallback.v1",
                    "status": "TERMINAL_RECORDING_FAILED", "requested_status": str(requested_status)[:128],
                    "terminal_file_success": False,
                    "write_error": {"type": type(write_error).__name__[:128], "message": str(write_error)[:512]},
                    "observed_counters": {name: observed_int(self.data.get(name)) for name in counter_names},
                    "cost_snapshot": {"process_cpu_seconds": observed_seconds(cost.get("process_cpu_seconds")),
                                      "entry_to_terminal_wall_seconds": observed_seconds(cost.get("entry_to_terminal_wall_seconds")),
                                      "process_peak_rss_bytes": observed_int(cost.get("process_peak_rss_bytes"))},
                    "stage_count": len(stages), "last_stages": records,
                    "stage_records_omitted": max(0, len(stages)-len(records)),
                    "completed_artifact_count": len(self.data.get("artifacts", [])),
                    "artifact_scope": "completed source-recorded writes only; unrecorded partial files may exist",
                    "observed_extraction_error": {"type": str(self.data.get("error", {}).get("type", ""))[:128],
                                                  "message": str(self.data.get("error", {}).get("message", ""))[:512]},
                    "source_sha256": str(self.data.get("extractor_sha256", ""))[:64],
                    "plan_sha256": str(self.data.get("plan_sha256", ""))[:64],
                    "quality_or_execution_success_claimed": False}
        raw = canonical(fallback)+b"\n"
        while len(raw) > FALLBACK_MAX_BYTES and fallback["last_stages"]:
            fallback["last_stages"] = fallback["last_stages"][len(fallback["last_stages"])//2+1:]
            fallback["stage_records_omitted"] = len(stages)-len(fallback["last_stages"])
            raw = canonical(fallback)+b"\n"
        if len(raw) > FALLBACK_MAX_BYTES:
            raise ValueError("Bounded terminal fallback exceeded its independent limit")
        text = raw.decode("utf-8")
        written = sys.stderr.write(text)
        if written != len(text):
            raise OSError("Short terminal fallback write")
        sys.stderr.flush()


def preflight(plan, receipt):
    if plan.get("schema") != "pft.row-feature-extraction-plan.v1":
        raise ValueError("Unknown extraction plan")
    execution = plan["execution"]
    receipt.data["expected_package_versions"] = required_package_versions(execution)
    if execution["device"] != "cpu" or execution["dtype"] != "float32" or execution["batch_size"] != 1:
        raise ValueError("Only batch-one FP32 CPU scientific extraction is implemented")
    if type(execution["threads"]) is not int or execution["threads"] != 1:
        raise ValueError("One CPU thread is required")
    if type(execution["wall_limit_seconds"]) is not int or execution["wall_limit_seconds"] != 900:
        raise ValueError("The scientific wall limit is exactly 900 seconds")
    if execution.get("extractor_sha256") != receipt.data["extractor_sha256"]:
        raise ValueError("Extractor source differs from the frozen plan")
    source = Path(plan["source_root"])/"learn"/"laya_cell"
    receipt.data["source_identity"] = {}
    for name, sha in SOURCE_PINS.items():
        _, identity = pinned_read(source/name, sha, 256*1024)
        receipt.data["source_identity"][name] = identity
    raw, identity = pinned_read(plan["base_manifest"]["path"], plan["base_manifest"]["sha256"])
    manifest = parse_json(raw)
    if hashlib.sha256(canonical(manifest)).hexdigest() != BASE_ID:
        raise ValueError("Canonical base manifest identity differs")
    receipt.data["base_manifest"] = identity
    rows, raw_inputs, identities, seen = {}, {}, {}, set()
    for role, count in DATA_COUNTS.items():
        spec = plan["datasets"][role]
        if spec["sha256"] != DATA_PINS[role]:
            raise ValueError("Dataset differs from this experiment freeze")
        raw, identities[role] = pinned_read(spec["path"], DATA_PINS[role])
        data = parse_json(raw)
        if not isinstance(data, list) or len(data) != count:
            raise ValueError("Frozen dataset row count differs")
        allowed = ROW_FIELDS | {"target_class", "outcome_receipt_digest", "teacher_probs"} if role == "training" else ROW_FIELDS
        for row in data:
            if not isinstance(row, dict) or set(row) != allowed or set(row["state"]) != STATE_FIELDS:
                raise ValueError("Unexpected fields; protection/development must contain inputs only")
            key = (row["sample_id"], row["horizon_sec"])
            if key in seen:
                raise ValueError("Duplicate construction/protection/development row")
            seen.add(key)
            if set(row["question"]["crit"]) != {str(i) for i in range(7)} or row["question"]["t"] != "choice":
                raise ValueError("Expected seven declared choice options")
            if role == "training" and (type(row["target_class"]) is not int or not 0 <= row["target_class"] < 7):
                raise ValueError("Invalid construction target class")
        rows[role], raw_inputs[role] = data, raw
    receipt.data["input_identity"] = identities
    receipt.data["development_scope"] = "one historical development input overlaps another applied historical training interval; not independent evaluation"
    if set(plan["baselines"]) != set(BASELINES):
        raise ValueError("Both separately loaded frozen baselines are required")
    candidates = {}
    for name, expected in BASELINES.items():
        spec = plan["baselines"][name]
        raw, info = pinned_read(Path(spec["directory"])/"candidate.json", spec["manifest_sha256"])
        candidate = parse_json(raw)
        body = {k: v for k, v in candidate.items() if k != "candidate_id"}
        if candidate.get("candidate_id") != expected or hashlib.sha256(canonical(body)).hexdigest() != expected or candidate.get("base_id") != BASE_ID:
            raise ValueError("Candidate identity differs")
        _, adapter = pinned_read(Path(spec["directory"])/"adapter.safetensors", candidate["adapter_sha256"])
        if candidate.get("price_input_profile", "LEGACY_RAW_CAUSAL_QUOTES_V1") != "LEGACY_RAW_CAUSAL_QUOTES_V1":
            raise ValueError("Only frozen RAW inputs are admitted")
        candidates[name] = candidate
        receipt.data.setdefault("candidate_identity", {})[name] = {"manifest": info, "adapter": adapter, "candidate_id": expected}
    return manifest, rows, raw_inputs, candidates


def collect_panel(cell, tokenizer, dataset, rows, role, name, captures, receipt):
    import numpy as np
    import torch
    records, encoded, offsets = [], [], [0]
    width = cell.model.scorer[3].base.in_features
    for index, row in enumerate(rows):
        with receipt.stage(f"{name}.{role}.{index}.encode"):
            inputs_only = {key: row[key] for key in ROW_FIELDS}
            batch = dataset.encode_rows(tokenizer, [inputs_only], max_len=1024, price_input_profile=None)
            if any(batch[key].dtype != torch.int64 for key in ("input_ids", "marker_pos", "qtype")) or batch["marker_mask"].dtype != torch.bool:
                raise ValueError("Frozen encoder integer or choice-mask dtype differs")
            if batch["marker_mask"].shape != (1, 7) or not bool(batch["marker_mask"].all()) or not bool((batch["qtype"] == 0).all()):
                raise ValueError("Actual choice mask or type differs")
            if batch["attention_mask"].shape != batch["input_ids"].shape or not bool(batch["attention_mask"].eq(1).all()):
                raise ValueError("Batch-one encoding unexpectedly contains masked tokens")
            ids = batch["input_ids"][0].numpy().copy()
            encoded.append(ids)
            offsets.append(offsets[-1]+len(ids))
            captures.clear()
        with receipt.stage(f"{name}.{role}.{index}.full_forward_with_hooks"):
            receipt.data["full_forward_attempts"] += 1
            with torch.inference_mode(), torch.autocast(device_type="cpu", enabled=False):
                logits, action = cell(**batch)
            receipt.data["full_forwards"] += 1
            expected = {"features": (1, 7, width), "action_input": (1, width+4), "action_prelinear": (1, 256),
                        "scorer1_input": (1, 7, width), "scorer1_preactivation": (1, 7, 4),
                        "scorer1_base_preactivation": (1, 7, 4)}
            if set(captures) != set(expected) or any(tuple(captures[key].shape) != shape for key, shape in expected.items()):
                raise ValueError("Actual captured tensor shapes differ")
            if logits.shape != (1, 7) or action.shape != (1, 2) or any(v.dtype != torch.float32 or not bool(torch.isfinite(v).all()) for v in [logits, action, *captures.values()]):
                raise ValueError("Nonfinite or incompatible full-forward output")
            probs = torch.softmax(logits.detach(), -1)
            top = probs.topk(2, -1).values
            count = batch["marker_mask"].sum(-1).clamp(min=2).float()
            entropy = -(probs*torch.log(probs.clamp_min(1e-9))).sum(-1)/torch.log(count)
            derived = torch.stack([top[:, 0], top[:, 0]-top[:, 1], entropy, count/255.0], -1)
            if not torch.equal(derived, captures["action_input"][:, width:]):
                raise ValueError("Action input differs from actual price-derived confidence features")
            record = {key: value[0].numpy().copy() for key, value in captures.items()}
            record.update(logits=logits[0].numpy().copy(), probs=probs[0].numpy().copy(), action_logits=action[0].numpy().copy(),
                          pooled=captures["action_input"][0, :width].numpy().copy(), marker_pos=batch["marker_pos"][0].numpy().copy(),
                          marker_mask=batch["marker_mask"][0].numpy().copy(), qtype=batch["qtype"][0].numpy().copy())
            records.append(record)
            receipt.data["validated_full_forwards"] += 1
    arrays = {role+"_"+key: np.stack([record[key] for record in records]) for key in records[0]}
    arrays.update({role+"_token_ids_flat": np.concatenate(encoded), role+"_token_offsets": np.asarray(offsets, dtype=np.int64),
                   role+"_row_id": np.asarray([str(row["sample_id"])+":"+str(row["horizon_sec"]) for row in rows])})
    return arrays


def execute_baseline(name, plan, manifest, rows, raw_inputs, candidate, modules, receipt):
    import numpy as np
    import torch
    from safetensors.torch import load_file
    model_module, resident, dataset, integrity = modules
    with receipt.stage(name+".original_loader_and_complete_snapshot_check"):
        receipt.data["model_load_attempts"] += 1
        model, tokenizer, base_id = model_module.load_verified_laya(Path(plan["base_directory"]), manifest, enforce_gpu=False)
        receipt.data["model_loads"] += 1
        if base_id != BASE_ID or any(p.device.type != "cpu" or p.dtype != torch.float32 for p in model.parameters()):
            raise ValueError("Loaded model identity, CPU device, or FP32 dtype differs")
        base_parameters = sum(p.numel() for p in model.parameters())
        package = Path(importlib.import_module("laya").__file__).parent
        package_code = {}
        for filename, expected in integrity.CODE_BLOBS.items():
            code = (package/filename).read_bytes()
            if integrity.git_blob(code) != expected:
                raise ValueError("Installed Laya code changed")
            package_code[filename] = {"bytes": len(code), "git_blob": expected, "sha256": hashlib.sha256(code).hexdigest()}
        receipt.data["validated_model_loads"] += 1
    with receipt.stage(name+".fresh_resident_parent_restore"):
        cell = resident.ResidentDecisionCell(model, base_id)
        actual = integrity.validate_candidate_artifact(Path(plan["baselines"][name]["directory"]))
        if actual != candidate:
            raise ValueError("Candidate changed between preflight and restoration")
        state = load_file(str(Path(plan["baselines"][name]["directory"])/"adapter.safetensors"), device="cpu")
        if set(state) != set(candidate["tensor_mask"]):
            raise ValueError("Adapter tensor mask differs from the manifest")
        cell.restore_parent(state, allow_scorer_only=name == "configured_parent")
        cell.eval()
        initial_adapters = {k: model_module.tensor_hash(v) for k, v in cell.trainable_state().items()}
        width = cell.model.scorer[3].base.in_features
        first_rows = list(cell.model.scorer[1].rows)
        if width != 768 or cell.model.act_head[0].in_features != width+4 or cell.model.act_head[2].base.out_features != 2 or first_rows != [0, 1, 2, 3] or cell.model.scorer[1].base.in_features != width:
            raise ValueError("Actual scorer/action shapes differ from the source contract")
        norm = cell.norm_report()
        if norm["global_relative_l2"] != 0:
            raise ValueError("Fresh parent did not become the norm reference")
        common = {"base_scorer3_weight": cell.model.scorer[3].base.weight, "base_scorer3_bias": cell.model.scorer[3].base.bias,
                  "base_scorer1_weight_rows": cell.model.scorer[1].base.weight[first_rows],
                  "base_scorer1_bias_rows": cell.model.scorer[1].base.bias[first_rows],
                  "base_act_head0_weight": cell.model.act_head[0].weight, "base_act_head0_bias": cell.model.act_head[0].bias,
                  "base_act_head2_weight": cell.model.act_head[2].base.weight, "base_act_head2_bias": cell.model.act_head[2].base.bias}
        common = {key: value.detach().cpu().numpy().copy() for key, value in common.items()}
        common["scorer1_rows"] = np.asarray(first_rows, dtype=np.int64)
        factors = {"scorer3_A": cell.model.scorer[3].A, "scorer3_B": cell.model.scorer[3].B,
                   "scorer1_A": cell.model.scorer[1].A, "scorer1_B": cell.model.scorer[1].B,
                   "act_head2_A": cell.model.act_head[2].A, "act_head2_B": cell.model.act_head[2].B,
                   "parent_scorer3_merged_weight": cell.model.scorer[3].full_effective_weight()}
        factors = {name+"__"+key: value.detach().cpu().numpy().copy() for key, value in factors.items()}
        layer_names = ["scorer.1", "scorer.3", "act_head.2"]
        factors[name+"__parent_layer_base_squared"] = np.asarray([norm["layers"][key]["base_squared"] for key in layer_names], dtype=np.float64)
        factors[name+"__parent_layer_names"] = np.asarray(layer_names)
        factors[name+"__parent_tensor_mask"] = np.asarray(sorted(state))
        binding = {"baseline": name, "candidate_id": BASELINES[name], "base_id": base_id, "base_parameters": base_parameters,
                   "adapter_sha256": candidate["adapter_sha256"], "feature_extractor_sha256": receipt.data["extractor_sha256"],
                   "admission_receipt_sha256": receipt.data["external_admission"]["receipt_sha256"],
                   "input_profile": "LEGACY_RAW_CAUSAL_QUOTES_V1", "output_scope": "raw price and ACT/ESCALATE logits before external calibration",
                   "norm_reference": norm, "profile": cell.profile, "laya_version": integrity.LAYA_VERSION,
                   "installed_laya_code": package_code, "adapter_tensor_hashes": initial_adapters,
                   "parent_tensor_mask": sorted(state), "source_sha256": SOURCE_PINS, "input_sha256": DATA_PINS,
                   "partition_row_ids": {role: [str(row["sample_id"])+":"+str(row["horizon_sec"]) for row in data] for role, data in rows.items()},
                   "scorer1_preactivation_rows": first_rows,
                   "capture_scope": "scorer.1 input; actual base Linear and complete scorer.1 pre-GELU rows 0..3; full scorer.3 input and actual action path",
                   "dtype": "float32", "device": "cpu", "independent_evaluation_qualified": False, "development_labels_read": False}
    captures, handles, arrays = {}, [], {}
    def capture(key):
        def hook(module, arguments):
            if key in captures or len(arguments) != 1:
                raise ValueError("Unexpected hook count or argument layout")
            captures[key] = arguments[0].detach().cpu().clone()
        return hook
    for key, module in (("scorer1_input", cell.model.scorer[1]), ("features", cell.model.scorer[3]), ("action_input", cell.model.act_head[0]), ("action_prelinear", cell.model.act_head[2])):
        handles.append(module.register_forward_pre_hook(capture(key)))
    def capture_first_preactivation(module, arguments, result):
        if "scorer1_preactivation" in captures or not isinstance(result, torch.Tensor) or result.shape != (1, 7, width):
            raise ValueError("Unexpected scorer.1 output layout or hook count")
        captures["scorer1_preactivation"] = result[..., first_rows].detach().cpu().clone()
    handles.append(cell.model.scorer[1].register_forward_hook(capture_first_preactivation))
    def capture_first_base_preactivation(module, arguments, result):
        if "scorer1_base_preactivation" in captures or not isinstance(result, torch.Tensor) or result.shape != (1, 7, width):
            raise ValueError("Unexpected scorer.1 base output layout or hook count")
        captures["scorer1_base_preactivation"] = result[..., first_rows].detach().cpu().clone()
    handles.append(cell.model.scorer[1].base.register_forward_hook(capture_first_base_preactivation))
    try:
        for role in DATA_COUNTS:
            arrays.update(collect_panel(cell, tokenizer, dataset, rows[role], role, name, captures, receipt))
            arrays[role+"_raw_input_json"] = np.frombuffer(raw_inputs[role], dtype=np.uint8)
    finally:
        for handle in handles:
            handle.remove()
    with receipt.stage(name+".unchanged_parameter_and_adapter_verification"):
        cell.assert_frozen()
        if initial_adapters != {k: model_module.tensor_hash(v) for k, v in cell.trainable_state().items()} or any(p.grad is not None for p in cell.parameters()):
            raise ValueError("Inference changed adapter state or produced gradients")
    with receipt.stage(name+".artifact_serialization"):
        arrays["training_labels"] = np.asarray([r["target_class"] for r in rows["training"]], dtype=np.int64)
        binding_raw = canonical(binding)
        if len(binding_raw) > 64*1024:
            raise ValueError("Baseline identity exceeds the frozen size budget")
        arrays["binding_json"] = np.frombuffer(binding_raw, dtype=np.uint8)
        receipt.npz(name+".features.private.npz", arrays)
    return binding, common, factors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    if sys.platform != "linux":
        raise ValueError("This extractor records Linux host resource semantics")
    plan_raw, _ = pinned_read(args.plan, None, MIB)
    plan = parse_json(plan_raw)
    output = Path(args.output)
    for directory in [plan["source_root"], plan["base_directory"], *[v["directory"] for v in plan["baselines"].values()]]:
        if output.resolve().is_relative_to(Path(directory).resolve()):
            raise ValueError("Outputs cannot be inside source, base, or parent directories")
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    receipt = Receipt(output)
    try:
        receipt.data.update(plan_sha256=hashlib.sha256(plan_raw).hexdigest(), extractor_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
        with receipt.stage("metadata_preflight_no_model_import"):
            manifest, rows, raw_inputs, candidates = preflight(plan, receipt)
        if args.validate_only:
            receipt.data.update(torch_imported="torch" in sys.modules, full_base_payload_verified=False)
            return 0 if receipt.terminal("METADATA_VALIDATED_MODEL_NOT_EXECUTED") else 1
        def stopped(signum, frame):
            raise RuntimeError("Extraction interrupted by signal "+str(signum))
        for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGALRM, signal.SIGXCPU):
            signal.signal(signum, stopped)
        with receipt.stage("verify_live_external_admission_before_model_import"):
            verifier_path = Path(__file__).with_name("verify_admission.py")
            verifier_raw, _ = pinned_read(verifier_path, plan["execution"]["admission_contract"]["verifier_sha256"], 262144)
            spec = importlib.util.spec_from_file_location("pft_external_admission", verifier_path)
            verifier = importlib.util.module_from_spec(spec)
            exec(compile(verifier_raw, str(verifier_path), "exec"), verifier.__dict__)
            receipt.data["external_admission"] = verifier.verify_external_admission(plan, receipt.data["plan_sha256"], __file__, output)
            remaining = (receipt.data["external_admission"]["deadline_monotonic_ns"]-time.monotonic_ns())/1e9
            if remaining <= 0:
                raise ValueError("External admission deadline expired before model import")
            signal.setitimer(signal.ITIMER_REAL, remaining)
        with receipt.stage("dependency_metadata_admission_before_scientific_import"):
            versions = admit_package_versions(receipt.data["expected_package_versions"], receipt)
        with receipt.stage("dependency_import_and_environment"):
            receipt.data["dependency_admission"]["scientific_imports_started"] = True
            import numpy as np
            import torch
            torch.set_num_threads(plan["execution"]["threads"])
            torch.set_num_interop_threads(1)
            torch.set_float32_matmul_precision("highest")
            torch.set_grad_enabled(False)
            receipt.data["environment"] = {"packages": versions, "python": sys.version, "threads": torch.get_num_threads(), "interop_threads": torch.get_num_interop_threads(),
                                           "torch_config": torch.__config__.show(), "cuda_build": torch.version.cuda, "hip_build": torch.version.hip,
                                           "cuda_initialized": torch.cuda.is_initialized(), "grad_enabled": torch.is_grad_enabled()}
            root = Path(plan["source_root"])/"learn"
            sys.path.insert(0, str(root))
            imported = [importlib.import_module("laya_cell."+name) for name in ("model", "resident_model", "dataset", "integrity")]
            for name in SOURCE_PINS:
                module_name = "laya_cell" if name == "__init__.py" else "laya_cell."+name[:-3]
                module = importlib.import_module(module_name)
                if Path(module.__file__).resolve() != (root/"laya_cell"/name).resolve():
                    raise ValueError("Original source package import resolved elsewhere")
        receipt.data["baselines"] = {}
        heads = None
        for name in BASELINES:
            binding, common, factors = execute_baseline(name, plan, manifest, rows, raw_inputs, candidates[name], imported, receipt)
            receipt.data["baselines"][name] = binding
            if heads is None:
                heads = dict(common)
            elif any(not np.array_equal(heads[key], value) for key, value in common.items()):
                raise ValueError("Separately loaded baselines have different frozen head weights")
            heads.update(factors)
            with receipt.stage(name+".release_model_objects"):
                gc.collect()
        with receipt.stage("shared_head_artifact_serialization"):
            binding_raw = canonical(receipt.data["baselines"])
            if len(binding_raw) > 128*1024+128:
                raise ValueError("Shared identity exceeds the frozen size budget")
            heads["binding_json"] = np.frombuffer(binding_raw, dtype=np.uint8)
            receipt.npz("head_weights.private.npz", heads)
        with receipt.stage("final_pinned_input_recheck"):
            preflight(plan, receipt)
            if hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != receipt.data["extractor_sha256"]:
                raise ValueError("Extractor source changed")
        receipt.data["complete_snapshot_checks_inside_original_loader"] = receipt.data["validated_model_loads"]
        receipt.data["torch_cuda_initialized_at_end"] = torch.cuda.is_initialized()
        if any(receipt.data[name] != 98 for name in ("full_forward_attempts", "full_forwards", "validated_full_forwards")) or any(receipt.data[name] != 2 for name in ("model_load_attempts", "model_loads", "validated_model_loads")):
            raise ValueError("Incomplete required baseline coverage")
        signal.alarm(0)
        return 0 if receipt.terminal("COMPLETED_FULL_BASELINE_FEATURE_EXTRACTION") else 1
    except BaseException as error:
        signal.alarm(0)
        if receipt.data["terminal_fallback_attempted"]:
            return 1
        receipt.terminal("FAILED", {"type": type(error).__name__, "message": str(error)[:4096], "traceback": traceback.format_exc()[-8192:]})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
