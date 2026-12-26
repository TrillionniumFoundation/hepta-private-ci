"""Shared public Qwen worker machinery. No editor, patch search or training."""
import base64
import hashlib
import importlib.metadata
import inspect
import json
import math
import os
from pathlib import Path
import resource
import sys
import time
import traceback

from public_support import Files, Fetcher, Limits, encoded, install_declared, module_manifest, require, sha_file, zip_evidence
import scoring

ORIGINAL_SUPPORT_SHA = "28ee975e5e73e078b21a9737d9ecb1951b54c0c2b2f922ca574b775a0392fb28"
ORIGINAL_MANIFEST_SHA = "391f1d1d5d2e6930719cf3bd8f7c24799837b15403a725b3560179a500475ca1"
MODELING_QWEN2_SHA = "08742a7c82a8713bc22f632f01c97b7eca3ef0e947180e7d6c9beec4897c4ff8"
NAMES = tuple("model.layers.14.mlp." + part + ".weight" for part in ("gate_proj", "up_proj", "down_proj"))
FORMATS = ("train", "qa", "arrow", "word_answer")
BOUNDS = {
    "A": {"forwards": 2, "rows": 32, "input_slots": 8704, "mask_slots": 8704, "hashes": 2},
    "B": {"forwards": 338, "rows": 8288, "input_slots": 66638, "mask_slots": 293432, "hashes": 4},
    "D": {'forwards': 1248, 'rows': 30288, 'input_slots': 245022, 'mask_slots': 1068408, 'hashes': 18},
    "H": {"forwards":224,"rows":4936,"input_slots":80032,"mask_slots":328320,"hashes":8},
}


class ForwardMeter:
    def __init__(self, owner):
        self.owner = owner
        self.phase = None
        self.entered = self.started = self.returned = self.no_output = 0
        self.rows = self.input_slots = self.mask_slots = 0
        self.pending = None
        self.generation_step = self.generation_width = self.generation_rows = 0
        self.pre_handle = owner.model.register_forward_pre_hook(self.pre, with_kwargs=True)
        self.post_handle = owner.model.register_forward_hook(self.post, with_kwargs=True, always_call=True)

    def pre(self, module, args, kwargs):
        self.entered += 1
        o, torch = self.owner, self.owner.torch
        o.limits.check(); o.memory_check()
        require(self.phase is not None and self.pending is None and not torch.is_grad_enabled(), "unaccounted_or_grad_forward")
        ids = kwargs.get("input_ids", args[0] if args else None)
        require(isinstance(ids, torch.Tensor) and ids.ndim == 2, "forward_input_ids")
        rows, width = map(int, ids.shape)
        mask = kwargs.get("attention_mask")
        mask_slots = int(mask.numel()) if isinstance(mask, torch.Tensor) else 0
        if o.phase_id == "A":
            maximum = 32 if self.phase == "inspect/zero" else 512
            require(self.phase in ("inspect/zero", "inspect/icl") and rows == 16 and 1 <= width <= maximum,
                    "inspection_forward_shape")
            require(kwargs.get("use_cache") is False and kwargs.get("logits_to_keep") == 1 and
                    kwargs.get("past_key_values") is None and kwargs.get("labels") is None,
                    "inspection_forward_contract")
            require(isinstance(mask, torch.Tensor) and mask.shape == ids.shape, "inspection_mask_shape")
        elif self.phase.startswith("ppl/"):
            require(rows == 1 and width == 512 and mask is None, "fixed_ppl_shape_and_no_mask")
        elif self.phase.startswith("teacher/"):
            require(rows == 16 and 1 <= width <= 64 and isinstance(mask, torch.Tensor) and mask.shape == ids.shape,
                    "fixed_teacher_shape")
            require(kwargs.get("use_cache") is False, "teacher_cache_disabled")
        else:
            require(self.phase.startswith("generate/") and rows == self.generation_rows and
                    self.generation_step < 8 and kwargs.get("use_cache") is True,
                    "generation_call_contract")
            expected_width = self.generation_width if self.generation_step == 0 else 1
            require(width == expected_width and 1 <= self.generation_width <= (64 if o.phase_id == "H" else 32) and
                    isinstance(mask, torch.Tensor) and tuple(mask.shape) ==
                    (rows, self.generation_width + self.generation_step), "generation_cache_shape")
            self.generation_step += 1
        bound = BOUNDS[o.phase_id]
        require(self.started < bound["forwards"] and self.rows + rows <= bound["rows"] and
                self.input_slots + rows * width <= bound["input_slots"] and
                self.mask_slots + mask_slots <= bound["mask_slots"], "forward_global_budget")
        self.started += 1; self.rows += rows
        self.input_slots += rows * width; self.mask_slots += mask_slots
        self.pending = {"ordinal": self.started, "phase": self.phase, "wall": time.monotonic(), "cpu": time.process_time()}
        o.files.append("FORWARDS.jsonl", {"event": "BEGIN", "ordinal": self.started, "phase": self.phase,
            "input_shape": [rows, width], "input_token_slots": rows * width, "attention_mask_slots": mask_slots,
            "cache_present": kwargs.get("past_key_values") is not None, "grad_enabled": torch.is_grad_enabled()})

    def post(self, module, args, kwargs, output):
        if self.pending is None:
            return
        row, self.pending = self.pending, None
        good = output is not None
        self.returned += int(good); self.no_output += int(not good)
        self.owner.files.append("FORWARDS.jsonl", {"event": "RETURN" if good else "NO_OUTPUT_EXCEPTION_PREFIX",
            "ordinal": row["ordinal"], "phase": row["phase"],
            "host_wall_seconds": time.monotonic() - row["wall"],
            "host_own_cpu_seconds": time.process_time() - row["cpu"], "gpu_synchronized_timing": False})
        self.owner.memory_check()

    def record(self):
        return {"root_pre_hook_entries": self.entered, "model_forward_started": self.started,
                "model_forward_returned": self.returned, "model_forward_no_output": self.no_output,
                "pre_hook_entries_rejected_before_compute": self.entered - self.started,
                "root_sequence_rows": self.rows, "input_token_slots": self.input_slots,
                "attention_mask_slots": self.mask_slots, "pending": self.pending}


