"""One fixed public capital_fable_s2 replay. No editor, training, or search.

This file is only parsed during preparation. The parent owns the sole cloud launch.
"""
import base64
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import resource
import sys
import time
import traceback

from public_support import (Files, Fetcher, Limits, encoded, install_declared,
                            load_author_functions, module_manifest, require,
                            sha_file, zip_evidence)


class ForwardLog:
    def __init__(self, model, torch, files, limits):
        self.torch = torch
        self.files = files
        self.limits = limits
        self.phase = None
        self.started = self.returned = self.no_output = 0
        self.rows = self.input_token_slots = self.attention_token_slots = 0
        self.pending = None
        self.pre_handle = model.register_forward_pre_hook(self.pre, with_kwargs=True)
        self.post_handle = model.register_forward_hook(self.post, with_kwargs=True, always_call=True)

    def pre(self, module, args, kwargs):
        self.limits.check()
        require(self.phase is not None and self.pending is None, "unaccounted_model_forward")
        ids = kwargs.get("input_ids")
        if ids is None and args:
            ids = args[0]
        require(isinstance(ids, self.torch.Tensor) and ids.ndim == 2, "model_forward_input_ids")
        rows, length = map(int, ids.shape)
        require(1 <= rows <= 32 and 1 <= length <= 2048, "model_forward_shape_bound")
        require(self.started < 912, "model_forward_count_bound")
        require(self.input_token_slots + rows * length <= 3589440, "model_input_token_slot_bound")
        mask = kwargs.get("attention_mask")
        mask_slots = int(mask.numel()) if isinstance(mask, self.torch.Tensor) else 0
        self.started += 1
        self.rows += rows
        self.input_token_slots += rows * length
        self.attention_token_slots += mask_slots
        row = {"event": "BEGIN", "ordinal": self.started, "phase": self.phase,
               "batch_rows": rows, "input_token_slots": rows * length,
               "input_shape": [rows, length], "attention_mask_slots": mask_slots,
               "cache_present": kwargs.get("past_key_values") is not None,
               "monotonic": time.monotonic(), "process_cpu": time.process_time()}
        self.pending = row
        self.files.append("FORWARDS.jsonl", row)

    def post(self, module, args, kwargs, output):
        # always_call also reaches here for an exception after a successful pre-hook.
        if self.pending is None:
            return
        p = self.pending
        self.pending = None
        good = output is not None
        self.returned += int(good)
        self.no_output += int(not good)
        self.files.append("FORWARDS.jsonl", {
            "event": "RETURN" if good else "NO_OUTPUT_EXCEPTION_PREFIX",
            "ordinal": p["ordinal"], "phase": p["phase"],
            "host_wall_seconds": time.monotonic() - p["monotonic"],
            "host_process_cpu_seconds": time.process_time() - p["process_cpu"],
            "gpu_synchronized_timing": False})

    def counts(self):
        return {"model_forward_started": self.started, "model_forward_returned": self.returned,
                "model_forward_no_output": self.no_output, "sequence_rows_in_forward_calls": self.rows,
                "input_token_slots_in_forward_calls": self.input_token_slots,
                "attention_mask_slots_observed": self.attention_token_slots,
                "pending_forward": self.pending, "unit": "actual root-model calls; cached input tokens counted as passed"}


