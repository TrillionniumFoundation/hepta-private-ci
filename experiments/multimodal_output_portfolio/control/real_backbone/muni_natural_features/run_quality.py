#!/usr/bin/env python3
"""Exact CLIP/MUNI natural-image feature pilot; all predeclared outcomes retained."""
import argparse
import gc
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import signal
import sys
import time
import traceback

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
import numpy as np
from PIL import Image
import torch

import quality_contract as C
import quality_precision as P
from quality_components import ClipMeter, LinearMeter, load_clip_visual, load_muni, module_hashes, official_preprocess, tensor_sha
from quality_metrics import evaluate, paired, summarize

PACKAGES = ("torch", "torchvision", "numpy", "Pillow", "einops")

def package_versions():
    return {name: importlib.metadata.version(name) for name in PACKAGES}

def timeout_handler(signum, frame):
    raise TimeoutError("300-second source science cap")

def finite(value, shape):
    if tuple(value.shape) != tuple(shape) or not torch.isfinite(value).all():
        raise AssertionError("Finite expected feature geometry")

def numpy_value(value):
    return value.detach().cpu().numpy().copy()

def synchronize(device):
    if device.type == "cuda":
        torch.cuda.synchronize(device)

def validate_admission(path, here):
    admission = C.read_json(path)
    if admission.get("schema") != "muni-natural-feature-admission-v1" or admission.get("complete") is not True:
        raise AssertionError("Complete prospective resource admission is required")
    if admission["route"] not in C.ROUTES or admission["resource_contract"] != C.ROUTES[admission["route"]]:
        raise AssertionError("Frozen resource route")
    if admission["package_versions"] != package_versions():
        raise AssertionError("Dependency version lock changed since admission")
    if admission["quality_output_observed"] is not False:
        raise AssertionError("Resource choice must precede first quality observation")
    for row in admission["source_files"]:
        C.checked(row["path"], row["sha256"], row["bytes"])
    for required in (Path(__file__).resolve(), (here / "quality_precision.py").resolve()):
        source_entry = [r for r in admission["source_files"] if Path(r["path"]).resolve() == required]
        if len(source_entry) != 1:
            raise AssertionError("Admission must bind this exact runner and precision helper")
    if admission.get("precision_profile") != P.expected(admission["route"]):
        raise AssertionError("A new prospective precision admission is required")
    C.checked(here / "cost_plan.json", C.COST_PLAN_SHA)
    C.checked(here / "image_assets.json", C.IMAGE_MANIFEST_SHA)
    prerequisite = C.read_json(C.checked(here / "prerequisite_summary.json", C.PREREQUISITE_SHA))
    if not prerequisite["complete"] or not prerequisite["weights_unchanged"] or prerequisite["natural_media_evaluated"]:
        raise AssertionError("Prior actual-component prerequisite binding")
    if prerequisite["checkpoint_sha256"] != C.MUNI_SHA:
        raise AssertionError("Prerequisite weight identity")
    return admission, prerequisite

def load_statistics(root):
    values, receipts = [], []
    for name in ("unclip_img_mean.pt", "unclip_img_std.pt"):
        expected = C.STATS[name]
        path = C.checked(Path(root) / name, expected["sha256"], expected["bytes"])
        value = torch.load(path, weights_only=True, map_location="cpu")
        if not isinstance(value, torch.Tensor) or value.dtype != torch.float32 or tuple(value.shape) != (1, 768):
            raise AssertionError("Exact original statistic tensor")
        if not torch.isfinite(value).all() or tensor_sha(value) != expected["tensor_sha256"]:
            raise AssertionError("Original statistic logical identity")
        if name.endswith("std.pt") and not (value > 0).all():
            raise AssertionError("Strictly positive original standard deviation")
        values.append(value)
        receipts.append({**C.descriptor(path), "tensor_sha256": tensor_sha(value), "shape": list(value.shape)})
    return values[0], values[1], receipts