class WorkerBase:
    def __init__(self, config, output, work):
        self.config, self.phase_id = config, config["phase"]
        require(self.phase_id in BOUNDS, "worker_phase")
        self.output, self.work = Path(output), Path(work)
        self.started_wall, self.started_cpu = time.monotonic(), time.process_time()
        self.limits = Limits(self.started_wall, self.phase_id)
        self.files = Files(output, config["artifacts"])
        self.model = self.tok = self.torch = self.meter = self.fetcher = None
        self.runtime, self.resources, self.input_raw, self.metrics = {}, {}, {}, {}
        self.original, self.indices = {}, {}
        self.before_identity = self.buffer_reference = None
        self.full_hash_started = self.full_hash_returned = 0
        self.parameter_hash_input_bytes = self.non_support_hash_input_bytes = self.buffer_hash_input_bytes = 0
        self.runtime_manifest_started = self.runtime_manifest_returned = 0
        self.modules_before = self.modules_after = None
        self.model_load_started = self.model_load_returned = self.tokenizer_load_started = self.tokenizer_load_returned = 0
        self.phases, self.active_phase = [], None
        self.failure = None
        self.support_read_started = self.support_read_returned = self.support_read_bytes = 0

    def phase(self, name, check=True):
        now, cpu = time.monotonic(), time.process_time()
        if self.active_phase is not None:
            prior = self.active_phase
            prior["wall_seconds"] = now - prior.pop("start_wall")
            prior["own_cpu_seconds"] = cpu - prior.pop("start_cpu")
            self.phases.append(prior)
        self.active_phase = {"name": name, "start_wall": now, "start_cpu": cpu}
        self.limits.phase = name
        print(json.dumps({"phase": name, "elapsed_seconds": now - self.started_wall}), flush=True)
        if check: self.limits.check()

    def memory_check(self, force=False):
        if self.limits.restoring and not force:
            return
        require(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 <= 12 * 1024**3, "observed_host_peak_over_12gib")
        if self.torch is not None and self.torch.cuda.is_initialized():
            require(self.torch.cuda.max_memory_allocated(0) <= 10 * 1024**3, "observed_gpu_allocated_over_10gib")
            require(self.torch.cuda.max_memory_reserved(0) <= 12 * 1024**3, "observed_gpu_reserved_over_12gib")

    def raw_tensor(self, tensor):
        require(tensor.dtype == self.torch.float32, "F32_tensor_required")
        return tensor.detach().contiguous().cpu().numpy().tobytes(order="C")

    def parameters(self, artifact, allow_support=False):
        self.limits.check()
        require(self.full_hash_started < BOUNDS[self.phase_id]["hashes"], "full_parameter_hash_pass_bound")
        self.full_hash_started += 1
        prior = {} if self.before_identity is None else {x["name"]: x for x in self.before_identity["parameters"]}
        rows, total = [], 0
        for name, parameter in self.model.named_parameters():
            self.limits.check()
            require(parameter.dtype == self.torch.float32 and not parameter.requires_grad and parameter.grad is None,
                    "parameter_dtype_or_gradient")
            cpu = parameter.detach().contiguous().cpu()
            raw = memoryview(cpu.numpy()).cast("B")
            record = {"name": name, "shape": list(parameter.shape), "dtype": str(parameter.dtype),
                      "numel": parameter.numel(), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            self.parameter_hash_input_bytes += len(raw)
            total += parameter.numel()
            if prior:
                require(name in prior and record["shape"] == prior[name]["shape"] and record["dtype"] == prior[name]["dtype"],
                        "parameter_structure_changed")
                if allow_support and name in NAMES:
                    require(name in self.original and name in self.indices, "original_support_missing")
                    restored_copy = cpu.clone()
                    restored_copy.view(-1)[self.indices[name]] = self.original[name]
                    record["non_edit_bytes_sha256"] = hashlib.sha256(memoryview(restored_copy.numpy()).cast("B")).hexdigest()
                    self.non_support_hash_input_bytes += len(raw)
                    require(record["non_edit_bytes_sha256"] == prior[name]["sha256"], "outside_support_changed:" + name)
                    del restored_copy
                else:
                    require(record["sha256"] == prior[name]["sha256"], "parameter_changed:" + name)
            rows.append(record)
            del raw, cpu
        require(total == 494032768 and (not prior or set(prior) == {x["name"] for x in rows}), "complete_parameter_set")
        aliases = {}
        for name, parameter in self.model.named_parameters(remove_duplicate=False):
            aliases.setdefault(id(parameter), []).append(name)
        aliases = sorted(sorted(x) for x in aliases.values())
        if self.before_identity is not None:
            require(aliases == self.before_identity["aliases"], "parameter_aliases_changed")
        buffers = []
        for name, buffer in self.model.named_buffers():
            raw = buffer.detach().contiguous().cpu().numpy().tobytes(order="C")
            buffers.append({"name": name, "dtype": str(buffer.dtype), "shape": list(buffer.shape),
                            "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
            self.buffer_hash_input_bytes += len(raw)
        if self.buffer_reference is None: self.buffer_reference = buffers
        require(buffers == self.buffer_reference, "buffer_state_changed")
        result = {"parameters": rows, "unique_numel": total, "unique_raw_bytes": total * 4,
                  "aliases": aliases, "buffers": buffers,
                  "canonical_parameter_manifest_sha256": hashlib.sha256(encoded(rows)).hexdigest()}
        if self.phase_id in ("D", "H"):
            self.files.append("MODEL_IDENTITIES.jsonl", {"stage": artifact, "manifest": result}, max_line=131072)
        else:
            self.files.json(artifact, result)
        self.full_hash_returned += 1
        self.memory_check()
        return result

    def prepare(self):
        self.phase("source_inputs_and_runtime_precheck")
        require(sys.platform.startswith("linux") and sys.byteorder == "little" and
                (3, 10) <= sys.version_info[:2] <= (3, 13), "worker_platform")
        require(self.config["protocol"]["target_bounds"] == BOUNDS[self.phase_id], "frozen_counter_contract")
        require(len(self.config["artifacts"]) <= 32 and len(set(self.config["artifacts"])) == len(self.config["artifacts"]),
                "artifact_manifest")
        for name, expected in self.config["worker_sources"].items():
            require(Path(name).name == name and sha_file(Path(__file__).parent / name) == expected, "source_identity:" + name)
        for name, item in self.config["inputs"].items():
            require(Path(name).name == name and isinstance(item, dict), "input_name")
            raw = base64.b64decode(item["base64"], validate=True)
            require(len(raw) == item["bytes"] and hashlib.sha256(raw).hexdigest() == item["sha256"], "frozen_input_identity:" + name)
            self.input_raw[name] = raw
        shared = {"ORIGINAL_2688.f32le", "MODEL_PUBLIC_METADATA.json"}
        expected_inputs = shared | ({"CAPITAL_A.json", "ORIGINAL_2688_VISIBLE.json", "PUBLIC_OBJECTS_A.json"}
            if self.phase_id == "A" else {"CAPITAL_B.json", "DATASET_PUBLIC_METADATA.json", "PUBLIC_OBJECTS_B.json",
                                           "CANDIDATE_2688.f32le", "CANDIDATE_BINDING.json", "CANDIDATE_PROGRAM.json"})
        if self.phase_id == "H":
            expected_inputs |= {"BENCHMARK_NEW32.json", "EXPOSURE_UNION160.json", "ADAM_C82_2688.f32le",
                                "C82_ENDPOINT_PROVENANCE.json", "TOKENIZER_ADMISSION.json"}
        require(set(self.input_raw) == expected_inputs, "phase_exact_input_allowlist")
        input_phase = "B" if self.phase_id in ("D", "H") else self.phase_id
        self.split = json.loads(self.input_raw["CAPITAL_" + input_phase + ".json"])
        require(len(self.split["train"]) == 16 and (self.phase_id in ("B", "D", "H") or set(self.split).isdisjoint({"dev", "test"})),
                "inspection_train_only")
        if self.phase_id in ("B", "D", "H"): require(len(self.split["test"]) == 114 and "dev" not in self.split, "validation_exposed_test_only")
        require(self.config["public_objects"] == json.loads(self.input_raw["PUBLIC_OBJECTS_" + input_phase + ".json"]),
                "exact_public_download_inputs")
        require(len(self.config["public_objects"]) == (8 if self.phase_id == "A" else 10) and
                sum(x["bytes"] for x in self.config["public_objects"]) ==
                (999597531 if self.phase_id == "A" else 1000340605), "public_download_budget")
        require(hashlib.sha256(self.input_raw["ORIGINAL_2688.f32le"]).hexdigest() == ORIGINAL_SUPPORT_SHA,
                "before_only_seed_identity")
        for key, value in {"TOKENIZERS_PARALLELISM": "false", "HF_HUB_DISABLE_TELEMETRY": "1",
                          "HF_HUB_DISABLE_XET": "1", "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
                          "USE_TORCH": "1", "USE_TF": "0", "USE_FLAX": "0", "CUBLAS_WORKSPACE_CONFIG": ":4096:8",
                          "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}.items():
            os.environ[key] = value
        import torch
        import numpy
        self.torch = torch
        require(torch.__version__ == "2.14.1+cu130" and torch.version.cuda == "13.0" and numpy.__version__ == "2.4.6",
                "frozen_V3_provider_numeric_versions_required_no_reinstall_or_fallback")
        require(torch.cuda.is_available(), "T4_not_available")
        props = torch.cuda.get_device_properties(0)
        require("T4" in props.name.upper() and props.total_memory >= 10 * 1024**3, "requested_T4_identity")
        torch.set_grad_enabled(False); torch.set_num_threads(1); torch.set_num_interop_threads(1)
        torch.manual_seed(0)
        torch.backends.cuda.matmul.allow_tf32 = False; torch.backends.cudnn.allow_tf32 = False
        torch.use_deterministic_algorithms(True)
        require(torch.get_default_dtype() == torch.float32, "default_F32_required")
        self.runtime.update({"python": sys.version, "executable": sys.executable,
            "torch": torch.__version__, "cuda": torch.version.cuda, "numpy": numpy.__version__,
            "cudnn": torch.backends.cudnn.version(), "device_name": props.name,
            "device_total_memory": props.total_memory, "compute_capability": [props.major, props.minor],
            "threads": torch.get_num_threads(), "interop_threads": torch.get_num_interop_threads(),
            "deterministic_algorithms": True, "tf32": False, "dtype": "float32", "attention": "sdpa",
            "numeric_version_precheck_before_downloads": True,
            "DAG_execution_runtime_is_separate": "local F64 DAG is not executed by either GPU worker"})
        require(os.statvfs(self.work).f_bavail * os.statvfs(self.work).f_frsize >= 3 * 1024**3, "download_disk_space")
        self.phase("declared_dependencies_and_public_downloads")
        install_declared(self.config, self.output, self.work, self.limits, self.files)
        self.fetcher = Fetcher(self.files, self.limits, self.work / "resources")
        for entry in self.config["public_objects"]:
            self.resources[entry["local"]] = self.fetcher.one(entry)
        extra = {"input/" + name: raw for name, raw in self.input_raw.items()}
        extra.update({"source/" + name: (Path(__file__).parent / name).read_bytes() for name in self.config["worker_sources"]})
        extra["PROTOCOL_FROZEN.json"] = encoded(self.config["protocol"])
        zip_evidence(self.files, self.resources, extra)

    def load(self):
        self.phase("one_model_and_tokenizer_load")
        import transformers
        import pyarrow
        torch = self.torch
        for name, expected in self.config["dependency_versions"].items():
            require(importlib.metadata.version(name) == expected, "dependency_version:" + name)
        model_root = self.work / "resources/model"
        self.tokenizer_load_started += 1
        self.tok = transformers.AutoTokenizer.from_pretrained(str(model_root), local_files_only=True, trust_remote_code=False)
        self.tokenizer_load_returned += 1
        self.tok.padding_side = "left"
        if self.tok.pad_token is None: self.tok.pad_token = self.tok.eos_token
        require(self.tok.eos_token_id is not None and self.tok.pad_token_id is not None, "special_token_ids")
        self.model_load_started += 1
        self.model = transformers.AutoModelForCausalLM.from_pretrained(str(model_root), local_files_only=True,
            trust_remote_code=False, use_safetensors=True, dtype=torch.float32, attn_implementation="sdpa")
        self.model = self.model.to("cuda:0").eval(); self.model_load_returned += 1
        for parameter in self.model.parameters(): parameter.requires_grad_(False)
        model_source = Path(inspect.getsourcefile(type(self.model)))
        require(sha_file(model_source)["sha256"] == MODELING_QWEN2_SHA, "pinned_Qwen_forward_source")
        conf = self.model.config
        require((conf.num_hidden_layers, conf.hidden_size, conf.intermediate_size) == (24, 896, 4864), "Qwen_architecture")
        generation = self.model.generation_config
        require(generation.prefill_chunk_size is None and generation.cache_implementation in (None, "dynamic") and
                generation.num_beams == generation.num_return_sequences == 1, "generation_configuration")
        self.runtime["generation_config_original"] = generation.to_dict()
        generation.disable_compile = True
        self.runtime.update({"model_config": conf.to_dict(), "generation_config": generation.to_dict(),
            "modeling_qwen2_source": {"path": str(model_source), **sha_file(model_source)},
            "transformers": transformers.__version__, "pyarrow": pyarrow.__version__,
            "tokenizer_class": type(self.tok).__name__, "pad_token_id": self.tok.pad_token_id,
            "eos_token_id": self.tok.eos_token_id})
        self.before_identity = self.parameters("MODEL_BEFORE.json")
        require(self.before_identity["canonical_parameter_manifest_sha256"] == ORIGINAL_MANIFEST_SHA,
                "same_original_full_F32_parameter_identity")
        parameters = dict(self.model.named_parameters())
        for name in NAMES:
            parameter = parameters[name]
            if "down_proj" in name:
                require(tuple(parameter.shape) == (896, 4864), "down_shape")
                index = torch.arange(896, dtype=torch.int64) * 4864 + 4234
            else:
                require(tuple(parameter.shape) == (4864, 896), "gate_or_up_shape")
                index = torch.arange(896, dtype=torch.int64) + 4234 * 896
            self.indices[name] = index
            self.original[name] = parameter.view(-1)[index.to("cuda:0")].detach().cpu().clone()
        require(self.current_support_bytes() == self.input_raw["ORIGINAL_2688.f32le"], "real_model_support_matches_before_seed")
        self.meter = ForwardMeter(self)
        self.runtime_manifest_started += 1
        self.modules_before = module_manifest(self.limits)
        self.runtime_manifest_returned += 1
        self.files.json("MODULES_BEFORE.json", self.modules_before)
        self.memory_check()

    def current_support_bytes(self):
        self.support_read_started += 1
        parameters = dict(self.model.named_parameters())
        raw = b"".join(self.raw_tensor(parameters[name].view(-1)[self.indices[name].to("cuda:0")]) for name in NAMES)
        self.support_read_returned += 1
        self.support_read_bytes += len(raw)
        return raw

    def close_runtime(self):
        self.limits.restoring = True
        if self.meter is not None:
            self.meter.pre_handle.remove(); self.meter.post_handle.remove()
        if self.model is not None:
            prior = [x["path"] for x in (self.modules_before or {}).get("files", [])]
            self.runtime_manifest_started += 1
            after = self.modules_after = module_manifest(self.limits, prior_paths=prior)
            self.runtime_manifest_returned += 1
            if self.modules_before is not None:
                old = {x["path"]: x for x in self.modules_before["files"]}
                new = {x["path"]: x for x in after["files"]}
                require(all(path in new and new[path] == entry for path, entry in old.items()), "loaded_runtime_bytes_changed")
            self.files.json("MODULES_AFTER.json", after)
        self.memory_check(force=True)

    def cost_record(self, additional=None):
        if self.active_phase is not None:
            row = self.active_phase; self.active_phase = None
            row["wall_seconds"] = time.monotonic() - row.pop("start_wall")
            row["own_cpu_seconds"] = time.process_time() - row.pop("start_cpu")
            self.phases.append(row)
        operations = {} if self.meter is None else self.meter.record()
        operations.update({"model_load_started": self.model_load_started, "model_load_returned": self.model_load_returned,
            "tokenizer_load_started": self.tokenizer_load_started, "tokenizer_load_returned": self.tokenizer_load_returned,
            "full_hash_started": self.full_hash_started, "full_hash_returned": self.full_hash_returned,
            "parameter_raw_bytes_hashed": self.parameter_hash_input_bytes,
            "non_support_restored_copy_bytes_hashed": self.non_support_hash_input_bytes,
            "buffer_raw_bytes_hashed": self.buffer_hash_input_bytes,
            "support_reads_started": self.support_read_started, "support_reads_returned": self.support_read_returned,
            "support_bytes_copied_to_host": self.support_read_bytes,
            "runtime_manifest_started": self.runtime_manifest_started,
            "runtime_manifest_returned": self.runtime_manifest_returned,
            "runtime_completed_manifest_hashed_bytes": sum(row["hashed_bytes"] for row in
                (self.modules_before, self.modules_after) if row is not None),
            "runtime_hash_work_for_unreturned_pass_unknown": self.runtime_manifest_started != self.runtime_manifest_returned,
            "runtime_hash_bytes_limit_per_pass": 8 * 1024**3,
            "backwards": 0, "optimizer_steps": 0, "new_editor_calls_by_worker": 0,
            "candidate_program_executions_by_worker": 0, "model_or_batch_retries": 0})
        if additional: operations.update(additional)
        result = {"worker_wall_seconds": time.monotonic() - self.started_wall,
                  "worker_own_cpu_seconds": time.process_time() - self.started_cpu,
                  "worker_peak_rss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  "phases": self.phases, "operations": operations,
                  "downloads": None if self.fetcher is None else {"attempts": self.fetcher.attempts,
                      "completed": self.fetcher.completed, "completed_bytes": self.fetcher.bytes},
                  "scope": "Host wall includes downloads/load/capture-or-validation, hashes and evidence; "
                           "own CPU excludes GPU and pip-child CPU. Not an editor-total-cost comparison.",
                  "memory_scope": "cooperative observed peaks, not instantaneous cgroup or GPU limits"}
        if self.torch is not None and self.torch.cuda.is_initialized():
            result.update({"gpu_peak_allocated_bytes": self.torch.cuda.max_memory_allocated(0),
                           "gpu_peak_reserved_bytes": self.torch.cuda.max_memory_reserved(0)})
        return result

    def error(self, exception):
        return {"phase": self.limits.phase, "type": type(exception).__name__,
                "message": str(exception), "traceback": traceback.format_exc()}
