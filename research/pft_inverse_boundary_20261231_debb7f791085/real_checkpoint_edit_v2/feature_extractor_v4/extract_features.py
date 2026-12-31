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
import re
import select
from pathlib import Path
import resource
import signal
import stat
import sys
import traceback

sys.dont_write_bytecode = True
MIB = 1024*1024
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

# The resolved v3 dependency closure is mandatory; the plan must also freeze
# every additional installed distribution and the exact Python patch version.
REQUIRED_PACKAGE_VERSIONS = {
    "annotated-doc": "0.0.7",
    "annotated-types": "0.9.0",
    "anyio": "4.17.0",
    "certifi": "2026.11.20",
    "click": "8.5.1",
    "filelock": "4.7.0",
    "fsspec": "2026.9.0",
    "h11": "0.16.0",
    "hf-xet": "1.8.2",
    "httpcore": "1.0.9",
    "httpx": "0.29.0",
    "huggingface-hub": "1.31.0",
    "idna": "3.22",
    "jinja2": "3.1.6",
    "laya": "0.3.28",
    "markdown-it-py": "4.4.0",
    "markupsafe": "3.0.4",
    "mdurl": "0.1.2",
    "mpmath": "1.3.0",
    "networkx": "3.7",
    "numpy": "2.4.1",
    "packaging": "26.4",
    "pydantic": "2.14.4",
    "pydantic-core": "2.50.5",
    "pygments": "2.21.1",
    "pyyaml": "6.0.5",
    "regex": "2026.12.32",
    "rich": "15.0.0",
    "safetensors": "0.8.0",
    "setuptools": "84.2.1",
    "shellingham": "1.5.4",
    "sympy": "1.14.0",
    "tokenizers": "0.23.1",
    "torch": "2.13.0+cpu",
    "tqdm": "4.70.2",
    "transformers": "5.20.2",
    "typer": "0.35.0",
    "typing-extensions": "4.16.0",
    "typing-inspection": "0.4.5"
}
FALLBACK_LIMIT_BYTES = 8192
FALLBACK_LOG_DEADLINE_SECONDS = 1.0
FALLBACK_MAX_WRITES_PER_FD = 8
CALL_COUNTERS = {"model_load": ("model_load_attempts", "model_loads", "validated_model_loads"),
                 "full_forward": ("full_forward_attempts", "full_forwards", "validated_full_forwards")}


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


def frozen_runtime_versions(execution):
    """Require a complete declared package set; never infer a missing freeze."""
    expected = execution.get("expected_package_versions")
    if type(expected) is not dict or not 1 <= len(expected) <= 256:
        raise ValueError("A nonempty complete expected_package_versions map is mandatory")
    for name, version in expected.items():
        if (type(name) is not str or re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) is None
                or len(name) > 128 or type(version) is not str
                or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.!+_-]{0,127}", version) is None):
            raise ValueError("Canonical package names and exact bounded versions required")
    if any(expected.get(name) != version for name, version in REQUIRED_PACKAGE_VERSIONS.items()):
        raise ValueError("Complete frozen 39-package dependency baseline is required")
    python_version = execution.get("expected_python_version")
    if type(python_version) is not str or re.fullmatch(r"[0-9]{1,2}\.[0-9]{1,2}\.[0-9]{1,3}", python_version) is None:
        raise ValueError("Exact Python patch version is mandatory")
    frozen = {"python": python_version, "packages": dict(sorted(expected.items()))}
    identity = hashlib.sha256(canonical(frozen)).hexdigest()
    if execution.get("expected_runtime_versions_sha256") != identity:
        raise ValueError("Frozen complete runtime version-set identity differs")
    return frozen, identity


def verify_runtime_versions(execution):
    """Read distribution metadata only, before importing numerical packages."""
    expected, identity = frozen_runtime_versions(execution)
    observed = {}
    for distribution in importlib.metadata.distributions():
        raw_name = distribution.metadata.get("Name")
        if type(raw_name) is not str or not raw_name or len(raw_name) > 128:
            raise ValueError("Installed distribution has no bounded name")
        name = re.sub(r"[-_.]+", "-", raw_name).lower()
        if name in observed:
            raise ValueError("Duplicate installed distribution identity: "+name)
        observed[name] = distribution.version
        if len(observed) > 256:
            raise ValueError("Installed distribution inventory exceeds the declared bound")
    python_version = ".".join(str(value) for value in sys.version_info[:3])
    if observed != expected["packages"] or python_version != expected["python"]:
        raise ValueError("Actual complete runtime package/version set differs")
    return {**expected, "sha256": identity, "package_count": len(observed),
            "scope": "installed metadata version set; not installed binary-byte provenance"}


