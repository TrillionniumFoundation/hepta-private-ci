#!/usr/bin/env python3
"""Non-neural replay of the fixed natural-feature scientific artifacts."""
import argparse
import hashlib
import importlib.metadata
import itertools
import json
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
import numpy as np
import torch
from PIL import Image
from independent_metrics import independent_metrics, independent_paired, independent_cost, check_manifest, logical_sha
from independent_ledger import audit_ledger

N, D = 8, 768
IMAGE_SHA = {
  "astronaut.png": "88431cd9653ccd539741b555fb0a46b61558b301d4110412b5bc28b5e3ea6cb5",
  "camera.png": "b0793d2adda0fa6ae899c03989482bff9a42d3d5690fc7e3648f2795d730c23a",
  "chelsea.png": "596aa1e7cb875eb79f437e310381d26b338a81c2da23439704a73c4651e8c4bb",
  "clock_motion.png": "f029226b28b642e80113d86622e9b215ee067a0966feaf5e60604a1e05733955",
  "coffee.png": "cc02f8ca188b167c775a7101b5d767d1e71792cf762c33d6fa15a4599b5a8de7",
  "grass.png": "b6b6022426b38936c43a4ac09635cd78af074e90f42ffa8227ac8b7452d39f89",
  "hubble_deep_field.jpg": "3a19c5dd8a927a9334bb1229a6d63711b1c0c767fb27e2286e7c84a3e2c2f5f4",
  "rocket.jpg": "c2dd0de7c538df8d111e479619b129464d0269d0ae5fd18ca91d33a7fdfea95c"
}
SEEDS = (1011101, 1011102, 1011103)
POSTERIORS, CONTEXTS, STEPS = ("mean", "sampled"), ("matched", "cyclic_shift_1"), (1, 7, 25)
CORE_SHA = "18b39d8df99b44e3832f4ca7f379b90ea8d2873e533774cf69a4e435315c8c7a"
LEDGER_SHA = "b4fdc3907b4358235eab0c2c171f871bcaaae2b32415c5ff460ec0e3ac4a024d"

def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    return h.hexdigest()

def read_json(path):
    return json.loads(Path(path).read_text())

def same(a, b, label, differences, exact=False, atol=1e-10, rtol=1e-12):
    a, b = np.asarray(a), np.asarray(b)
    if a.shape != b.shape:
        raise AssertionError((label, "shape", a.shape, b.shape))
    if exact or a.dtype.kind in "biu" or b.dtype.kind in "biu":
        valid = np.array_equal(a, b, equal_nan=True)
        delta = 0. if valid else None
    else:
        valid = np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=True)
        finite = np.isfinite(a) & np.isfinite(b)
        delta = float(np.max(np.abs(a[finite] - b[finite]))) if finite.any() else 0.
    differences.append({"label": label, "exact": exact, "max_abs_difference": delta})
    if not valid:
        raise AssertionError((label, "value mismatch", delta))

def verify_desc(desc):
    p = Path(desc["path"])
    if p.stat().st_size != desc["bytes"] or sha(p) != desc["sha256"]:
        raise AssertionError("Bound file changed: " + str(p))
    return p