def load_images(root, source_root, manifest):
    preprocess, ast_sha = official_preprocess(source_root)
    tensors, rows = [], []
    for index, entry in enumerate(manifest["images"]):
        path = C.checked(Path(root) / entry["name"], entry["sha256"])
        with Image.open(path) as original:
            original.load()
            original_mode, size = original.mode, list(original.size)
            image = original.convert("RGB")
            decoded = np.asarray(image, dtype=np.uint8).copy()
            tensor = preprocess(image)
        finite(tensor, (3, 224, 224))
        if tensor.dtype != torch.float32:
            raise AssertionError("Official preprocessing float32")
        tensors.append(tensor)
        rows.append({"index": index, "name": entry["name"], "source_url": entry["url"],
                     "raw_file": C.descriptor(path), "original_mode": original_mode,
                     "original_size": size, "rgb_shape": list(decoded.shape),
                     "decoded_rgb_sha256": hashlib.sha256(decoded.tobytes()).hexdigest(),
                     "preprocessed_sha256": tensor_sha(tensor)})
    if len(tensors) != C.IMAGES:
        raise AssertionError("Complete image cohort")
    return torch.stack(tensors), rows, ast_sha

def finalize_publication(output, report, started):
    """Check source time after all final writes and descriptor hashes.

    At most one failure-only republication is allowed. It never reruns neural
    work. The final stdout write itself remains inside the outer 360s bound.
    """
    report["elapsed_seconds_scope"] = "before_final_result_manifest_publication"

    def publish():
        C.save(output / "result.json", report)
        files = [{**C.descriptor(path), "path": path.name}
                 for path in sorted(output.iterdir())
                 if path.is_file() and path.name != "artifact-manifest.json"]
        C.save(output / "artifact-manifest.json", {
            "schema": "muni-natural-feature-science-manifest-v1",
            "complete": report["complete"], "weights_bundled": False, "files": files})
        return {"complete": report["complete"],
                "result": C.descriptor(output / "result.json"),
                "manifest": C.descriptor(output / "artifact-manifest.json"),
                "completed_plans": len(report["rows"]), "errors": list(report["failures"])}

    attempts, publication_complete = 1, True
    try:
        summary = publish()
        observed = time.perf_counter() - started
        if not 0 <= observed <= C.SCIENCE_SECONDS:
            raise TimeoutError("Final result/manifest publication exceeded 300-second source cap.")
    except Exception:
        report["complete"] = False
        report["failures"].append("Final publication failure:\n" + traceback.format_exc())
        attempts = 2
        try:
            summary = publish()
        except Exception:
            publication_complete = False
            report["failures"].append("Failure receipt publication also failed:\n" + traceback.format_exc())
            summary = {"complete": False, "result": None, "manifest": None,
                       "completed_plans": len(report["rows"])}
        observed = time.perf_counter() - started
    deadline_met = 0 <= observed <= C.SCIENCE_SECONDS
    summary.update(
        complete=report["complete"] and publication_complete and deadline_met,
        errors=list(report["failures"]),
        publication_complete=publication_complete,
        final_publication_observed_seconds=observed,
        source_deadline_met=deadline_met,
        final_publication_attempts=attempts,
        final_stdout_covered_by_outer_supervisor=True)
    summary["required_exit_code"] = 0 if summary["complete"] else 4
    return summary