def bounded_log_write(raw):
    """Best-effort <=8 KiB per descriptor, finite writes, one-second total wait.

    A killed process or unavailable stdout/stderr still needs the outer
    supervisor. No Python code can guarantee reporting after SIGKILL/OOM.
    """
    if type(raw) is not bytes or len(raw) > FALLBACK_LIMIT_BYTES:
        raise ValueError("Fallback log payload exceeds its bound")
    deadline = time.monotonic()+FALLBACK_LOG_DEADLINE_SECONDS
    result = {"complete": False, "bytes_written": 0, "write_attempts": 0}
    for fd in (2, 1):
        previous = None
        offset = 0
        try:
            previous = os.get_blocking(fd)
            os.set_blocking(fd, False)
            for _ in range(FALLBACK_MAX_WRITES_PER_FD):
                remaining = deadline-time.monotonic()
                if remaining <= 0:
                    break
                result["write_attempts"] += 1
                try:
                    written = os.write(fd, raw[offset:offset+4096])
                except InterruptedError:
                    continue
                except BlockingIOError:
                    select.select([], [fd], [], min(.1, remaining))
                    continue
                if written <= 0:
                    break
                offset += written
                result["bytes_written"] += written
                if offset == len(raw):
                    result.update(complete=True, completed_fd=fd)
                    return result
        except (OSError, ValueError):
            pass
        finally:
            if previous is not None:
                try:
                    os.set_blocking(fd, previous)
                except OSError:
                    pass
    return result


def bounded_text(value, limit):
    try:
        return str(value)[:limit]
    except BaseException:
        return "<unprintable>"


def error_projection(error):
    if error is None:
        return None
    if type(error) is dict:
        return {"type": bounded_text(error.get("type", "unknown"), 64),
                "message": bounded_text(error.get("message", ""), 256)}
    return {"type": bounded_text(type(error).__name__, 64),
            "message": bounded_text(error, 256)}


class Receipt:
    def __init__(self, output):
        self.output = output
        self._terminal_attempted = False
        self._terminal_persisted = False
        self.data = {"schema": "pft.actual-row-feature-extraction.v1", "status": "RUNNING",
                     "extractor_generation": 4,
                     "stages": [], "artifacts": [], "model_loads": 0, "full_forwards": 0,
                     "model_load_attempts": 0, "full_forward_attempts": 0,
                     "validated_model_loads": 0, "validated_full_forwards": 0,
                     "counter_semantics": {"model_loads": "loader calls returned",
                                           "full_forwards": "complete cell calls returned",
                                           "validated_model_loads": "returned loader results passed identity/device/dtype and pinned Laya code checks",
                                           "validated_full_forwards": "returned cell results passed captured shape/dtype/finite/action checks and record construction"},
                     "production_mutated": False, "optimizer_created": False,
                     "development_labels_read": False, "independent_evaluation_qualified": False,
                     "device_contract": "explicit original CPU scientific inference path"}

    def checked_call(self, kind, operation, validate):
        """Count attempts, returns and completed validation at separate boundaries."""
        attempted, returned, validated = CALL_COUNTERS[kind]
        self.data[attempted] += 1
        value = operation()
        self.data[returned] += 1
        checked = validate(value)
        self.data[validated] += 1
        return checked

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

    def _persist_terminal(self, raw):
        with (self.output/"terminal.private.json").open("xb") as stream:
            if stream.write(raw) != len(raw):
                raise OSError("Short terminal receipt write")

    def _fallback_terminal(self, requested_status, original_error, terminal_error):
        counts = {key: self.data.get(key) for keys in CALL_COUNTERS.values() for key in keys}
        counts = {key: value if type(value) is int and 0 <= value <= 1000000 else None
                  for key, value in counts.items()}
        stages = self.data.get("stages", [])
        last = stages[-1] if type(stages) is list and stages and type(stages[-1]) is dict else {}
        cost = self.data.get("cost", {})
        safe_cost = {key: value if type(value) in (int, float) and math.isfinite(value) else None
                     for key, value in ((key, cost.get(key)) for key in
                                       ("process_cpu_seconds", "entry_to_terminal_wall_seconds", "process_peak_rss_bytes"))}
        payload = {"schema": "pft.extractor-terminal-fallback.v1", "status": "FAILED_TERMINAL_PERSISTENCE",
                   "requested_terminal_status": bounded_text(requested_status, 64),
                   "terminal_persisted": False, "observed_counts": counts,
                   "original_error": error_projection(original_error),
                   "terminal_error": error_projection(terminal_error),
                   "observed_cost": safe_cost,
                   "last_observed_stage": {"name": bounded_text(last.get("name", ""), 64),
                                           "status": bounded_text(last.get("status", ""), 32)},
                   "observed_artifact_count": len(self.data.get("artifacts", [])),
                   "terminal_write_attempts": 1, "unobserved_remaining_work": "not inferred",
                   "scientific_success_claimed": False,
                   "fixture_kind": bounded_text(self.data.get("fixture_kind", "none"), 64)}
        raw = b"PFT_TERMINAL_FALLBACK "+canonical(payload)+b"\n"
        if len(raw) > FALLBACK_LIMIT_BYTES:
            payload["last_observed_stage"] = None
            for key in ("original_error", "terminal_error"):
                if payload[key] is not None:
                    payload[key]["message"] = payload[key]["message"][:64]
            raw = b"PFT_TERMINAL_FALLBACK "+canonical(payload)+b"\n"
        self.data["terminal_log_fallback"] = bounded_log_write(raw)

    def terminal(self, status, error=None):
        """Attempt the immutable terminal once; failure returns False with a log fallback."""
        if self._terminal_attempted:
            return self._terminal_persisted
        self._terminal_attempted = True
        self.data["status"] = status
        if error:
            self.data["error"] = error
        try:
            usage = resource.getrusage(resource.RUSAGE_SELF)
            self.data["cost"] = {"process_cpu_seconds": usage.ru_utime+usage.ru_stime,
                                 "entry_to_terminal_wall_seconds": time.perf_counter()-ENTRY_WALL,
                                 "process_peak_rss_bytes": int(usage.ru_maxrss)*1024,
                                 "wall_scope": "script entry through terminal creation; parent receipt supplies interpreter startup wall"}
            raw = canonical(self.data)+b"\n"
            if len(raw) > 256*1024 or sum(a["bytes"] for a in self.data["artifacts"])+len(raw) > 8*MIB:
                raise ValueError("Terminal receipt exceeds total artifact budget")
            self._persist_terminal(raw)
            self._terminal_persisted = True
            return True
        except BaseException as terminal_error:
            self.data["status"] = "FAILED_TERMINAL_PERSISTENCE"
            try:
                self._fallback_terminal(status, self.data.get("error"), terminal_error)
            except BaseException:
                self.data["terminal_log_fallback"] = {"complete": False, "error": "fallback unavailable; outer supervisor required"}
            return False