def replay_inputs(result, inputs, noises, differences):
    admission_path = verify_desc(result["admission"])
    admission = read_json(admission_path)
    assert admission["complete"] is True and admission["quality_output_observed"] is False
    assert admission["route"] == result["route"]
    assert admission["resource_contract"] == result["resource_contract"]
    bound_sources = {}
    for source in admission["source_files"]:
        p = verify_desc(source)
        bound_sources[str(p)] = source["sha256"]
    assert result["source_sha256"] in set(bound_sources.values())
    assert result["protocol_sha256"] in set(bound_sources.values())

    x = inputs["preprocessed_images"]
    assert x.shape == (8, 3, 224, 224) and x.dtype == np.float32 and np.isfinite(x).all()
    raw, target = inputs["raw_clip_features"], inputs["standardized_target"]
    mean, std = inputs["original_mean"], inputs["original_std"]
    assert raw.shape == target.shape == (8, 768)
    assert mean.shape == std.shape == (1, 768)
    assert all(a.dtype == np.float32 and np.isfinite(a).all() for a in (raw, target, mean, std))
    assert (std > 0).all()
    same((raw - mean) / std, target, "original_stat_standardization", differences, exact=True)
    stats = result["preprocessing"]["statistics"]
    assert len(stats) == 2
    for row, expected in zip(stats, (mean, std)):
        p = verify_desc(row)
        expected_stat_sha = {"unclip_img_mean.pt": "c527e28857926ac5e46ea28aa7362600d582685d10dafcf58d1fb45b9b2ab357",
                             "unclip_img_std.pt": "e02f59a07ebd5df04425f0243e48283375bda00aeba33e62987f108d46a49763"}
        assert row["sha256"] == expected_stat_sha[p.name]
        tensor = torch.load(p, weights_only=True, map_location="cpu")
        same(tensor.numpy(), expected, "original_stat_bytes_" + p.name, differences, exact=True)
        assert logical_sha(expected) == row["tensor_sha256"]
    encoded = inputs["posterior_encoded"]
    mu, logvar = inputs["posterior_mean"], inputs["posterior_logvar"]
    assert encoded.shape == (8, 1, 1536) and np.isfinite(encoded).all()
    same(encoded[..., :768], mu, "posterior_mean_split", differences, exact=True)
    same(np.clip(encoded[..., 768:] - np.float32(2.), -15., 5.), logvar,
         "posterior_logvar_split", differences, exact=True)
    for seed in SEEDS:
        rng = torch.Generator(device="cpu").manual_seed(seed)
        initial = torch.randn((8, 1, 768), generator=rng, dtype=torch.float32).numpy()
        same(initial, noises[f"seed{seed}__flow_noise"], f"flow_rng_{seed}", differences, exact=True)
        same(rng.get_state().numpy(), noises[f"seed{seed}__flow_generator_final_state"],
             f"flow_rng_state_{seed}", differences, exact=True)
        post_rng = torch.Generator(device="cpu").manual_seed(seed + 10000)
        epsilon = torch.randn((8, 1, 768), generator=post_rng, dtype=torch.float32)
        same(epsilon.numpy(), noises[f"seed{seed}__posterior_epsilon"], f"posterior_rng_{seed}",
             differences, exact=True)
        same(post_rng.get_state().numpy(), noises[f"seed{seed}__posterior_generator_final_state"],
             f"posterior_rng_state_{seed}", differences, exact=True)
        same(mu, inputs[f"seed{seed}__mean__context"], f"mean_context_{seed}", differences, exact=True)
        sampled = torch.from_numpy(mu) + torch.exp(torch.from_numpy(logvar) / 2) * epsilon
        same(sampled.numpy(), inputs[f"seed{seed}__sampled__context"], f"sampled_context_{seed}",
             differences, exact=(result["runtime"]["device"] == "cpu"), atol=2e-6, rtol=2e-6)
    assert len(noises.files) == 12
    return admission, bound_sources

