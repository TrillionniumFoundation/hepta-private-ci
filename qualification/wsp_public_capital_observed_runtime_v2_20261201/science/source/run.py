"""One public capital stored-edit replay. DRAFT protocol refuses model loading."""
import argparse
import hashlib
import importlib
import importlib.metadata
import importlib.util
import inspect
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import sys
import time


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode()


class Budget:
    def __init__(self, owner_start):
        now = time.monotonic()
        if not math.isfinite(owner_start) or not 0 < owner_start <= now:
            raise ValueError("original worker monotonic start is required")
        self.owner_start = owner_start

    def record(self):
        return {"worker_wall_seconds": time.monotonic() - self.owner_start,
                "this_process_cpu_seconds": time.process_time(),
                "external_wait4_cpu_and_provider_cost": None}

    def check(self, cleanup=False):
        r = self.record()
        cpu, wall = (595, 890) if cleanup else (570, 840)
        if r["this_process_cpu_seconds"] > cpu or r["worker_wall_seconds"] > wall:
            raise TimeoutError("fixed replay CPU/wall budget exceeded")


class Output:
    def __init__(self, path):
        self.root = Path(path)
        self.root.mkdir(parents=False, exist_ok=False)
        if shutil.disk_usage(self.root).free < 64 << 20:
            raise OSError("64MiB output free-space admission failed")
        self.sizes = {}

    def _admit(self, name, size):
        if "/" in name or name in ("", ".", "..") or size > 4 << 20:
            raise ValueError("bounded flat output file")
        if len(set(self.sizes) | {name}) > 128:
            raise ValueError("output file count limit")
        if sum(self.sizes.values()) - self.sizes.get(name, 0) + size > 12 << 20:
            raise ValueError("12MiB scientific output limit")

    def write(self, name, value):
        return self.write_bytes(name, canonical(value))

    def write_bytes(self, name, raw):
        if type(raw) is not bytes:
            raise ValueError("exact output bytes required")
        self._admit(name, len(raw))
        tmp = self.root / (name + ".pending")
        with tmp.open("xb") as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, self.root / name)
        self.sizes[name] = len(raw)
        fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def append(self, name, value):
        raw = canonical(value)
        size = self.sizes.get(name, 0) + len(raw)
        self._admit(name, size)
        with (self.root / name).open("ab") as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        self.sizes[name] = size


def module_at(name, path):
    if name in sys.modules:
        raise ValueError("unexpected preloaded replay module")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def source_admission(root, protocol):
    for relative, pin in protocol["source_files"].items():
        path = Path(relative)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("relative source path")
        file = root / path
        if file.is_symlink():
            raise ValueError("source symlink")
        raw = file.read_bytes()
        if len(raw) != pin["bytes"] or hashlib.sha256(raw).hexdigest() != pin["sha256"]:
            raise ValueError("complete source pin: " + relative)


def admitted_version(text, lower, upper):
    # A compatibility envelope, not a claim that every package in it was tested.
    # Local +cu suffixes are recorded. Prerelease/dev/rc packages are refused.
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)(?:\+[A-Za-z0-9.]+)?", text)
    if match is None or not tuple(lower) <= tuple(map(int, match.groups())) < tuple(upper):
        raise ValueError("installed package outside predeclared release API range: " + text)