def preflight(plan, receipt):
    if plan.get("schema") != "pft.row-feature-extraction-plan.v1":
        raise ValueError("Unknown extraction plan")
    execution = plan["execution"]
    frozen_runtime_versions(execution)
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
            def invoke_forward():
                with torch.inference_mode(), torch.autocast(device_type="cpu", enabled=False):
                    return cell(**batch)
            def validate_forward(result):
                logits, action = result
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
                return record
            records.append(receipt.checked_call("full_forward", invoke_forward, validate_forward))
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
        def validate_loaded(result):
            model, tokenizer, base_id = result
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
            return model, tokenizer, base_id, base_parameters, package_code
        model, tokenizer, base_id, base_parameters, package_code = receipt.checked_call(
            "model_load",
            lambda: model_module.load_verified_laya(Path(plan["base_directory"]), manifest, enforce_gpu=False),
            validate_loaded)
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
        with receipt.stage("complete_dependency_versions_before_numeric_import"):
            runtime_versions = verify_runtime_versions(plan["execution"])
            receipt.data["runtime_version_freeze"] = runtime_versions
        with receipt.stage("dependency_import_and_environment"):
            import numpy as np
            import torch
            torch.set_num_threads(plan["execution"]["threads"])
            torch.set_num_interop_threads(1)
            torch.set_float32_matmul_precision("highest")
            torch.set_grad_enabled(False)
            versions = runtime_versions["packages"]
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
            if verify_runtime_versions(plan["execution"]) != runtime_versions:
                raise ValueError("Complete runtime version set changed during extraction")
            if hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != receipt.data["extractor_sha256"]:
                raise ValueError("Extractor source changed")
        receipt.data["complete_snapshot_checks_inside_original_loader"] = receipt.data["model_loads"]
        receipt.data["torch_cuda_initialized_at_end"] = torch.cuda.is_initialized()
        if (receipt.data["full_forwards"] != 98 or receipt.data["model_loads"] != 2
                or receipt.data["validated_full_forwards"] != 98 or receipt.data["validated_model_loads"] != 2):
            raise ValueError("Incomplete returned or validated baseline coverage")
        signal.alarm(0)
        return 0 if receipt.terminal("COMPLETED_FULL_BASELINE_FEATURE_EXTRACTION") else 1
    except BaseException as error:
        signal.alarm(0)
        receipt.terminal("FAILED", {"type": type(error).__name__, "message": str(error)[:4096], "traceback": traceback.format_exc()[-8192:]})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