def replay_pixels(inputs, image_rows, admission, differences):
    assert len(image_rows) == 8
    mean = np.array([.48145466, .4578275, .40821073], dtype=np.float32)[:, None, None]
    std = np.array([.26862954, .26130258, .27577711], dtype=np.float32)[:, None, None]
    for i, row in enumerate(image_rows):
        assert row["index"] == i and row["name"] == list(IMAGE_SHA)[i]
        assert row["raw_file"]["sha256"] == IMAGE_SHA[row["name"]]
        p = verify_desc(row["raw_file"])
        assert p.parent.resolve() == Path(admission["paths"]["images_root"]).resolve()
        with Image.open(p) as image:
            image.load()
            assert image.mode == row["original_mode"] and list(image.size) == row["original_size"]
            image = image.convert("RGB")
            rgb = np.asarray(image, dtype=np.uint8)
            assert logical_sha(rgb) == row["decoded_rgb_sha256"]
            w, h = image.size
            size = (224, int(224 * h / w)) if w <= h else (int(224 * w / h), 224)
            image = image.resize(size, resample=Image.Resampling.BICUBIC)
            left, top = int(round((size[0] - 224) / 2)), int(round((size[1] - 224) / 2))
            image = image.crop((left, top, left + 224, top + 224))
            replay = np.asarray(image, dtype=np.float32).transpose(2, 0, 1) / np.float32(255.)
            replay = (replay - mean) / std
        same(replay, inputs["preprocessed_images"][i], "independent_preprocess_" + row["name"],
             differences, atol=3e-7, rtol=2e-7)
        assert logical_sha(inputs["preprocessed_images"][i]) == row["preprocessed_sha256"]
    return {"images": len(image_rows), "original_pixels_and_preprocess_checked": True}

def verify_bindings(science, admission):
    clip = read_json(science / "clip_weight_bindings.json")
    muni = read_json(science / "muni_weight_bindings.json")
    assert clip["weights_unchanged"] is True and muni["weights_unchanged"] is True
    assert clip["checkpoint"]["bytes"] == 932768134
    assert clip["checkpoint"]["sha256"] == "b8cca3fd41ae0c99ba7e8951adf17d267cdb84cd88be6f7c2e0eca1737a03836"
    verify_desc(clip["checkpoint"])
    muni_path = Path(admission["paths"]["muni_checkpoint"])
    assert muni_path.stat().st_size == 1315848919
    assert sha(muni_path) == "067063aa20bfd2c78f00557e21458228aa7e6db5c1542661b9fd3d13912ad523"
    assert clip["parameters"] == 303966208 and clip["jit_forward_executed"] is False
    assert clip["text_model_constructed"] is False
    rows = clip["state_bindings"]
    assert len({r["name"] for r in rows}) == len(rows)
    assert {r["name"] for r in rows if r["kind"] == "parameter"} == set(clip["named_parameters"])
    assert {r["name"] for r in rows if r["kind"] == "buffer"} == set(clip["named_buffers"])
    assert sum(int(np.prod(r["shape"])) for r in rows if r["kind"] == "parameter") == 303966208
    if admission["route"] == "cpu_reference":
        assert all(r["active_dtype"] == "torch.float32" for r in rows)
    inventory_root = Path(admission["paths"]["inventory_root"])
    assert sha(inventory_root / "artifact-manifest.json") == "61d829d87ba0e693b268ad60600b6d3ed06326358531d565aef06f2327c90bee"
    manifest = read_json(inventory_root / "artifact-manifest.json")
    for entry in manifest["files"]:
        p = inventory_root / entry["path"]
        assert p.stat().st_size == entry["bytes"] and sha(p) == entry["sha256"]
    inventory = {r["key"]: r for r in read_json(inventory_root / "tensor_inventory.json")["tensors"]}
    counts = {"image_encoder_net": (29924864, 28), "image_decoder_net": (69275136, 75)}
    assert {b["model"] for b in muni["bindings"]} == set(counts)
    for binding in muni["bindings"]:
        count, tensors = counts[binding["model"]]
        assert binding["parameters"] == count and binding["state_tensors"] == tensors
        assert len(binding["tensor_bindings"]) == tensors
        assert sum(int(np.prod(r["shape"])) for r in binding["tensor_bindings"]) == count
        for row in binding["tensor_bindings"]:
            original = inventory[row["inventory_key"]]
            assert row["shape"] == original["shape"]
            assert row["sha256"] == original["logical_bytes_sha256"]
            assert original["all_finite"] is True
    return {"clip_parameters": 303966208, "muni_parameters": 99200000,
            "scope": "Full checkpoint file hashes, stored bindings and original inventory verified; no new tensor binding or neural forward."}