def dependency_sources():
    result = {}
    for name in ("torch.serialization", "transformers.modeling_utils",
                 "transformers.models.qwen2.modeling_qwen2", "transformers.generation.utils"):
        module = importlib.import_module(name)
        path = Path(inspect.getsourcefile(module) or "")
        if not path.is_file() or path.suffix != ".py":
            raise ValueError("ordinary source-backed model/generation dependency required")
        raw = path.read_bytes()
        result[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                        "path": str(path)}
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--owner-start-monotonic", required=True, type=float)
    args = parser.parse_args()
    budget = Budget(args.owner_start_monotonic)
    out = Output(args.output)
    root = Path(__file__).resolve().parent.parent
    progress = {"schema": "hepta-capital-stored-edit-progress-v1", "status": "STARTED",
                "stage": "SOURCE_ADMISSION", "model_load_calls": 0,
                "tokenizer_load_calls": 0, "cells_completed": 0,
                "batches_completed": 0, "prediction_rows_retained": 0,
                "original_tasks_imported": False, "editor_calls": 0,
                "training_calls": 0, "NDU_world_draws": 0, "cells": []}
    counter = edit = torch = None
    def checkpoint():
        progress["cost_snapshot"] = budget.record()
        if counter is not None:
            progress["forward_work"] = counter.record()
        if edit is not None:
            progress["parameter_work"] = {k: getattr(edit, k) for k in (
                "parameter_hash_passes", "buffer_hash_passes", "delta_words_submitted", "delta_words_api_returned",
                "restore_copy_words_submitted", "restore_copy_words_api_returned")}
        out.write("PROGRESS.json", progress)
    try:
        checkpoint(); budget.check()
        raw_protocol = Path(args.protocol).read_bytes()
        if hashlib.sha256(raw_protocol).hexdigest() != args.protocol_sha256:
            raise ValueError("frozen protocol identity")
        protocol = json.loads(raw_protocol)
        out.write_bytes("PROTOCOL.original.json", raw_protocol)
        if protocol["status"] != "FROZEN_FOR_ONE_PUBLIC_CAPITAL_REPLAY":
            raise ValueError("DRAFT is not executable")
        source_admission(root, protocol)
        I = module_at("hepta_capital_inputs", root / "source/input_contract.py")
        E = module_at("hepta_capital_edit_contract", root / "source/edit_contract.py")
        T = module_at("hepta_capital_torch_operations", root / "source/torch_operations.py")
        raw, split, published, author_run, assets = I.public_inputs(root, protocol)
        original_model_dir = Path(args.model_dir)
        if original_model_dir.is_symlink():
            raise ValueError("model directory symlink")
        model_dir = original_model_dir.resolve()
        if model_dir == out.root.resolve() or out.root.resolve() in model_dir.parents:
            raise ValueError("model/cache must remain outside provider evidence output")
        progress["stage"] = "ASSET_ADMISSION"; checkpoint()
        asset_pins = I.admit_assets(model_dir, assets, budget.check)
        out.write("ASSETS_ADMITTED.json", {"model": I.MODEL, "revision": I.REVISION,
                  "files": asset_pins, "tokenizer_or_model_loaded": False})
        out.write("INPUTS_ADMITTED.json", {"files": protocol["inputs"],
                  "test_order_sha256": hashlib.sha256(I.canonical(split["test"])).hexdigest(),
                  "train_order_sha256": hashlib.sha256(I.canonical(split["train"])).hexdigest(),
                  "original_examples_order_equal": True, "train": 16, "dev": 30, "test": 114})
        # Every dependency is preinstalled. This process never installs or downloads.
        if os.environ.get("CUDA_VISIBLE_DEVICES") not in (None, "0"):
            raise ValueError("one declared CUDA-visible device required")
        os.environ.update(CUDA_VISIBLE_DEVICES="0", HF_HUB_OFFLINE="1",
            TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
            TOKENIZERS_PARALLELISM="false", CUBLAS_WORKSPACE_CONFIG=":4096:8",
            OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
            NUMEXPR_NUM_THREADS="1", WSP_MODEL=I.MODEL)
        sys.dont_write_bytecode = True
        versions = {name: importlib.metadata.version(name) for name in
                    ("torch", "transformers", "tokenizers", "safetensors", "huggingface_hub")}
        runtime = {"python": platform.python_version(), "packages": versions,
                   "machine": platform.machine(), "byteorder": sys.byteorder,
                   "source_numeric_profile_same_as_authors": False}
        out.write("RUNTIME_BEFORE_IMPORT.json", runtime)
        expected = protocol["runtime"]
        compatibility = module_at("hepta_capital_active_runtime_compat", root / "source/runtime_compat.py")
        compatibility.admit_runtime(runtime, expected)
        if (platform.python_implementation() != "CPython" or runtime["machine"] != "x86_64"
                or runtime["byteorder"] != "little"
                or set(expected["package_release_ranges"]) != set(versions)):
            raise ValueError("declared CPython/x86_64/runtime package family required")
        admitted_version(runtime["python"], *expected["python_release_range"])
        for name, value in versions.items():
            admitted_version(value, *expected["package_release_ranges"][name])
        import torch as torch_module
        torch = torch_module
        torch.set_num_threads(1); torch.set_num_interop_threads(1)
        torch.set_grad_enabled(False)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        torch.backends.cudnn.benchmark = False
        torch.backends.cudnn.deterministic = True
        torch.use_deterministic_algorithms(True)
        if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
            raise ValueError("one visible CUDA T4 required; no CPU fallback")
        props = torch.cuda.get_device_properties(0)
        if "T4" not in props.name or (props.major, props.minor) != (7, 5):
            raise ValueError("frozen T4 device family required")
        runtime.update(device_name=props.name, capability=[props.major, props.minor],
            cuda_total_bytes=props.total_memory, cuda_version=torch.version.cuda,
            cudnn_version=torch.backends.cudnn.version(),
            visible_cuda_devices=1, provider_allocated_physical_GPUs=None,
            TF32_matmul=False, TF32_cudnn=False, autocast=False,
            attention_implementation="eager", deterministic_algorithms=True)
        out.write("RUNTIME_GPU.json", runtime)
        deps_before = compatibility.loaded_sources()
        out.write("DEPENDENCY_SOURCES.before.json", deps_before)
        compatibility.admit_sources(deps_before)
        if "weights_only" not in inspect.signature(torch.load).parameters:
            raise ValueError("required safe tensor loader API missing")
        common = module_at("hepta_capital_author_common", root / "author/common.py")
        common.set_task_mode("capital"); common.FIXED_DEMOS = []
        if common.TEMPLATES != protocol["templates"]:
            # JSON lists and original tuple pairs have the same elements but distinct types.
            if {k: list(v) for k, v in common.TEMPLATES.items()} != protocol["templates"]:
                raise ValueError("original four prompt templates changed")
        delta, delta_pins = T.load_delta(raw["delta"], torch, E, author_run)
        out.write("DELTA_ADMITTED.json", {"vectors": delta_pins, "layer": 14,
                                         "unit": 4234, "scalar_changes": 2688})
        budget.check(); progress["stage"] = "ONE_MODEL_LOAD"; checkpoint()
        from transformers import AutoTokenizer, AutoModelForCausalLM
        progress["tokenizer_load_calls"] += 1; checkpoint()
        tok = AutoTokenizer.from_pretrained(str(model_dir), local_files_only=True,
                                           trust_remote_code=False, token=False)
        tok.padding_side = "left"
        if tok.pad_token is None:
            tok.pad_token = tok.eos_token
        if tok.pad_token_id is None:
            raise ValueError("author left-padding token required")
        progress["model_load_calls"] += 1; checkpoint()
        model, loading = AutoModelForCausalLM.from_pretrained(str(model_dir),
            local_files_only=True, trust_remote_code=False, token=False,
            use_safetensors=True, dtype=torch.float32, weights_only=True,
            use_kernels=False, allow_all_kernels=False,
            attn_implementation="eager", output_loading_info=True)
        loading_record = compatibility.normalize_loading_info(loading)
        out.write("MODEL_LOADING.json", loading_record)
        if any(loading_record["fields"][k] for k in ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs")):
            raise ValueError("inexact pretrained parameter loading")
        model = model.to("cuda:0").eval()
        for p in model.parameters():
            p.requires_grad_(False)
        generation_api = compatibility.admit_generation(model)
        out.write("GENERATION_API_ADMISSION.json", generation_api)
        if (type(model).__name__ != "Qwen2ForCausalLM"
                or len(model.model.layers) != 24
                or sum(p.numel() for p in model.parameters()) != 494032768
                or any(p.device.type != "cuda" or p.device.index != 0 for p in model.parameters())
                or generation_api["effective"]["num_beams"] != 1
                or generation_api["effective"]["num_return_sequences"] != 1
                or "logits_to_keep" not in inspect.signature(model.forward).parameters
                or not model._supports_logits_to_keep()):
            raise ValueError("one complete ordinary Qwen2 greedy model required")
        torch.cuda.synchronize(0); budget.check()
        edit = T.FixedEdit(model, torch, E, common, delta, budget.check,
                          lambda: budget.check(cleanup=True))
        out.write("BASE_PARAMETERS.json", edit.initial)
        out.write("BASE_REGISTERED_BUFFERS.json", edit.initial_buffers)
        out.write("MODEL_GENERATION_CONFIG.json", model.generation_config.to_dict())
        max_new = common.set_decoding_length(split["train"] + split["dev"] + split["test"], tok)
        if not 6 <= max_new <= 16:
            raise ValueError("original bounded decoding length")
        demos = [(x, ys[0]) for x, ys in split["train"]]
        prompt_lengths = {}
        for wording in E.WORDINGS:
            common.set_template(wording)
            for kind, ds in (("zero_shot", None), ("ICL16_original_order", demos)):
                prompts = [common.make_prompt(x, ds) for x, _ in split["test"]]
                lengths = [len(x) for x in tok(prompts, padding=False)["input_ids"]]
                if len(lengths) != 114 or max(lengths) > 512:
                    raise ValueError("fixed complete-prompt token bound")
                prompt_lengths[wording + ":" + kind] = lengths
                budget.check()
        out.write("DECODING.json", {"max_new_tokens": max_new, "batch_size": 32,
            "prompt_token_lengths": prompt_lengths, "padding_side": "left",
            "demos": demos, "author_ICL_reference": "first original permutation, not three-permutation mean",
            "maximum_forward_attempts": 1280})
        counter = T.ForwardCounter(model, torch, budget.check,
                                   lambda item: out.append("FORWARDS.jsonl", item))
        progress["stage"] = "FIXED_20_CELLS"; checkpoint()
        for wording in E.WORDINGS:
            common.set_template(wording)
            for arm in E.ARMS:
                budget.check()
                number = len(progress["cells"])
                cell_id = "%02d_%s_%s" % (number, wording, arm)
                counter.cell = cell_id
                work, collected = {}, []
                cell_started_cpu, cell_started_wall = time.process_time(), time.monotonic()
                def emit_cell(current):
                    out.write(cell_id + ".progress.json", current)
                def apply_cell(which):
                    try:
                        edit.apply(which)
                    finally:
                        if edit.last_apply is not None:
                            out.write(cell_id + ".parameters.json", edit.last_apply)
                def evaluate_cell():
                    for begin in range(0, 114, 32):
                        budget.check(); counter.batch = begin // 32
                        prior_attempts, prior_returns = counter.attempted, counter.completed
                        items = split["test"][begin:begin + 32]
                        torch.cuda.synchronize(0)
                        cpu, wall = time.process_time(), time.monotonic()
                        result = common.evaluate(model, tok, items,
                            demos=demos if arm == "KEEP_ICL16" else None,
                            max_new_tokens=max_new, batch_size=32)
                        torch.cuda.synchronize(0)
                        costs = {"cpu_seconds": time.process_time() - cpu,
                                 "cuda_synchronized_wall_seconds": time.monotonic() - wall}
                        n = len(items)
                        if (result["n"] != n or any(len(result[k]) != n for k in
                                ("raw_generations", "generations", "correct"))
                                or any(type(v) is not bool for v in result["correct"])):
                            raise ValueError("complete original evaluator batch outputs")
                        for j, (x, gold) in enumerate(items):
                            row = {"cell": cell_id, "index": begin + j, "x": x,
                                   "gold": gold, "raw_generation": result["raw_generations"][j],
                                   "generation": result["generations"][j],
                                   "correct": result["correct"][j]}
                            out.append("PREDICTIONS.jsonl", row)
                            collected.append(row); progress["prediction_rows_retained"] += 1
                        delta_attempts = counter.attempted - prior_attempts
                        delta_returns = counter.completed - prior_returns
                        out.append("BATCHES.jsonl", {"cell": cell_id, "begin": begin,
                                   "n": n, "cost": costs, "forward_work": counter.record(),
                                   "batch_forward_attempts": delta_attempts,
                                   "batch_forward_returns": delta_returns})
                        # Preserve every returned prediction before rejecting a
                        # framework that did not expose these root calls to hooks.
                        if delta_attempts < 1 or delta_attempts != delta_returns:
                            raise ValueError("nonempty batch requires observed balanced root forward calls")
                        progress["batches_completed"] += 1
                        checkpoint(); budget.check()
                    if len(collected) != 114:
                        raise ValueError("all 114 predictions must return once")
                    return collected
                def restore_cell():
                    restoration = edit.restore()
                    out.write(cell_id + ".restore.json", restoration)
                    return {k: v for k, v in restoration.items()
                            if k not in ("parameters", "registered_buffers")}
                predictions = E.run_transaction(arm, apply_cell, evaluate_cell,
                    restore_cell, emit_cell, work)
                correct = sum(row["correct"] for row in predictions)
                summary = {"cell": cell_id, "wording": wording, "arm": arm,
                    "n": 114, "correct": correct, "accuracy": correct / 114,
                    "exact_accuracy": {"numerator": correct, "denominator": 114},
                    "transaction": work,
                    "cell_including_edit_hash_and_restore_cpu": time.process_time() - cell_started_cpu,
                    "cell_including_edit_hash_and_restore_wall": time.monotonic() - cell_started_wall}
                refkey = {"KEEP": "zs_base", "KEEP_ICL16": "icl_base", "FULL": "zs_edited"}.get(arm)
                if refkey is not None:
                    reference = ({"zs_base": published["acc_zero_shot_base"],
                                  "icl_base": published["acc_icl_base_perms"][0],
                                  "zs_edited": published["acc_zero_shot_edited"]}[refkey]
                                 if wording == "train" else published["templates"][wording][refkey])
                    summary["published_accuracy_reference"] = reference
                    summary["published_reference_is_completion_gate"] = False
                    if wording == "train":
                        summary["saved_example_generation_matches"] = sum(
                            row["generation"] == old[refkey]
                            for row, old in zip(predictions, published["examples"]))
                progress["cells"].append(summary); progress["cells_completed"] += 1
                out.write(cell_id + ".result.json", summary)
                checkpoint(); budget.check()
        if (progress["cells_completed"] != 20 or progress["batches_completed"] != 80
                or progress["prediction_rows_retained"] != 2280 or counter.pending is not None
                or not 80 <= counter.attempted == counter.completed <= 1280):
            raise ValueError("complete fixed coverage and forward-return accounting")
        counter.remove(); torch.cuda.synchronize(0)
        budget.check()
        deps_after = compatibility.loaded_sources()
        out.write("DEPENDENCY_SOURCES.after.json", deps_after)
        compatibility.admit_sources(deps_after)
        if deps_after != deps_before:
            raise ValueError("model/generation source changed")
        source_admission(root, protocol)
        progress.update(status="COMPLETE", stage="COMPLETE",
            limitations={"new_editor_experiment": False, "blind_benchmark": False,
                         "all_224_author_runs_reproduced": False, "new_NDU_or_Hepta_quality": False,
                         "published_numerical_environment_reproduced": False,
                         "GPU_kernel_active_time_measured": False,
                         "ICL_and_weight_edits_have_identical_inference_information": False})
        checkpoint()
        out.write("RESULT.json", progress)
        return 0
    except BaseException as exc:
        progress.update(status="FAILED", error={"type": type(exc).__name__, "message": str(exc)[:2000]})
        # Per-cell transaction already attempts exactly one restore. Never reload,
        # subtract a delta, repeat a cell, or create another model after an error.
        try:
            checkpoint(); out.write("RESULT.json", progress)
        except BaseException as retention:
            print(json.dumps({"status": "FAILED_RETENTION", "error": type(retention).__name__,
                              "original_error": type(exc).__name__}), file=sys.stderr, flush=True)
        return 1
    finally:
        if counter is not None:
            counter.remove()


if __name__ == "__main__":
    raise SystemExit(main())