class Replay:
    def __init__(self, config, output, work):
        self.config = config
        self.output = Path(output)
        self.work = Path(work)
        self.started_wall = time.monotonic()
        self.started_cpu = time.process_time()
        self.limits = Limits(self.started_wall)
        self.files = Files(output, config["artifacts"])
        self.fetcher = None
        self.torch = self.model = self.tok = self.hook = self.author = None
        self.original = {}
        self.delta = {}
        self.indices = {}
        self.before_identity = None
        self.edit_attempted = self.edit_complete = False
        self.restoration = {"attempted": False, "slices_restored": False,
                            "full_parameter_identity_passed": False,
                            "baseline_generation_recheck_passed": False}
        self.failure = None
        self.metrics = {}
        self.generation_rows = 0
        self.generate_calls_started = self.generate_calls_returned = 0
        self.generation_pages = [0, 0, 0, 0]
        self.generation_page = 0
        self.ppl_calls = 0
        self.load_counts = {"model_load_attempts": 0, "model_load_returned": 0,
                            "tokenizer_load_attempts": 0, "tokenizer_load_returned": 0,
                            "weights_only_patch_load_attempts": 0, "weights_only_patch_load_returned": 0}
        self.phase_times = []
        self.phase_active = None
        self.runtime = {}
        self.raw_edit = bytearray()
        self.edit_record = {"layout": "four stages, each gate/up/down in that order, 896 little-endian F32 words per slice",
                            "stages": [], "layer": 14, "unit": 4234, "delta_words": 2688,
                            "new_parameters": 0, "architecture_changed": False}
        self.wiki = {"windows": [], "tokens": None, "definition": "author edit_demo.py perplexity, 24 disjoint 512-token windows"}

    def phase(self, name):
        now, cpu = time.monotonic(), time.process_time()
        if self.phase_active is not None:
            self.phase_active.update({"wall_seconds": now - self.phase_active.pop("start_wall"),
                                      "cpu_seconds": cpu - self.phase_active.pop("start_cpu")})
            self.phase_times.append(self.phase_active)
        self.phase_active = {"name": name, "start_wall": now, "start_cpu": cpu}
        self.limits.phase = name
        print(json.dumps({"phase": name, "elapsed": now - self.started_wall}), flush=True)
        self.limits.check()

    def raw_tensor(self, tensor):
        require(tensor.dtype == self.torch.float32, "non_f32_parameter")
        return tensor.detach().contiguous().cpu().numpy().tobytes(order="C")

    def parameters(self, name, restored_slices=False):
        self.limits.check()
        records = []
        total = 0
        original_map = {} if self.before_identity is None else {r["name"]: r for r in self.before_identity["parameters"]}
        for n, p in self.model.named_parameters():
            self.limits.check()
            require(p.dtype == self.torch.float32 and not p.requires_grad, "parameter_dtype_or_grad")
            cpu = p.detach().contiguous().cpu()
            raw = memoryview(cpu.numpy()).cast("B")
            rec = {"name": n, "shape": list(p.shape), "dtype": str(p.dtype),
                   "numel": p.numel(), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            total += p.numel()
            if original_map:
                require(n in original_map, "parameter_name_changed")
                prior = original_map[n]
                require(rec["shape"] == prior["shape"] and rec["dtype"] == prior["dtype"], "parameter_structure_changed")
                if restored_slices and n in self.indices:
                    # The full current tensor with only its three declared slices put back
                    # must match the original whole-tensor bytes. This is a read-only copy.
                    copy = cpu.clone()
                    copy.view(-1)[self.indices[n]] = self.original[n]
                    rec["non_edit_bytes_sha256"] = hashlib.sha256(memoryview(copy.numpy()).cast("B")).hexdigest()
                    require(rec["non_edit_bytes_sha256"] == prior["sha256"], "undeclared_parameter_word_changed")
                else:
                    require(rec["sha256"] == prior["sha256"], "unexpected_parameter_change:" + n)
            records.append(rec)
        require(total == 494032768, "model_unique_parameter_count")
        require(not original_map or set(original_map) == {r["name"] for r in records}, "parameter_set_changed")
        alias_groups = {}
        for n, p in self.model.named_parameters(remove_duplicate=False):
            alias_groups.setdefault(id(p), []).append(n)
        value = {"parameters": records, "unique_numel": total,
                 "unique_raw_bytes": total * 4, "aliases": sorted(sorted(v) for v in alias_groups.values()),
                 "canonical_parameter_manifest_sha256": hashlib.sha256(encoded(records)).hexdigest()}
        self.files.json(name, value)
        return value

    def prepare(self):
        self.phase("public_sources_and_dependencies")
        require(sys.byteorder == "little" and sys.platform.startswith("linux"), "platform_contract")
        require((3, 10) <= sys.version_info[:2] <= (3, 13), "supported_python_for_frozen_wheels")
        require(os.statvfs(self.work).f_bavail * os.statvfs(self.work).f_frsize >= 3 * 1024**3,
                "public_download_disk_space")
        for k, v in {"TOKENIZERS_PARALLELISM": "false", "HF_HUB_DISABLE_TELEMETRY": "1",
                     "HF_HUB_DISABLE_XET": "1", "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
                     "USE_TORCH": "1", "USE_TF": "0", "USE_FLAX": "0",
                     "CUBLAS_WORKSPACE_CONFIG": ":4096:8", "OMP_NUM_THREADS": "1",
                     "MKL_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}.items():
            os.environ[k] = v
        self.runtime["python"] = sys.version
        self.runtime["executable"] = sys.executable
        self.runtime["initial_distribution_versions"] = {n: importlib.metadata.version(n) for n in
            ["torch", "numpy", "packaging", "filelock", "PyYAML", "regex", "requests", "tqdm", "fsspec", "typing_extensions"]}
        install_declared(self.config, self.output, self.work, self.limits, self.files)
        self.fetcher = Fetcher(self.files, self.limits, self.work / "resources")
        self.resources = {}
        for record in self.config["public_objects"]:
            self.resources[record["local"]] = self.fetcher.one(record)
        split_raw = base64.b64decode(self.config["split_base64"], validate=True)
        require(len(split_raw) == 11115 and hashlib.sha256(split_raw).hexdigest() ==
                "4c589714bd54769929d0af4f7a58fc3e22a3eaf011b1b2d55f5aeb5266896e87", "split_identity")
        self.split = json.loads(split_raw)
        require(self.split["task"] == "capital" and self.split["seed"] == 2, "split_case")
        require([len(self.split[k]) for k in ("train", "dev", "test")] == [16, 30, 114], "split_lengths")
        rows = self.split["train"] + self.split["dev"] + self.split["test"]
        require(len({r[0].lower() for r in rows}) == 160, "split_duplicate_inputs")
        for row in rows:
            require(isinstance(row, list) and len(row) == 2 and isinstance(row[0], str) and
                    isinstance(row[1], list) and row[1] and all(isinstance(x, str) and x for x in row[1]), "split_schema")
        self.author, scorer_pins = load_author_functions(self.resources["author/wsp/common.py"])
        self.runtime["author_functions"] = scorer_pins
        self.historical = json.loads(self.resources["author/results/v2/capital_fable_s2.json"].read_bytes())
        self.run_record = json.loads(self.resources["author/runs/capital_fable_s2/run.json"].read_bytes())
        require(self.historical["run_id"] == self.run_record["run_id"] == "capital_fable_s2" and
                self.historical["seed"] == 2 and self.historical["n_test"] == 114, "author_run_binding")
        extra = {"CAPITAL_SPLIT_FROZEN.json": split_raw,
                 "PROTOCOL_FROZEN.json": encoded(self.config["protocol"]),
                 "source/icl_replay_worker.py": Path(__file__).read_bytes(),
                 "source/public_support.py": (Path(__file__).parent / "public_support.py").read_bytes(),
                 "MODEL_PUBLIC_METADATA.json": base64.b64decode(self.config["model_metadata_base64"]),
                 "DATASET_PUBLIC_METADATA.json": base64.b64decode(self.config["dataset_metadata_base64"])}
        zip_evidence(self.files, self.resources, extra)

    def load(self):
        self.phase("single_model_load")
        import torch
        import numpy
        import transformers
        import pyarrow
        from packaging.version import Version
        self.torch = torch
        require(Version(torch.__version__.split("+")[0]) >= Version("2.6"), "provider_torch_minimum")
        require(Version("1.17") <= Version(numpy.__version__) < Version("3"), "author_numpy_range")
        require(torch.cuda.is_available(), "requested_gpu_not_available")
        props = torch.cuda.get_device_properties(0)
        require("T4" in props.name.upper(), "requested_T4_not_observed")
        require(props.total_memory >= 10 * 1024**3, "T4_memory_contract")
        torch.set_grad_enabled(False)
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.manual_seed(0)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        torch.use_deterministic_algorithms(True)
        require(torch.get_default_dtype() == torch.float32, "default_dtype_contract")
        for n, version in self.config["dependency_versions"].items():
            require(importlib.metadata.version(n) == version, "runtime_dependency_version:" + n)
        self.runtime.update({"torch": torch.__version__, "cuda": torch.version.cuda,
            "cudnn": torch.backends.cudnn.version(), "numpy": numpy.__version__,
            "transformers": transformers.__version__, "pyarrow": pyarrow.__version__,
            "device": "cuda:0", "device_name": props.name, "device_total_memory": props.total_memory,
            "compute_capability": [props.major, props.minor], "torch_threads": torch.get_num_threads(),
            "torch_interop_threads": torch.get_num_interop_threads(), "deterministic_algorithms": True,
            "tf32": False, "model_dtype": "torch.float32", "attention_implementation": "sdpa",
            "author_runtime_identical": False, "optional_import_failures_are_terminal": True})
        model_root = self.work / "resources" / "model"
        self.load_counts["tokenizer_load_attempts"] += 1
        self.tok = transformers.AutoTokenizer.from_pretrained(str(model_root), local_files_only=True,
                                                              trust_remote_code=False)
        self.load_counts["tokenizer_load_returned"] += 1
        self.tok.padding_side = "left"
        if self.tok.pad_token is None:
            self.tok.pad_token = self.tok.eos_token
        require(self.tok.eos_token_id is not None and self.tok.pad_token_id is not None, "tokenizer_special_ids")
        self.load_counts["model_load_attempts"] += 1
        self.model = transformers.AutoModelForCausalLM.from_pretrained(
            str(model_root), local_files_only=True, trust_remote_code=False, use_safetensors=True,
            dtype=torch.float32, attn_implementation="sdpa")
        self.model = self.model.to("cuda:0").eval()
        self.load_counts["model_load_returned"] += 1
        for p in self.model.parameters():
            p.requires_grad_(False)
        conf = self.model.config
        require(conf.num_hidden_layers == 24 and conf.hidden_size == 896 and conf.intermediate_size == 4864,
                "Qwen_architecture")
        self.runtime["model_config"] = conf.to_dict()
        original_generation = self.model.generation_config.to_dict()
        require(self.model.generation_config.prefill_chunk_size is None and
                self.model.generation_config.cache_implementation in (None, "dynamic"),
                "hook_complete_dynamic_cache_no_prefill_chunks")
        # This is a declared inference implementation setting, not a weight edit.
        # Transformers 4.57.3 honors this flag before considering automatic compilation.
        self.model.generation_config.disable_compile = True
        self.runtime["generation_config_original"] = original_generation
        self.runtime["generation_config"] = self.model.generation_config.to_dict()
        self.runtime["automatic_compile_disabled"] = True
        require(self.model.generation_config.num_beams == 1 and
                self.model.generation_config.num_return_sequences == 1,
                "single_greedy_sequence_configuration")
        self.runtime["tokenizer_class"] = type(self.tok).__name__
        self.runtime["pad_token_id"] = self.tok.pad_token_id
        self.runtime["eos_token_id"] = self.tok.eos_token_id
        self.hook = ForwardLog(self.model, torch, self.files, self.limits)
        self.before_identity = self.parameters("MODEL_BEFORE.json")
        all_items = self.split["train"] + self.split["dev"] + self.split["test"]
        answer_tokens = []
        def recording_tokenizer(text, **kwargs):
            result = self.tok(text, **kwargs)
            answer_tokens.append(list(result["input_ids"]))
            return result
        self.max_new = self.author["max_new_tokens_for"](all_items, recording_tokenizer, floor=6, cap=16)
        require(6 <= self.max_new <= 16, "decoding_limit")
        require(len(answer_tokens) == 160, "canonical_answer_tokenization_count")
        lengths = [len(ids) for ids in answer_tokens]
        require(self.max_new == max(6, min(16, max(lengths) + 2)), "decoding_length_independent_metadata")
        self.files.json("DECODE_LENGTH.json", {"canonical_answer_token_lengths": lengths,
            "canonical_answer_token_ids": answer_tokens,
            "canonical_answer_tokenizer_calls": 160, "source_items": 160, "max_new_tokens": self.max_new,
            "floor": 6, "cap": 16, "padding_side": self.tok.padding_side,
            "selection_uses_canonical_answer_lengths_only": True})
        import pyarrow.parquet as pq
        table = pq.read_table(self.resources["dataset/test.parquet"], columns=["text"])
        texts = table.column("text").to_pylist()
        require(len(texts) == 4358 and all(isinstance(s, str) for s in texts), "wikitext_parquet_schema")
        text = "\n\n".join(s for s in texts if s.strip())[:400000]
        ids = self.tok(text, return_tensors="pt")["input_ids"][0][:12288]
        require(ids.shape == (12288,), "wikitext_24_full_windows")
        self.wiki_ids = ids
        self.wiki["tokens"] = ids.tolist()
        self.wiki["joined_text_characters"] = len(text)
        self.wiki["joined_text_utf8_sha256"] = hashlib.sha256(text.encode()).hexdigest()
        self.wiki["rows"] = len(texts)
        self.files.append("WIKITEXT.jsonl", {"event": "FROZEN_WINDOWS", **self.wiki}, max_line=131072)
        self.prepare_delta()
        self.modules_before = module_manifest(self.limits)
        self.files.json("MODULES_BEFORE.json", self.modules_before)

    def prepare_delta(self):
        self.phase("frozen_patch_validation")
        t = self.torch
        self.load_counts["weights_only_patch_load_attempts"] += 1
        obj = t.load(self.resources["author/runs/capital_fable_s2/delta.pt"],
                     map_location="cpu", weights_only=True)
        self.load_counts["weights_only_patch_load_returned"] += 1
        require(isinstance(obj, dict) and isinstance(obj.get("delta"), dict), "delta_dictionary")
        names = ["model.layers.14.mlp." + kind + ".weight" for kind in ("gate_proj", "up_proj", "down_proj")]
        require(set(obj["delta"]) == set(names), "delta_names")
        self.names = names
        params = dict(self.model.named_parameters())
        for n in names:
            d = obj["delta"][n]
            require(isinstance(d, dict) and set(d) == {"idx", "val", "shape"}, "sparse_delta_schema")
            shape = (896, 4864) if "down_proj" in n else (4864, 896)
            expected_idx = [i * 4864 + 4234 for i in range(896)] if "down_proj" in n else list(range(4234 * 896, 4235 * 896))
            idx, val = d["idx"], d["val"]
            require(isinstance(idx, t.Tensor) and idx.dtype == t.int64 and tuple(idx.shape) == (896,), "delta_index_tensor")
            require(isinstance(val, t.Tensor) and val.dtype == t.float32 and tuple(val.shape) == (896,), "delta_value_tensor")
            require(tuple(d["shape"]) == shape == tuple(params[n].shape), "delta_shape")
            require(idx.tolist() == expected_idx and len(set(expected_idx)) == 896, "layer14_unit4234_indices")
            require(bool(t.isfinite(val).all()) and bool((val != 0).all()), "delta_finite_nonzero")
            self.indices[n] = idx.clone()
            self.delta[n] = val.clone()
            self.original[n] = params[n].detach().view(-1)[idx.to("cuda:0")].clone().cpu()
        self.save_slices("before", self.original)
        self.save_slices("delta", self.delta)

    def save_slices(self, stage, tensors):
        start = len(self.raw_edit)
        row = {"stage": stage, "offset": start, "slices": []}
        for n in self.names:
            raw = self.raw_tensor(tensors[n])
            require(len(raw) == 3584, "slice_word_count")
            row["slices"].append({"name": n, "offset": len(self.raw_edit), "bytes": len(raw),
                                  "sha256": hashlib.sha256(raw).hexdigest()})
            self.raw_edit.extend(raw)
            offset = self.files.append_bytes("EDIT_SLICES.bin", raw)
            require(offset == row["slices"][-1]["offset"], "edit_slice_stream_offset")
        row["bytes"] = len(self.raw_edit) - start
        self.edit_record["stages"].append(row)
        self.files.append("EDIT.jsonl", {"event": "SLICE_STAGE", **row})

    def generation_record(self, record):
        raw = encoded(record)
        require(len(raw) <= 65536, "generation_row_bound")
        while self.generation_page < 4 and self.generation_pages[self.generation_page] + len(raw) > 4 * 1024**2:
            self.generation_page += 1
        require(self.generation_page < 4, "generation_page_bound")
        name = "GENERATIONS_%02d.jsonl" % self.generation_page
        self.files.append(name, record)
        self.generation_pages[self.generation_page] += len(raw)
        self.generation_rows += 1

    def evaluate(self, condition, template, split_name, demos=None):
        self.limits.check()
        torch, tok = self.torch, self.tok
        self.author["set_template"](template)
        rows = self.split[split_name]
        prompts = [self.author["make_prompt"](x, demos) for x, answers in rows]
        require(all(len(p.encode()) <= 4096 for p in prompts), "prompt_utf8_bound")
        returned = []
        tag = condition + "/" + template + "/" + split_name
        for start in range(0, len(prompts), 32):
            self.limits.check()
            batch = prompts[start:start + 32]
            enc = tok(batch, return_tensors="pt", padding=True)
            require(set(enc) == {"input_ids", "attention_mask"}, "tokenizer_model_inputs")
            ids_cpu, mask_cpu = enc["input_ids"], enc["attention_mask"]
            require(ids_cpu.ndim == mask_cpu.ndim == 2 and ids_cpu.shape == mask_cpu.shape and
                    ids_cpu.shape[0] == len(batch) and ids_cpu.shape[1] <= 2048, "generation_input_shape")
            require(bool(((mask_cpu == 0) | (mask_cpu == 1)).all()), "generation_binary_mask")
            input_ids, masks = ids_cpu.tolist(), mask_cpu.tolist()
            enc = enc.to("cuda:0")
            self.hook.phase = tag + "/batch" + str(start // 32)
            self.generate_calls_started += 1
            require(self.generate_calls_started <= 54, "generate_call_bound")
            before = self.hook.started
            try:
                with torch.no_grad():
                    generated = self.model.generate(**enc, max_new_tokens=self.max_new, do_sample=False,
                                                    pad_token_id=tok.pad_token_id)
                torch.cuda.synchronize()
            finally:
                self.hook.phase = None
            self.generate_calls_returned += 1
            width = ids_cpu.shape[1]
            require(generated.ndim == 2 and generated.shape[0] == len(batch) and
                    width < generated.shape[1] <= width + self.max_new, "generated_shape")
            require(torch.equal(generated[:, :width], enc["input_ids"]), "generated_prompt_prefix")
            suffix = generated[:, width:].cpu()
            decoded = tok.batch_decode(suffix, skip_special_tokens=True)
            newids = suffix.tolist()
            for j, generation in enumerate(decoded):
                x, answers = rows[start + j]
                norm = self.author["normalize"](generation)
                correct = self.author["is_correct"](generation, answers)
                row = {"condition": condition, "template": template, "split": split_name,
                       "row": start + j, "input": x, "answers": answers, "prompt": batch[j],
                       "input_ids": input_ids[j], "attention_mask": masks[j],
                       "generated_suffix_ids": newids[j], "decoded_raw": generation,
                       "normalized": norm, "correct": correct, "batch_start": start,
                       "forward_first_ordinal": before + 1, "forward_last_ordinal": self.hook.started}
                self.generation_record(row)
                returned.append(row)
        summary = {"rows": len(returned), "correct": sum(x["correct"] for x in returned),
                   "accuracy": sum(x["correct"] for x in returned) / len(returned)}
        self.metrics[tag] = summary
        return returned

    def perplexity(self, condition):
        torch = self.torch
        losses = []
        for window in range(24):
            self.limits.check()
            ids = self.wiki_ids[window * 512:(window + 1) * 512][None].to("cuda:0")
            self.hook.phase = condition + "/wikitext/" + str(window)
            try:
                with torch.no_grad():
                    loss = self.model(input_ids=ids, labels=ids).loss
                torch.cuda.synchronize()
                value = float(loss)
            finally:
                self.hook.phase = None
            require(math.isfinite(value), "nonfinite_wikitext_loss")
            self.ppl_calls += 1
            losses.append(value)
            self.wiki["windows"].append({"condition": condition, "window": window, "tokens": 512,
                                          "causal_scored_tokens": 511, "loss": value,
                                          "loss_float64_hex": value.hex(),
                                          "loss_original_dtype": str(loss.dtype),
                                          "loss_original_bytes_hex": loss.detach().cpu().numpy().tobytes().hex()})
            self.files.append("WIKITEXT.jsonl", {"event": "LOSS", **self.wiki["windows"][-1]})
        nll = sum(losses)
        mean = torch.tensor(nll / 24)
        result = torch.exp(mean)
        require(bool(torch.isfinite(result)), "nonfinite_wikitext_perplexity")
        summary = {"windows": 24, "losses": losses, "sum_loss": nll,
                   "mean_tensor_f32_hex": mean.numpy().tobytes().hex(),
                   "ppl_tensor_f32_hex": result.numpy().tobytes().hex(), "perplexity": float(result),
                   "author_aggregation": "Python sum of float losses, torch.exp(torch.tensor(mean))"}
        self.metrics[condition + "/wikitext"] = summary
        self.files.append("WIKITEXT.jsonl", {"event": "PPL", "condition": condition, **summary})

    def run_measurements(self):
        self.phase("base_four_formats")
        self.baseline_train_rows = None
        demos = [(x, answers[0]) for x, answers in self.split["train"]]
        self.all_generations = {}
        for fmt in ("train", "qa", "arrow", "word_answer"):
            base = self.evaluate("base0", fmt, "test")
            self.all_generations["base0/" + fmt] = base
            if fmt == "train":
                self.baseline_train_rows = base
            self.all_generations["base16shot/" + fmt] = self.evaluate("base16shot", fmt, "test", demos=demos)
        self.phase("base_wikitext24")
        self.perplexity("base")
        self.phase("single_patch_apply")
        params = dict(self.model.named_parameters())
        self.edit_attempted = True
        for n in self.names:
            self.limits.check()
            idx = self.indices[n].to("cuda:0")
            val = self.delta[n].to("cuda:0")
            # Exact author apply_delta sparse update syntax, executed once per slice.
            params[n].data.view(-1)[idx] += val
        self.torch.cuda.synchronize()
        after = {n: params[n].detach().view(-1)[self.indices[n].to("cuda:0")].clone().cpu() for n in self.names}
        require(all(bool(self.torch.isfinite(v).all()) for v in after.values()), "nonfinite_edited_slice")
        self.save_slices("edited", after)
        self.edit_complete = True
        self.parameters("MODEL_EDITED.json", restored_slices=True)
        self.phase("edited_train_dev_and_four_formats")
        self.evaluate("edited0", "train", "train")
        self.evaluate("edited0", "train", "dev")
        for fmt in ("train", "qa", "arrow", "word_answer"):
            self.all_generations["edited0/" + fmt] = self.evaluate("edited0", fmt, "test")
        self.phase("edited_wikitext24")
        self.perplexity("edited")
        self.build_comparisons()

    def build_comparisons(self):
        by_format = {}
        for fmt in ("train", "qa", "arrow", "word_answer"):
            base, icl, edited = [self.all_generations[a + "/" + fmt] for a in ("base0", "base16shot", "edited0")]
            by_format[fmt] = {
                "base0_correct": sum(r["correct"] for r in base),
                "base16shot_correct": sum(r["correct"] for r in icl),
                "edited0_correct": sum(r["correct"] for r in edited), "n": 114,
                "edited_gain_vs_base0_rows": [i for i, (a, b) in enumerate(zip(base, edited)) if not a["correct"] and b["correct"]],
                "edited_regression_vs_base0_rows": [i for i, (a, b) in enumerate(zip(base, edited)) if a["correct"] and not b["correct"]],
                "edited_normalized_agreement_with_base16shot": sum(a["normalized"] == b["normalized"] for a, b in zip(icl, edited))}
        self.metrics["paired_formats"] = by_format
        self.metrics["author_published_reference"] = {k: self.historical[k] for k in
            ["acc_zero_shot_base", "acc_icl_base_perms", "acc_zero_shot_edited",
             "acc_zero_shot_edited_train", "acc_zero_shot_edited_dev", "wikitext_ppl", "templates"]}
        self.metrics["original_editor_cost_not_replayed"] = {k: self.run_record[k] for k in
            ["editor_model", "passes_budget", "passes_used", "turns", "seconds", "usage", "cost_estimate_usd"]}

    def restore(self):
        self.limits.restoring = True
        self.phase("finally_restore_and_recheck")
        if self.model is None or self.before_identity is None:
            self.restoration["not_applicable_reason"] = "model or initial identity never completed"
            return
        self.restoration["attempted"] = True
        params = dict(self.model.named_parameters())
        # All original slices are captured before the first mutation. No inverse subtraction.
        if self.original:
            require(set(self.original) == set(self.names), "partial_original_slice_capture")
            for n in self.names:
                params[n].data.view(-1)[self.indices[n].to("cuda:0")] = self.original[n].to("cuda:0")
            self.torch.cuda.synchronize()
            restored = {n: params[n].detach().view(-1)[self.indices[n].to("cuda:0")].clone().cpu() for n in self.names}
            require(all(self.raw_tensor(restored[n]) == self.raw_tensor(self.original[n]) for n in self.names),
                    "slice_putback_byte_mismatch")
            self.save_slices("restored", restored)
            self.restoration["slices_restored"] = True
        self.parameters("MODEL_RESTORED.json")
        self.restoration["full_parameter_identity_passed"] = True
        if getattr(self, "baseline_train_rows", None) is None:
            self.restoration["recheck_not_attempted_reason"] = "first fixed baseline generation did not complete"
            return
        rows = self.evaluate("restored_base0", "train", "test")
        fields = ["input", "answers", "prompt", "input_ids", "attention_mask",
                  "generated_suffix_ids", "decoded_raw", "normalized", "correct"]
        differences = [{"row": i, "fields": [k for k in fields if a[k] != b[k]]}
                       for i, (a, b) in enumerate(zip(self.baseline_train_rows, rows))
                       if any(a[k] != b[k] for k in fields)]
        self.restoration["generation_differences"] = differences
        self.restoration["recheck_rows"] = len(rows)
        require(len(rows) == 114 and not differences, "restored_baseline_generation_mismatch")
        self.restoration["baseline_generation_recheck_passed"] = True
        self.parameters("MODEL_FINAL.json")

    def execute(self):
        success = False
        self.files.json("PROTOCOL.json", self.config["protocol"])
        try:
            self.prepare()
            self.load()
            self.run_measurements()
            success = True
        except BaseException as e:
            self.failure = {"phase": self.limits.phase, "exception_type": type(e).__name__,
                            "exception": str(e), "traceback": traceback.format_exc()}
        finally:
            try:
                self.restore()
            except BaseException as e:
                success = False
                self.restoration["exception_type"] = type(e).__name__
                self.restoration["exception"] = str(e)
                self.restoration["traceback"] = traceback.format_exc()
            try:
                if self.model is not None:
                    prior_paths = [r["path"] for r in getattr(self, "modules_before", {}).get("files", [])]
                    actual = module_manifest(self.limits, prior_paths=prior_paths)
                    if hasattr(self, "modules_before"):
                        old = {x["path"]: x for x in self.modules_before["files"]}
                        new = {x["path"]: x for x in actual["files"]}
                        require(all(p in new and new[p] == r for p, r in old.items()), "loaded_runtime_file_changed")
                    self.files.json("MODULES_AFTER.json", actual)
                if self.hook is not None:
                    self.hook.pre_handle.remove()
                    self.hook.post_handle.remove()
            except BaseException as e:
                success = False
                if self.failure is None:
                    self.failure = {"phase": "ending_runtime_identity", "exception_type": type(e).__name__, "exception": str(e)}
            success = bool(success and self.failure is None and self.restoration["slices_restored"] and
                           self.restoration["full_parameter_identity_passed"] and
                           self.restoration["baseline_generation_recheck_passed"])
            if success:
                try:
                    require(self.generation_rows == 1528 and self.generate_calls_started == self.generate_calls_returned == 54,
                            "complete_generation_counts")
                    require(self.ppl_calls == 48 and self.hook.started == self.hook.returned and self.hook.no_output == 0,
                            "complete_forward_counts")
                    require(self.hook.started <= 54 * self.max_new + 48, "adaptive_decode_forward_bound")
                except BaseException as e:
                    success = False
                    self.failure = {"phase": "ending_count_gate", "exception_type": type(e).__name__, "exception": str(e)}
            if self.phase_active is not None:
                row = self.phase_active
                row["wall_seconds"] = time.monotonic() - row.pop("start_wall")
                row["cpu_seconds"] = time.process_time() - row.pop("start_cpu")
                self.phase_times.append(row)
                self.phase_active = None
            counts = {} if self.hook is None else self.hook.counts()
            counts.update({"generate_calls_started": self.generate_calls_started,
                           "generate_calls_returned": self.generate_calls_returned,
                           "generation_sequences_durably_saved": self.generation_rows,
                           "ppl_windows_returned": self.ppl_calls,
                           **self.load_counts,
                           "patch_apply_attempted": self.edit_attempted, "patch_apply_complete": self.edit_complete,
                           "new_editor_calls": 0, "backward_calls": 0, "optimizer_steps": 0,
                           "new_patch_searches": 0, "automatic_model_or_batch_retries": 0})
            costs = {"worker_wall_seconds": time.monotonic() - self.started_wall,
                     "worker_own_cpu_seconds": time.process_time() - self.started_cpu,
                     "worker_maxrss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                     "stages": self.phase_times, "operations": counts,
                     "downloads": None if self.fetcher is None else {"attempts": self.fetcher.attempts,
                         "completed": self.fetcher.completed, "completed_bytes": self.fetcher.bytes},
                     "cpu_gpu_note": "host process CPU excludes GPU work; whole wall includes transfers and explicit synchronization"}
            if self.torch is not None and self.torch.cuda.is_initialized():
                costs["gpu_peak_allocated_bytes"] = self.torch.cuda.max_memory_allocated(0)
                costs["gpu_peak_reserved_bytes"] = self.torch.cuda.max_memory_reserved(0)
            self.edit_record["original_indices"] = {n: idx.tolist() for n, idx in self.indices.items()}
            result = {"schema": "public-capital-fixed-patch-replay-v1", "scientific_key": self.config["key"],
                      "overall_passed": success, "status": "FIXED_PUBLIC_PATCH_REPLAY_COMPLETED" if success else "FAILED_PREFIX_RETAINED",
                      "scope": "published patch replay and frozen formatting comparison; exposed evaluation, not blind discovery",
                      "metrics": self.metrics, "operations": counts, "restoration": self.restoration,
                      "failure": self.failure, "architecture_changed": False,
                      "performance_matches_author_is_not_a_pass_condition": True}
            # Every partial result is retained; none of these writes changes the scientific status.
            self.files.append("EDIT.jsonl", {"event": "FINAL_MANIFEST", **self.edit_record})
            self.files.append("WIKITEXT.jsonl", {"event": "FINAL_COUNTS", "returned_windows": len(self.wiki["windows"])})
            self.files.json("RESTORATION.json", self.restoration)
            self.files.json("RUNTIME.json", self.runtime)
            self.files.json("FAILURE.json", self.failure)
            self.files.json("COSTS.json", costs)
            self.files.json("RESULT.json", result)
        return 0 if success else 2


def main():
    require(len(sys.argv) == 4, "worker_argv")
    config_path, output, work = map(Path, sys.argv[1:])
    config = json.loads(config_path.read_bytes())
    for name in ("public_support.py", "icl_replay_worker.py"):
        require(sha_file(Path(__file__).parent / name) == config["worker_sources"][name], "worker_source_identity")
    return Replay(config, output, work).execute()


if __name__ == "__main__":
    raise SystemExit(main())