def scalar_reduce(values, spec):
    x = np.asarray(values[spec["metric"]])
    kind = spec["reduction"]
    if kind == "mean":
        value = np.mean(x)
    elif kind == "finite_mean":
        x = x[np.isfinite(x)]
        value = np.mean(x) if len(x) else np.nan
    elif kind == "sum":
        value = np.sum(x)
    elif kind == "all":
        return bool(np.all(x))
    elif kind == "finite_count":
        return int(np.isfinite(x).sum())
    else:
        raise AssertionError("Unsupported summary adapter")
    return float(value) if np.isfinite(value) else None

def compare_case(prefix, values, saved, row, fieldmap, differences):
    fields = fieldmap["array_fields"]
    required = {"standardized", "raw", "mse", "raw_target_cosine", "gallery_cosine",
                "gallery_ranking", "target_rank", "shifted_context_rank",
                "recall_at_1", "recall_at_3", "reciprocal_rank",
                "standardized_norm", "raw_norm"}
    assert required <= set(fields)
    for canonical, spec in fields.items():
        observed = np.asarray(saved[prefix + "__" + spec["field"]])
        if spec.get("transform", "identity") == "not":
            observed = np.logical_not(observed)
        else:
            assert spec.get("transform", "identity") == "identity"
        if canonical in ("target_rank", "shifted_context_rank") and "invalid_sentinel" in spec:
            observed = np.where(observed == spec["invalid_sentinel"], 9, observed)
        same(values[canonical], observed, prefix + "__" + canonical, differences)
    known_fields = {spec["field"] for spec in fields.values()} | set(fieldmap["additional_fields"])
    observed_fields = {key.split("__", 1)[1] for key in saved.files if key.startswith(prefix + "__")}
    assert observed_fields == known_fields
    for key, spec in fieldmap["summary_fields"].items():
        expected = scalar_reduce(values, spec)
        actual = row[key]
        if expected is None or isinstance(expected, bool):
            assert actual == expected
        else:
            same(expected, actual, prefix + "__summary_" + key, differences)
    return {"key": prefix, "mse_mean": float(values["mse"].mean()),
            "raw_target_cosine": values["raw_target_cosine"].tolist(),
            "target_rank": values["target_rank"].tolist(),
            "shifted_context_rank": values["shifted_context_rank"].tolist(),
            "recall_at_1": float(values["recall_at_1"].mean()),
            "recall_at_3": float(values["recall_at_3"].mean()),
            "mrr": float(values["reciprocal_rank"].mean()),
            "valid_cosines": int(values["cosine_valid"].sum())}

