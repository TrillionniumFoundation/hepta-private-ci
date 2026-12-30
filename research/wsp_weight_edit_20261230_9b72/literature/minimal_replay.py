#!/usr/bin/env python3
"""Offline published-delta replay. Default is metadata inspection, not execution.

No downloads, optimizer, backward pass, editor API, or model publication.
Original scorer/data utilities are loaded only after frozen Git blob checks.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import sys
import time

HERE = Path(__file__).resolve().parent


def digest_file(path, algorithm="sha256", git_blob=False):
    h = hashlib.new(algorithm)
    if git_blob:
        h.update(b"blob " + str(path.stat().st_size).encode() + b"\0")
    with path.open("rb") as src:
        for data in iter(lambda: src.read(1024 * 1024), b""):
            h.update(data)
    return h.hexdigest()


def atomic_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    os.replace(temporary, path)


def inspect(args, protocol):
    manifest = json.loads((HERE / protocol["source_manifest"]).read_text())
    entries = {entry["path"]: entry for entry in manifest["files"]}
    needed = ["wsp/common.py", "wsp/tasks.py", "LICENSE",
              f"results/v2/{protocol['run']}.json", protocol["delta_path"]]
    checks = []
    for name in needed:
        path = args.upstream_dir / name
        entry = entries[name]
        present = path.is_file()
        valid = (present and path.stat().st_size == entry["size_bytes"] and
                 digest_file(path, "sha1", True) == entry["git_blob_sha1"])
        checks.append({"path": str(path), "present": present, "valid": valid,
                       "expected_bytes": entry["size_bytes"],
                       "git_blob_sha1": entry["git_blob_sha1"]})
    libraries = {}
    for name in ("torch", "transformers", "numpy", "safetensors"):
        try:
            libraries[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            libraries[name] = None
    model_ok = False
    if args.model_dir:
        path = args.model_dir / protocol["model_file"]
        # Hashing the 988 MB file occurs only for explicit execution.
        model_ok = path.is_file() and path.stat().st_size == protocol["model_file_bytes"]
    return {"mode": "source_inspection", "executed": False,
            "source_commit": protocol["source_commit"], "files": checks,
            "libraries": libraries, "model_size_present": model_ok,
            "model_digest_not_checked_in_inspection_mode": True,
            "ready_for_execution": all(x["valid"] for x in checks) and
                all(libraries.values()) and model_ok}


def execute(args, protocol, preflight):
    if not preflight["ready_for_execution"]:
        raise RuntimeError("Missing or mismatched frozen artifacts/libraries. No download attempted.")
    if args.output is None or args.model_dir is None:
        raise ValueError("--execute requires --model-dir and --output")
    model_path = args.model_dir / protocol["model_file"]
    if digest_file(model_path) != protocol["model_file_sha256"]:
        raise RuntimeError("Official model SHA-256 mismatch")
    if args.output.exists():
        raise FileExistsError("Use a fresh output filename to preserve every run")
    for name in ("config.json", "tokenizer.json", "tokenizer_config.json", "generation_config.json"):
        if not (args.model_dir / name).is_file():
            raise FileNotFoundError(f"Missing local model file: {name}")
    for name in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE"):
        os.environ[name] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.set_grad_enabled(False)
    torch.manual_seed(0)
    if torch.cuda.is_available():
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
    if args.device.startswith("cuda") and not torch.cuda.is_available():
        raise RuntimeError("CUDA requested but unavailable")

    # Import only two audited modules, not an arbitrary package __init__.
    def import_source(name, relative):
        spec = importlib.util.spec_from_file_location(name, args.upstream_dir / relative)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    common = import_source("paper_replay_common", "wsp/common.py")
    tasks = import_source("paper_replay_tasks", "wsp/tasks.py")
    train, dev, test = tasks.get_split(protocol["task"], protocol["split_seed"])
    if [len(train), len(dev), len(test)] != [protocol["n_demo"], protocol["n_dev"], protocol["n_test"]]:
        raise RuntimeError("Frozen data split mismatch")
    demos = [(x, ys[0]) for x, ys in train]
    dataset_sha = hashlib.sha256(json.dumps([train, dev, test], ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    report = {"status": "running", "experiment": "published_delta_replay_not_editor_search",
              "protocol": protocol, "protocol_sha256": digest_file(HERE / "REPLAY_PROTOCOL.json"),
              "source_commit": protocol["source_commit"], "preflight": preflight,
              "python": sys.version, "platform": platform.platform(), "device": args.device,
              "model_files": [{"name": p.name, "bytes": p.stat().st_size, "sha256": digest_file(p)}
                              for p in sorted(args.model_dir.iterdir()) if p.is_file() and
                              p.name in {"model.safetensors", "config.json", "tokenizer.json",
                                         "tokenizer_config.json", "generation_config.json", "merges.txt", "vocab.json", "LICENSE"}],
              "dataset_sha256": dataset_sha, "conditions": {}, "restoration_checks": [],
              "backward_steps": 0, "editor_api_calls": 0,
              "preservation_suite": "not_run_in_minimal_pilot"}
    started = time.perf_counter()
    deadline = started + protocol["resource_plan"]["max_wall_seconds"]
    old_alarm = None
    if hasattr(signal, "SIGALRM"):
        def timeout_handler(signum, frame):
            raise TimeoutError("Frozen replay wall budget exhausted")
        old_alarm = signal.signal(signal.SIGALRM, timeout_handler)
        signal.alarm(protocol["resource_plan"]["max_wall_seconds"])
    saved = {}
    weights = {}
    model = None
    hook = None
    forward = {"calls": 0, "input_slots": 0}
    try:
        tok = AutoTokenizer.from_pretrained(str(args.model_dir), local_files_only=True, trust_remote_code=False)
        tok.padding_side = protocol["padding_side"]
        if tok.pad_token is None:
            tok.pad_token = tok.eos_token
        model = AutoModelForCausalLM.from_pretrained(
            str(args.model_dir), torch_dtype=torch.float32,
            local_files_only=True, trust_remote_code=False, use_safetensors=True)
        model = model.to(args.device).eval()
        for parameter in model.parameters():
            parameter.requires_grad_(False)
        if sum(p.numel() for p in model.parameters()) != protocol["model_parameters"]:
            raise RuntimeError("Unexpected model parameter count")
        report["attention_implementation"] = getattr(model.config, "_attn_implementation", None)
        max_new_tokens = common.set_decoding_length(train + dev + test, tok)
        report["max_new_tokens"] = max_new_tokens
        report["generation_config"] = model.generation_config.to_dict()
        weights = dict(model.named_parameters())
        raw = torch.load(args.upstream_dir / protocol["delta_path"], map_location="cpu", weights_only=True)["delta"]
        edit = {}
        for name, data in raw.items():
            if "dense" in data:
                values = data["dense"].flatten()
                idx = values.nonzero().flatten()
                val, shape = values[idx], tuple(data["dense"].shape)
            else:
                idx, val, shape = data["idx"], data["val"], tuple(data["shape"])
            if name not in weights or tuple(weights[name].shape) != shape:
                raise ValueError("Unexpected delta tensor shape/name")
            if idx.dtype != torch.int64 or idx.ndim != 1 or val.ndim != 1 or idx.numel() != val.numel():
                raise ValueError("Malformed sparse patch")
            if idx.numel() != idx.unique().numel() or (idx < 0).any() or (idx >= weights[name].numel()).any():
                raise ValueError("Invalid or duplicate delta indices")
            if not torch.isfinite(val).all() or (val == 0).any():
                raise ValueError("Non-finite or zero values in declared sparse support")
            edit[name] = (idx.to(args.device), val.float().to(args.device))
            saved[name] = weights[name].detach().clone()
        if sum(idx.numel() for idx, _ in edit.values()) != protocol["delta_changed_parameters"]:
            raise ValueError("Unexpected edit support size")

        def restore(label):
            for name, original in saved.items():
                weights[name].copy_(original)
            equal = all(torch.equal(weights[name], original) for name, original in saved.items())
            report["restoration_checks"].append({"label": label, "bitwise_equal_touched_tensors": equal})
            if not equal:
                raise RuntimeError("Restoration failed")

        def count_forward(module, positional, kwargs):
            if time.perf_counter() > deadline:
                raise TimeoutError("Frozen replay wall budget exhausted")
            forward["calls"] += 1
            ids = kwargs.get("input_ids", positional[0] if positional else None)
            if ids is not None:
                forward["input_slots"] += ids.numel()
            if forward["calls"] > protocol["resource_plan"]["max_forward_calls"]:
                raise RuntimeError("Frozen forward-call budget exhausted")

        hook = model.register_forward_pre_hook(count_forward, with_kwargs=True)

        def evaluate(label, context=None):
            before = dict(forward)
            start = time.perf_counter()
            if args.device.startswith("cuda"):
                torch.cuda.synchronize()
            result = common.evaluate(model, tok, test, context, batch_size=protocol["batch_size"])
            if args.device.startswith("cuda"):
                torch.cuda.synchronize()
            strict = [common.normalize(g) in {common.normalize(y) for y in ys}
                      for g, (_, ys) in zip(result["raw_generations"], test)]
            result["strict_normalized_first_line_accuracy"] = sum(strict) / len(strict)
            result["strict_correct"] = strict
            result["wall_seconds"] = time.perf_counter() - start
            result["forward_calls"] = forward["calls"] - before["calls"]
            result["forward_input_slots"] = forward["input_slots"] - before["input_slots"]
            base = report["conditions"].get("base_zero_shot")
            if base:
                result["fixed_vs_base"] = sum(not b and c for b, c in zip(base["correct"], result["correct"]))
                result["broken_vs_base"] = sum(b and not c for b, c in zip(base["correct"], result["correct"]))
            report["conditions"][label] = result
            atomic_json(args.output, report)
            print(json.dumps({"event": "condition_complete", "condition": label,
                              "accuracy": result["accuracy"], "strict_accuracy": result["strict_normalized_first_line_accuracy"]}), flush=True)

        def apply_patch(seed=None):
            stats = {}
            generator = torch.Generator(device="cpu").manual_seed(seed) if seed is not None else None
            for name, (idx, val) in edit.items():
                candidate = val
                if generator is not None:
                    noise = torch.randn(val.shape, generator=generator, dtype=torch.float64)
                    noise *= val.double().cpu().norm() / noise.norm()
                    candidate = noise.to(device=val.device, dtype=val.dtype)
                weights[name].view(-1)[idx] += candidate
                realized = weights[name] - saved[name]
                changed_indices = realized.flatten().nonzero().flatten()
                changed = changed_indices.numel()
                support_equal = torch.equal(changed_indices.sort().values, idx.sort().values)
                norm_error = abs(float(candidate.double().norm()) / float(val.double().norm()) - 1.0)
                stats[name] = {"support_size": idx.numel(), "author_delta_norm": float(val.double().norm()),
                               "proposed_norm": float(candidate.double().norm()),
                               "realized_norm": float(realized.double().norm()), "realized_changed": changed,
                               "realized_support_equal": support_equal,
                               "proposed_relative_norm_error": norm_error}
                if not support_equal or norm_error > 1e-6:
                    raise RuntimeError("Patch support or proposed norm control failed")
            return stats

        evaluate("base_zero_shot")
        evaluate("base_16_shot", demos)
        report["author_patch_stats"] = apply_patch()
        evaluate("author_delta")
        restore("after_author")
        report["random_patch_stats"] = {}
        for seed in protocol["random_seeds"]:
            report["random_patch_stats"][str(seed)] = apply_patch(seed)
            evaluate(f"random_{seed}")
            restore(f"after_random_{seed}")
        evaluate("restored_zero_shot")
        baseline = report["conditions"]["base_zero_shot"]
        restored = report["conditions"]["restored_zero_shot"]
        report["restore_generations_equal"] = baseline["raw_generations"] == restored["raw_generations"]
        reference = protocol["reference_scores"]
        mapping = {"base_zero_shot": "base_zero_shot", "base_16_shot": "base_16_shot_first_order", "author_delta": "author_delta"}
        report["published_score_checks"] = {name: abs(report["conditions"][name]["accuracy"] - reference[key]) <= protocol["reference_tolerance_absolute"] for name, key in mapping.items()}
        report["status"] = "completed" if report["restore_generations_equal"] else "restore_generation_mismatch"
    except Exception as error:
        report["status"] = "failed"
        report["error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        if hook is not None:
            hook.remove()
        if saved:
            for name, original in saved.items():
                weights[name].copy_(original)
            report["finally_restored"] = all(torch.equal(weights[name], original) for name, original in saved.items())
        report["total_wall_seconds"] = time.perf_counter() - started
        report["forward_totals"] = forward
        report["max_rss_platform_units"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        if args.device.startswith("cuda") and torch.cuda.is_available():
            report["cuda_peak_allocated_bytes"] = torch.cuda.max_memory_allocated()
            report["cuda_peak_reserved_bytes"] = torch.cuda.max_memory_reserved()
            report["gpu_name"] = torch.cuda.get_device_name()
        atomic_json(args.output, report)
        if old_alarm is not None:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, old_alarm)
    print(json.dumps({"status": report["status"], "output": str(args.output), "published_score_checks": report["published_score_checks"]}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="Run the frozen offline experiment; default only inspects files")
    parser.add_argument("--upstream-dir", type=Path, default=HERE / "upstream")
    parser.add_argument("--model-dir", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()
    protocol = json.loads((HERE / "REPLAY_PROTOCOL.json").read_text())
    result = inspect(args, protocol)
    if not args.execute:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    execute(args, protocol, result)


if __name__ == "__main__":
    main()