def main(args):
    started, cpu_started = time.perf_counter(), time.process_time()
    here = Path(__file__).resolve().parent
    output = Path(args.output).resolve()
    if output.exists() and any(output.iterdir()):
        raise ValueError("Use one new science output directory; never overwrite or retry an unknown job")
    output.mkdir(parents=True, exist_ok=True)
    report = {"schema": C.SCHEMA, "complete": False, "failures": [],
              "source_sha256": C.sha(__file__), "protocol_sha256": C.sha(here / "PROTOCOL.md"),
              "training_steps": 0, "self_reconstruction": True, "pixel_output": False,
              "natural_media_evaluated": False, "natural_feature_forward_completed": False,
              "input_integrity_checks": [], "heldout_population_claim": False,
              "model_selection": False, "phases": {}, "rows": [], "baseline_rows": [],
              "paired_image_summaries": [], "fixed_cost": C.formula_cost(),
              "replication_scope": "Eight fixed images; noise repeats and context interventions share targets. Descriptive only."}
    arrays, generated_arrays, noise_arrays, pair_arrays = {}, {}, {}, {}
    clip_binding, muni_binding, image_rows, ledgers = {}, {}, [], {}
    device = torch.device("cpu")
    active_precision = None
    report["precision_boundary_checks"] = 0
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(C.SCIENCE_SECONDS)
    def guard():
        if time.perf_counter() - started > C.SCIENCE_SECONDS:
            raise TimeoutError("Frozen science time cap")
        if active_precision is not None:
            if P.check(torch, active_precision["route"]) != active_precision:
                raise AssertionError("Precision drifted after prospective admission")
            report["precision_boundary_checks"] += 1
    try:
        admission, prerequisite = validate_admission(args.admission, here)
        report["admission"] = C.descriptor(args.admission)
        report["route"] = admission["route"]
        report["resource_contract"] = admission["resource_contract"]
        report["resource_route_evidence"] = admission["route_evidence"]
        config = admission["paths"]
        device = torch.device("cuda:0" if admission["resource_contract"]["device"] == "cuda" else "cpu")
        if output != Path(admission["scientific_output"]).resolve():
            raise AssertionError("Use the output path frozen by resource admission")
        if device.type == "cuda":
            if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
                raise AssertionError("Exact admitted actual T4 required")
            torch.cuda.reset_peak_memory_stats()
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.set_grad_enabled(False)
        torch.use_deterministic_algorithms(True)
        active_precision = P.configure(torch, admission["route"])
        if active_precision != admission["precision_profile"]:
            raise AssertionError("Runtime precision differs from frozen admission")
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
        if os.environ["CUBLAS_WORKSPACE_CONFIG"] != ":4096:8":
            raise AssertionError("Frozen deterministic CUBLAS setting")
        report["runtime"] = {"python": platform.python_version(), "packages": package_versions(),
                             "device": str(device), "device_name": torch.cuda.get_device_name(0) if device.type == "cuda" else "CPU reference",
                             "cuda_version": torch.version.cuda, "cuda_available": torch.cuda.is_available(),
                             "threads": torch.get_num_threads(), "interop_threads": torch.get_num_interop_threads(),
                             "clip_precision": admission["resource_contract"]["clip_precision"],
                             "muni_dtype": "torch.float32", "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
                             "matmul_tf32": torch.backends.cuda.matmul.allow_tf32,
                             "cudnn_tf32": torch.backends.cudnn.allow_tf32,
                             "precision_profile": active_precision,
                             "AMP": active_precision["cpu_autocast"] or active_precision["cuda_autocast"],
                             "torch_compile": False}
        report["prior_actual_component"] = {"summary_sha256": C.PREREQUISITE_SHA,
                                            "git_blob": C.PREREQUISITE_GIT_BLOB, "executed_again": False,
                                            "actual_selected_parameters": prerequisite["selected_parameters"]}
        t = time.perf_counter()
        mean_cpu, std_cpu, stat_receipts = load_statistics(config["stats_root"])
        manifest = C.read_json(here / "image_assets.json")
        images, image_rows, prep_ast = load_images(config["images_root"], here / "upstream", manifest)
        report["preprocessing"] = {"official_transform_ast_sha256": prep_ast, "statistics": stat_receipts,
                                   "l2_normalized_before_muni": False, "rgb_then_official_transform": True}
        arrays["preprocessed_images"] = numpy_value(images)
        arrays["original_mean"] = numpy_value(mean_cpu)
        arrays["original_std"] = numpy_value(std_cpu)
        report["phases"]["preprocessing_seconds"] = time.perf_counter() - t
        guard()
        t = time.perf_counter()
        clip, clip_binding = load_clip_visual(config["clip_checkpoint"], here / "upstream", device)
        guard()
        report["phases"]["clip_binding_seconds"] = time.perf_counter() - t
        clip_meter = ClipMeter(clip)
        t = time.perf_counter()
        raw = clip(images.to(device=device, dtype=clip.conv1.weight.dtype))
        synchronize(device)
        report["natural_feature_forward_completed"] = True
        guard()
        raw = raw.float()
        finite(raw, (8, 768))
        report["phases"]["clip_forward_seconds"] = time.perf_counter() - t
        ledgers["clip"] = clip_meter.report()
        clip_meter.close()
        if ledgers["clip"]["dense_mac"] != C.formula_cost()["clip_batch"]:
            raise AssertionError("Actual CLIP dense geometry differs from prospective cost")
        active_hashes = module_hashes(clip)
        if active_hashes != {row["name"]: row["active_sha256"] for row in clip_binding["state_bindings"]}:
            raise AssertionError("CLIP weights or buffers changed during forward")
        if any(p.grad is not None or p.requires_grad for p in clip.parameters()):
            raise AssertionError("CLIP must remain frozen")
        clip_binding["weights_unchanged"] = True
        arrays["raw_clip_features"] = numpy_value(raw)
        # Sequential residence keeps the CPU reference within its fixed memory contract.
        del clip, clip_meter, images
        gc.collect()
        if device.type == "cuda":
            torch.cuda.empty_cache()
        mean, std = mean_cpu.to(device), std_cpu.to(device)
        target = (raw - mean) / std
        finite(target, (8, 768))
        arrays["standardized_target"] = numpy_value(target)
        guard()
        t = time.perf_counter()
        models, upstream, muni_binding = load_muni(config, device)
        report["phases"]["muni_binding_seconds"] = time.perf_counter() - t
        encoder_meter = LinearMeter(models["image_encoder_net"])
        flow_meter = LinearMeter(models["image_decoder_net"], is_flow=True)
        # Every flow call checks the time and precision boundaries before/after execution.
        flow_guard = models["image_decoder_net"].register_forward_pre_hook(lambda model, values: guard())
        flow_post_guard = models["image_decoder_net"].register_forward_hook(lambda model, values, result: guard())
        t = time.perf_counter()
        guard()
        encoded = models["image_encoder_net"](target)
        guard()
        finite(encoded, (8, 1, 1536))
        mu, logvar = upstream["split_posterior_features"](encoded, -2.)
        finite(mu, (8, 1, 768))
        finite(logvar, (8, 1, 768))
        synchronize(device)
        report["phases"]["muni_encoder_seconds"] = time.perf_counter() - t
        arrays["posterior_encoded"] = numpy_value(encoded)
        arrays["posterior_mean"] = numpy_value(mu)
        arrays["posterior_logvar"] = numpy_value(logvar)
        if encoder_meter.calls != 1 or encoder_meter.macs != C.formula_cost()["encoder_batch"]:
            raise AssertionError("Actual image encoder ledger")
        means_np, std_np = arrays["original_mean"], arrays["original_std"]
        target_np, raw_np = arrays["standardized_target"], arrays["raw_clip_features"]
        values_by_case = {}
        noise_by_seed = {}
        for seed in C.FLOW_SEEDS:
            g = torch.Generator(device="cpu").manual_seed(seed)
            initial = torch.randn((8, 1, 768), generator=g, dtype=torch.float32)
            noise_arrays[f"seed{seed}__flow_noise"] = numpy_value(initial)
            noise_arrays[f"seed{seed}__flow_generator_final_state"] = numpy_value(g.get_state())
            posterior_g = torch.Generator(device="cpu").manual_seed(seed + C.POSTERIOR_SEED_OFFSET)
            epsilon = torch.randn((8, 1, 768), generator=posterior_g, dtype=torch.float32)
            noise_arrays[f"seed{seed}__posterior_epsilon"] = numpy_value(epsilon)
            noise_arrays[f"seed{seed}__posterior_generator_final_state"] = numpy_value(posterior_g.get_state())
            noise_by_seed[seed] = initial
            initial = initial.to(device)
            initial_expected_sha = tensor_sha(initial)
            epsilon = epsilon.to(device)
            for posterior_type in C.POSTERIOR_TYPES:
                z = mu if posterior_type == "mean" else mu + torch.exp(logvar / 2) * epsilon
                finite(z, (8, 1, 768))
                arrays[f"seed{seed}__{posterior_type}__context"] = numpy_value(z)
                for context_type in C.CONTEXT_TYPES:
                    context = z if context_type == "matched" else z[(torch.arange(8, device=device) + 1) % 8]
                    context_expected_sha = tensor_sha(context)
                    for steps in C.STEPS:
                        guard()
                        key = f"seed{seed}_{posterior_type}_{context_type}_steps{steps}"
                        decoder = upstream["FlowDecoderAdapter"](
                            models["image_decoder_net"], 0, noise_scale=1.,
                            sampler_steps=steps, sampler_method="euler", sampler_schedule="linear",
                            sampler_cfg_scale=4., scheduler_eps=.05, sampler_eps=.05,
                            pred_type="v", layout="feature")
                        before_calls, before_mac = flow_meter.calls, flow_meter.macs
                        tick = time.perf_counter()
                        noise_before, context_before = tensor_sha(initial), tensor_sha(context)
                        if noise_before != initial_expected_sha or context_before != context_expected_sha:
                            raise AssertionError("Paired sampler inputs changed before a plan")
                        integrity = {"key": key, "initial_noise_sha256_before": noise_before,
                                     "context_sha256_before": context_before}
                        try:
                            final = decoder.sample(context, init_noise=initial)
                        finally:
                            integrity["initial_noise_sha256_after"] = tensor_sha(initial)
                            integrity["context_sha256_after"] = tensor_sha(context)
                            integrity["inputs_unchanged"] = (
                                integrity["initial_noise_sha256_after"] == noise_before
                                and integrity["context_sha256_after"] == context_before)
                            report["input_integrity_checks"].append(integrity)
                            if not integrity["inputs_unchanged"]:
                                raise AssertionError("Upstream sampler mutated a shared paired input")
                        synchronize(device)
                        finite(final, (8, 768))
                        elapsed = time.perf_counter() - tick
                        calls, mac = flow_meter.calls - before_calls, flow_meter.macs - before_mac
                        expected_mac = steps * 8 * (69206016 + 68026368)
                        if calls != 2 * steps or mac != expected_mac:
                            raise AssertionError("Actual per-plan NFE/MAC")
                        values = evaluate(numpy_value(final), target_np, raw_np, means_np, std_np)
                        values_by_case[(seed, posterior_type, context_type, steps)] = values
                        generated_arrays.update({key + "__" + name: value for name, value in values.items()})
                        report["rows"].append({"key": key, "seed": seed, "posterior": posterior_type,
                                               "context": context_type, "steps": steps, **summarize(values),
                                               "batch_nfe": calls, "dense_mac": mac, "elapsed_seconds": elapsed,
                                               "flow_trace_start": before_calls, "flow_trace_stop": flow_meter.calls,
                                               "context_sha256": tensor_sha(context),
                                               "initial_noise_sha256": tensor_sha(initial),
                                               "inputs_unchanged": integrity["inputs_unchanged"]})
                        report["natural_media_evaluated"] = True
                        C.save(output / "progress.json", {"complete": False, "completed_plans": len(report["rows"]),
                                                         "total_plans": 36, "elapsed_seconds": time.perf_counter() - started})
        for name, standardized in [("identity_copy", target_np), ("standardized_zero", np.zeros_like(target_np))] + [
                (f"initial_noise_seed{seed}", numpy_value(noise_by_seed[seed])[:, 0]) for seed in C.FLOW_SEEDS]:
            values = evaluate(standardized, target_np, raw_np, means_np, std_np)
            generated_arrays.update({"baseline_" + name + "__" + key: value for key, value in values.items()})
            report["baseline_rows"].append({"name": name, **summarize(values)})
        for posterior_type in C.POSTERIOR_TYPES:
            for steps in C.STEPS:
                per_seed = []
                for seed in C.FLOW_SEEDS:
                    effect = paired(values_by_case[(seed, posterior_type, "matched", steps)],
                                    values_by_case[(seed, posterior_type, "cyclic_shift_1", steps)])
                    per_seed.append(effect)
                    pair_arrays.update({f"seed{seed}_{posterior_type}_steps{steps}__{name}": value
                                        for name, value in effect.items()})
                for name in ("mse_reduction", "raw_target_cosine_gain", "recall_at_1_gain",
                             "recall_at_3_gain", "reciprocal_rank_gain"):
                    matrix = np.stack([value[name] for value in per_seed])
                    image_mean = matrix.mean(0)
                    pair_arrays[f"{posterior_type}_steps{steps}__{name}__image_mean"] = image_mean
                    report["paired_image_summaries"].append({
                        "posterior": posterior_type, "steps": steps, "effect": name,
                        "positive_means_matched_better": True, "image_order": [r["name"] for r in image_rows],
                        "image_means_across_three_noise_draws": [float(x) if np.isfinite(x) else None for x in image_mean],
                        "mean_over_images": float(image_mean.mean()) if np.isfinite(image_mean).all() else None,
                        "defined_images": int(np.isfinite(image_mean).sum())})
        ledgers["image_encoder"] = encoder_meter.report()
        ledgers["image_flow"] = flow_meter.report()
        flow_guard.remove()
        flow_post_guard.remove()
        encoder_meter.close()
        flow_meter.close()
        expected = C.formula_cost()
        contexts = ledgers["image_flow"]["contexts"]
        for context_name, sample_mac in [("conditional", 69206016), ("unconditional_context_none", 68026368)]:
            actual = contexts[context_name]
            if actual["batch_calls"] != 396 or actual["sample_calls"] != 3168 or actual["mac"] != 3168 * sample_mac:
                raise AssertionError("Whole grid conditional/unconditional ledger")
        if len(report["rows"]) != 36 or ledgers["image_flow"]["batch_calls"] != 792:
            raise AssertionError("Whole cohort completeness")
        if any(row["class_labels"] != [0] * 8 for row in ledgers["image_flow"]["trace"]):
            raise AssertionError("Exact context-null CFG class semantics")
        actual_neural = ledgers["clip"]["dense_mac"] + ledgers["image_encoder"]["linear_mac"] + ledgers["image_flow"]["linear_mac"]
        if actual_neural != expected["neural_dense_mac"]:
            raise AssertionError("Whole experiment observed dense MAC")
        report["actual_cost"] = {"neural_dense_mac": actual_neural, "gallery_dense_mac": 328 * 8 * 768,
                                 "total_counted_dense_mac": actual_neural + 328 * 8 * 768,
                                 "flow_batch_nfe": 792, "flow_sample_nfe": 6336,
                                 "cost_kind": "Dense mathematical MAC from actual observed calls/shapes; no hardware throughput claim."}
        for binding in muni_binding["bindings"]:
            model = models[binding["model"]]
            hashes = module_hashes(model)
            if hashes != {row["parameter"]: row["sha256"] for row in binding["tensor_bindings"]}:
                raise AssertionError("MUNI frozen weights changed")
            if any(parameter.grad is not None or parameter.requires_grad for parameter in model.parameters()):
                raise AssertionError("MUNI gradient state changed")
        muni_binding["weights_unchanged"] = True
        report["all_weights_unchanged"] = True
        if device.type == "cuda":
            report["gpu_peak_allocated_bytes"] = torch.cuda.max_memory_allocated()
            if report["gpu_peak_allocated_bytes"] > admission["resource_contract"]["gpu_peak_max_bytes"]:
                raise AssertionError("Frozen GPU peak bound")
        guard()
        report["complete"] = True
    except Exception:
        report["failures"].append(traceback.format_exc())
    finally:
        signal.alarm(0)
    np.savez_compressed(output / "inputs.npz", **arrays)
    np.savez_compressed(output / "outputs.npz", **generated_arrays)
    np.savez_compressed(output / "noises.npz", **noise_arrays)
    np.savez_compressed(output / "paired_effects.npz", **pair_arrays)
    C.save(output / "clip_weight_bindings.json", clip_binding)
    C.save(output / "muni_weight_bindings.json", muni_binding)
    C.save(output / "image_metadata.json", image_rows)
    C.save(output / "executed_ledger.json", ledgers)
    report["elapsed_seconds"] = time.perf_counter() - started
    report["process_cpu_seconds"] = time.process_time() - cpu_started
    report["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    if report["elapsed_seconds"] > C.SCIENCE_SECONDS:
        report["complete"] = False
        report["failures"].append("Final artifact serialization exceeded 300-second source cap.")
    if report.get("resource_contract") and report["peak_rss_bytes"] > report["resource_contract"]["memory_max_bytes"]:
        report["complete"] = False
        report["failures"].append("Observed RSS exceeded declared route memory cap.")
    summary = finalize_publication(output, report, started)
    print(json.dumps(summary), flush=True)
    return summary["required_exit_code"]

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--admission", required=True)
    parser.add_argument("--output", required=True)
    raise SystemExit(main(parser.parse_args()))