def replay_outputs(result, inputs, noises, outputs, pairs, fieldmap, differences):
    generated_field = fieldmap["array_fields"]["standardized"]["field"]
    metric_args = (inputs["standardized_target"], inputs["raw_clip_features"],
                   inputs["original_mean"], inputs["original_std"])
    indexed, summaries, seen_prefixes = {}, [], []
    checks = result.get("input_integrity_checks")
    check_by_key = None if checks is None else {r["key"]: r for r in checks}
    if checks is not None:
        assert len(checks) == len(check_by_key) == 36
    for row in result["rows"]:
        key = row["key"]
        identity = (row["seed"], row["posterior"], row["context"], row["steps"])
        assert identity not in indexed
        x = outputs[key + "__" + generated_field]
        values = independent_metrics(x, *metric_args)
        indexed[identity] = values
        summaries.append(compare_case(key, values, outputs, row, fieldmap, differences))
        seen_prefixes.append(key)
        initial = noises[f"seed{row['seed']}__flow_noise"]
        context = inputs[f"seed{row['seed']}__{row['posterior']}__context"]
        if row["context"] == "cyclic_shift_1":
            context = context[(np.arange(8) + 1) % 8]
        noise_hash, context_hash = logical_sha(initial), logical_sha(context)
        assert row["initial_noise_sha256"] == noise_hash and row["context_sha256"] == context_hash
        if checks is not None:
            check = check_by_key[key]
            assert check["inputs_unchanged"] is True and row["inputs_unchanged"] is True
            assert check["initial_noise_sha256_before"] == check["initial_noise_sha256_after"] == noise_hash
            assert check["context_sha256_before"] == check["context_sha256_after"] == context_hash

    expected_grid = set(itertools.product(SEEDS, POSTERIORS, CONTEXTS, STEPS))
    assert set(indexed) == expected_grid
    baseline_inputs = {"identity_copy": inputs["standardized_target"],
                       "standardized_zero": np.zeros_like(inputs["standardized_target"])}
    baseline_inputs.update({f"initial_noise_seed{s}": noises[f"seed{s}__flow_noise"][:, 0] for s in SEEDS})
    assert len(result["baseline_rows"]) == 5
    assert {r["name"] for r in result["baseline_rows"]} == set(baseline_inputs)
    for row in result["baseline_rows"]:
        key = "baseline_" + row["name"]
        same(baseline_inputs[row["name"]], outputs[key + "__" + generated_field],
             key + "__expected_input", differences, exact=True)
        values = independent_metrics(baseline_inputs[row["name"]], *metric_args)
        summaries.append(compare_case(key, values, outputs, row, fieldmap, differences))
        seen_prefixes.append(key)
    assert {name.split("__", 1)[0] for name in outputs.files} == set(seen_prefixes)
    expected_pair_keys, mean_effects = set(), {}
    for posterior, steps in itertools.product(POSTERIORS, STEPS):
        per_seed = []
        for seed in SEEDS:
            effect = independent_paired(indexed[(seed, posterior, "matched", steps)],
                                        indexed[(seed, posterior, "cyclic_shift_1", steps)])
            per_seed.append(effect)
            for name, vector in effect.items():
                key = f"seed{seed}_{posterior}_steps{steps}__{name}"
                same(vector, pairs[key], key, differences)
                expected_pair_keys.add(key)
        for name in per_seed[0]:
            vector = np.stack([value[name] for value in per_seed]).mean(0)
            key = f"{posterior}_steps{steps}__{name}__image_mean"
            same(vector, pairs[key], key, differences)
            expected_pair_keys.add(key)
            mean_effects[(posterior, steps, name)] = vector
    assert set(pairs.files) == expected_pair_keys and len(expected_pair_keys) == 120
    assert len(result["paired_image_summaries"]) == 30
    seen = set()
    for row in result["paired_image_summaries"]:
        assert row["image_order"] == list(IMAGE_SHA)
        key = (row["posterior"], row["steps"], row["effect"])
        assert key not in seen
        seen.add(key)
        vector = mean_effects[key]
        assert row["positive_means_matched_better"] is True
        same(vector, np.asarray(row["image_means_across_three_noise_draws"], dtype=np.float64),
             str(key) + "__reported_pair_vector", differences)
        assert row["defined_images"] == int(np.isfinite(vector).sum())
        if np.isfinite(vector).all():
            same(vector.mean(), row["mean_over_images"], str(key) + "__reported_pair_mean", differences)
        else:
            assert row["mean_over_images"] is None
    assert seen == set(mean_effects)
    return {"plans": 36, "generated_feature_rows": 288, "baselines": 5,
            "baseline_feature_rows": 40, "pair_arrays": len(expected_pair_keys),
            "all_case_summaries": summaries,
            "input_integrity_evidence": ("explicit before/after runner checks plus saved arrays/trace"
                if checks is not None else "saved arrays and every trace plus original upstream nonmutation semantics"),
            "additional_producer_fields_not_numerically_replayed": fieldmap["additional_fields"]}

def clean(value):
    if isinstance(value, dict):
        return {key: clean(item) for key, item in value.items()}
    if isinstance(value, list):
        return [clean(item) for item in value]
    if isinstance(value, float) and not np.isfinite(value):
        return None
    return value

def main(args):
    started = time.perf_counter()
    signal.alarm(120)
    out = Path(args.audit_output).resolve()
    if out.exists():
        raise ValueError("Use a new audit output path; preserve all previous attempts")
    out.parent.mkdir(parents=True, exist_ok=True)
    audit = {"schema": "muni-natural-feature-independent-audit-v1", "complete": False,
             "neural_forwards_executed": 0, "training_steps": 0, "errors": [],
             "differences": [], "source_sha256": sha(__file__),
             "audit_runtime": {name: importlib.metadata.version(name) for name in ("torch", "numpy", "Pillow")}}
    try:
        here = Path(__file__).resolve().parent
        assert sha(here / "independent_metrics.py") == CORE_SHA
        assert sha(here / "independent_ledger.py") == LEDGER_SHA
        science = Path(args.science_root).resolve()
        assert sha(science / "artifact-manifest.json") == args.expected_manifest_sha
        audit["scientific_manifest"] = check_manifest(science)
        assert audit["scientific_manifest"]["manifest_complete"] is True
        result = read_json(science / "result.json")
        assert result["complete"] is True and result["failures"] == []
        assert result["source_sha256"] == args.expected_runner_sha
        assert result["protocol_sha256"] == args.expected_protocol_sha
        assert result["training_steps"] == 0 and result["model_selection"] is False
        assert result["pixel_output"] is False and result["heldout_population_claim"] is False
        assert result["self_reconstruction"] is True and result["natural_media_evaluated"] is True
        assert result["all_weights_unchanged"] is True
        assert result["elapsed_seconds"] <= 300 and result["peak_rss_bytes"] <= result["resource_contract"]["memory_max_bytes"]
        assert result["runtime"]["threads"] == result["runtime"]["interop_threads"] == 1
        assert result["runtime"]["deterministic_algorithms"] is True
        assert result["runtime"]["matmul_tf32"] is False and result["runtime"]["cudnn_tf32"] is False
        assert result["runtime"]["AMP"] is False and result["runtime"]["torch_compile"] is False
        if result["route"] == "cpu_reference":
            assert result["resource_contract"]["memory_max_bytes"] == 4294967296
            assert result["runtime"]["device"] == "cpu"
        elif result["route"] == "cuda_t4":
            assert result["resource_contract"]["memory_max_bytes"] == 8589934592
            assert result["gpu_peak_allocated_bytes"] <= 12884901888
            assert "T4" in result["runtime"]["device_name"]
        else:
            raise AssertionError("Unfrozen science resource route")
        fieldmap = read_json(args.fieldmap)
        assert sha(args.fieldmap) == args.expected_fieldmap_sha
        assert fieldmap["schema"] == "natural-feature-audit-fieldmap-v1"
        assert fieldmap["producer_result_schema"] == result["schema"]
        assert fieldmap["additional_fields"] == [], "Every produced metric array requires a replay mapping"
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.set_grad_enabled(False)
        differences = audit["differences"]
        with np.load(science / "inputs.npz", allow_pickle=False) as inputs, \
             np.load(science / "noises.npz", allow_pickle=False) as noises, \
             np.load(science / "outputs.npz", allow_pickle=False) as outputs, \
             np.load(science / "paired_effects.npz", allow_pickle=False) as pairs:
            expected_inputs = {"preprocessed_images", "raw_clip_features", "standardized_target",
                               "original_mean", "original_std", "posterior_encoded",
                               "posterior_mean", "posterior_logvar"}
            expected_inputs |= {f"seed{s}__{p}__context" for s in SEEDS for p in POSTERIORS}
            assert set(inputs.files) == expected_inputs
            admission, sources = replay_inputs(result, inputs, noises, differences)
            metric_path = str(Path(fieldmap["producer_metric_source_path"]).resolve())
            assert metric_path in sources
            assert sources[metric_path] == fieldmap["producer_metric_source_sha256"]
            image_rows = read_json(science / "image_metadata.json")
            audit["pixels"] = replay_pixels(inputs, image_rows, admission, differences)
            audit["quality"] = replay_outputs(result, inputs, noises, outputs, pairs, fieldmap, differences)
            audit["runner_explicit_forward_flag"] = result.get("natural_feature_forward_completed")

        expected_summary = set(fieldmap["summary_fields"])
        plan_metadata = {"key", "seed", "posterior", "context", "steps", "batch_nfe",
                         "dense_mac", "elapsed_seconds", "flow_trace_start", "flow_trace_stop",
                         "context_sha256", "initial_noise_sha256"}
        if "input_integrity_checks" in result:
            plan_metadata.add("inputs_unchanged")
        assert all(set(row) == plan_metadata | expected_summary for row in result["rows"])
        assert all(set(row) == {"name"} | expected_summary for row in result["baseline_rows"])
        ledger = read_json(science / "executed_ledger.json")
        audit["ledger"] = audit_ledger(ledger, result)
        cost = independent_cost()
        for key in ("neural_dense_mac", "gallery_dense_mac", "total_counted_dense_mac",
                    "flow_batch_nfe", "flow_sample_nfe"):
            assert result["actual_cost"][key] == cost[key]
        audit["bindings"] = verify_bindings(science, admission)
        audit["natural_feature_forward_completed_by_artifact_evidence"] = True
        audit["fieldmap_sha256"] = sha(args.fieldmap)
        audit["scoped_limitations"] = [
            "No second CLIP or MUNI neural execution; the independent replay starts from bound observed features.",
            "Raw checkpoints are hash-checked, not rebound; active-tensor immutability is checked through the frozen runner and stored bindings.",
            "Eight fixed self-reconstruction targets and repeated noises do not establish heldout population quality.",
            "No output-portfolio optimality or NDU training claim follows from this audit."]
        audit["complete"] = True
    except Exception:
        audit["errors"].append(traceback.format_exc())
    finally:
        signal.alarm(0)
    audit["elapsed_seconds"] = time.perf_counter() - started
    audit["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    if audit["elapsed_seconds"] > 120:
        audit["complete"] = False
        audit["errors"].append("Independent audit exceeded its 120-second source bound")
    if audit["peak_rss_bytes"] > 1610612736:
        audit["complete"] = False
        audit["errors"].append("Independent audit exceeded its 1.5 GiB resident-memory bound")
    with out.open("x") as f:
        json.dump(clean(audit), f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")
    print(json.dumps({"complete": audit["complete"], "path": str(out), "bytes": out.stat().st_size,
                      "sha256": sha(out), "errors": audit["errors"]}), flush=True)
    return 0 if audit["complete"] else 4

def timeout_handler(signum, frame):
    raise TimeoutError("120-second independent audit cap")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--science-root", required=True)
    parser.add_argument("--audit-output", required=True)
    parser.add_argument("--fieldmap", required=True)
    for name in ("manifest", "runner", "protocol", "fieldmap"):
        parser.add_argument("--expected-" + name + "-sha", required=True)
    args = parser.parse_args()
    for name in ("manifest", "runner", "protocol", "fieldmap"):
        value = getattr(args, "expected_" + name + "_sha")
        if len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            parser.error("Every expected identity must be a full SHA256")
    if Path(args.audit_output).resolve().is_relative_to(Path(args.science_root).resolve()):
        parser.error("Audit output must not mutate the scientific artifact directory")
    signal.signal(signal.SIGALRM, timeout_handler)
    raise SystemExit(main(args))
