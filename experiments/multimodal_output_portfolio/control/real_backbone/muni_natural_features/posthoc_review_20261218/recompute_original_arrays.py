#!/usr/bin/env python3
"""Verify the frozen Natural36 originals and recompute metrics without model/RNG.

Only NumPy and the Python standard library are required. Original data and
scientific sources are read only; the optional report must be a new file.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import zipfile

import numpy as np

ORIGINAL_COMMIT = "1623d7d57460810f42101669b00e70ed435f0f16"
MANIFEST_SHA256 = "abd0bedbe4b74e8459e9e819ae36164f9084e159d000694eb56e76f570eee153"
RELATIVE_ORIGINALS = "desktop_admission_v3/results/desktop_science_20261217_v1"
RELATIVE_ADMISSION = "desktop_admission_v3/results/desktop_20261217_v3/admission.json"
SEEDS, POSTERIORS, CONTEXTS, STEPS = (1011101, 1011102, 1011103), ("mean", "sampled"), ("matched", "cyclic_shift_1"), (1, 7, 25)
METRIC_ATOL = 2e-11


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_json(path):
    return json.loads(path.read_text())


def raw_sha(array):
    return sha(np.ascontiguousarray(array).tobytes())


class Comparisons:
    def __init__(self):
        self.count = 0
        self.maximum_absolute_error = 0.0
        self.maximum_label = None

    def check(self, label, expected, observed, tolerance=METRIC_ATOL):
        a, b = np.asarray(expected), np.asarray(observed)
        if a.shape != b.shape:
            raise AssertionError(f"Shape differs: {label}")
        if not np.array_equal(np.isfinite(a), np.isfinite(b)):
            raise AssertionError(f"Finite mask differs: {label}")
        if not np.array_equal(np.isnan(a), np.isnan(b)):
            raise AssertionError(f"NaN mask differs: {label}")
        finite = np.isfinite(a)
        error = float(np.max(np.abs(a[finite].astype(float) - b[finite].astype(float)))) if finite.any() else 0.0
        exact = a.dtype.kind in "biu" and b.dtype.kind in "biu"
        if (exact and not np.array_equal(a, b)) or (not exact and error > tolerance):
            raise AssertionError(f"Recomputed value differs: {label}, error={error}")
        self.count += 1
        if error > self.maximum_absolute_error:
            self.maximum_absolute_error, self.maximum_label = error, label

    def report(self):
        return {"comparisons": self.count, "maximum_absolute_error": self.maximum_absolute_error,
                "maximum_error_label": self.maximum_label}


def load_originals(folder):
    manifest_bytes = (folder / "artifact-manifest.json").read_bytes()
    if sha(manifest_bytes) != MANIFEST_SHA256:
        raise AssertionError("Original manifest identity differs")
    manifest = json.loads(manifest_bytes)
    expected_names = {row["path"] for row in manifest["files"]} | {"artifact-manifest.json"}
    if manifest["complete"] is not True or len(expected_names) != 11:
        raise AssertionError("Original complete eleven-file namespace required")
    if {path.name for path in folder.iterdir()} != expected_names:
        raise AssertionError("Original namespace has missing or additional entries")
    records = []
    for name in sorted(expected_names):
        payload = (folder / name).read_bytes()
        if name != "artifact-manifest.json":
            entry = next(row for row in manifest["files"] if row["path"] == name)
            if len(payload) != entry["bytes"] or sha(payload) != entry["sha256"]:
                raise AssertionError(f"Original artifact identity differs: {name}")
        git_blob = hashlib.sha1(b"blob " + str(len(payload)).encode() + b"\0" + payload).hexdigest()
        records.append({"name": name, "bytes": len(payload), "sha256": sha(payload), "git_blob": git_blob})
    if sum(row["bytes"] for row in records) != 5469231:
        raise AssertionError("Original byte total differs")
    arrays, inventories = {}, {}
    for name in ("inputs.npz", "outputs.npz", "noises.npz", "paired_effects.npz"):
        with zipfile.ZipFile(folder / name) as zipped:
            if zipped.testzip() is not None:
                raise AssertionError(f"CRC failure: {name}")
        with np.load(folder / name, allow_pickle=False) as archive:
            values = {key: archive[key] for key in archive.files}
        if any(value.dtype.hasobject for value in values.values()):
            raise AssertionError("Object arrays are forbidden")
        arrays[name] = values
        inventories[name] = {"arrays": len(values), "all_members_materialized": True,
                             "crc_passed": True, "allow_pickle": False,
                             "logical_array_bytes": sum(v.nbytes for v in values.values()),
                             "nonfinite_elements": sum(int((~np.isfinite(v)).sum()) for v in values.values())}
    if {name: row["arrays"] for name, row in inventories.items()} != {"inputs.npz": 14, "outputs.npz": 615, "noises.npz": 12, "paired_effects.npz": 138}:
        raise AssertionError("Original array inventory differs")
    return records, arrays, inventories


def verify_sources(source_root, result):
    admission_path = source_root / RELATIVE_ADMISSION
    payload = admission_path.read_bytes()
    if len(payload) != result["admission"]["bytes"] or sha(payload) != result["admission"]["sha256"]:
        raise AssertionError("Actual science admission binding differs")
    admission = json.loads(payload)
    rows = []
    for name in ("run_quality.py", "quality_metrics.py", "quality_contract.py", "quality_components.py", "PROTOCOL.md"):
        candidates = [r for r in admission["source_files"] if r["path"].endswith("/sources/" + name)]
        if len(candidates) != 1:
            raise AssertionError(f"Unique actual source binding required: {name}")
        expected, data = candidates[0], (source_root / name).read_bytes()
        if len(data) != expected["bytes"] or sha(data) != expected["sha256"]:
            raise AssertionError(f"Actual source identity differs: {name}")
        rows.append({"name": name, "bytes": len(data), "sha256": sha(data), "matches_actual_admission": True})
    if rows[0]["sha256"] != result["source_sha256"] or rows[-1]["sha256"] != result["protocol_sha256"]:
        raise AssertionError("Science report runner/protocol identity differs")
    return {"actual_admission_sha256": sha(payload), "files": rows}


def calculate_metrics(generated, inputs):
    x = np.asarray(generated, dtype=np.float64)
    target = inputs["standardized_target"].astype(np.float64)
    gallery = inputs["raw_clip_features"].astype(np.float64)
    raw = x * inputs["original_std"].astype(np.float64) + inputs["original_mean"].astype(np.float64)
    if x.shape != (8, 768):
        raise AssertionError("Registered 8 by 768 feature cohort required")
    norms, gallery_norms = np.linalg.norm(raw, axis=1), np.linalg.norm(gallery, axis=1)
    defined = (norms[:, None] > 0) & (gallery_norms[None, :] > 0)
    similarity = np.full((8, 8), np.nan)
    np.divide(raw @ gallery.T, norms[:, None] * gallery_norms[None, :], out=similarity, where=defined)
    ordering = np.argsort(-np.where(defined, similarity, -np.inf), axis=1, kind="stable")
    ranks = np.empty_like(ordering)
    ranks[np.arange(8)[:, None], ordering] = np.arange(1, 9)[None, :]
    indices, shifted = np.arange(8), (np.arange(8) + 1) % 8
    target_defined = defined[indices, indices]
    target_rank = np.where(target_defined, ranks[indices, indices], 9)
    return {"generated_standardized": generated.astype(np.float32),
            "reconstructed_raw_float64": raw,
            "standardized_mse": np.mean((x - target) ** 2, axis=1),
            "raw_target_cosine": similarity[indices, indices],
            "gallery_cosine": similarity, "gallery_defined": defined, "gallery_order": ordering,
            "target_defined": target_defined, "target_rank": target_rank,
            "shifted_context_rank": np.where(defined[indices, shifted], ranks[indices, shifted], 9),
            "recall_at_1": target_defined & (target_rank <= 1),
            "recall_at_3": target_defined & (target_rank <= 3),
            "reciprocal_rank": np.where(target_defined, 1.0 / target_rank, 0.0),
            "standardized_norm": np.linalg.norm(x, axis=1), "raw_norm": norms}


def summary(values):
    valid = values["target_defined"]
    return {"requests": 8, "defined_target_cosines": int(valid.sum()),
            "standardized_mse": float(values["standardized_mse"].mean()),
            "raw_target_cosine_valid_mean": float(values["raw_target_cosine"][valid].mean()) if valid.any() else None,
            "recall_at_1": float(values["recall_at_1"].mean()),
            "recall_at_3": float(values["recall_at_3"].mean()),
            "mean_reciprocal_rank": float(values["reciprocal_rank"].mean()),
            "mean_target_rank": float(values["target_rank"].mean()),
            "mean_shifted_context_rank": float(values["shifted_context_rank"].mean()),
            "mean_standardized_norm": float(values["standardized_norm"].mean()),
            "mean_raw_norm": float(values["raw_norm"].mean())}


def paired_effect(matched, cyclic):
    valid = matched["target_defined"] & cyclic["target_defined"]
    return {"mse_reduction": cyclic["standardized_mse"] - matched["standardized_mse"],
            "raw_target_cosine_gain": np.where(valid, matched["raw_target_cosine"] - cyclic["raw_target_cosine"], np.nan),
            "cosine_pair_defined": valid,
            "recall_at_1_gain": matched["recall_at_1"].astype(np.int64) - cyclic["recall_at_1"].astype(np.int64),
            "recall_at_3_gain": matched["recall_at_3"].astype(np.int64) - cyclic["recall_at_3"].astype(np.int64),
            "reciprocal_rank_gain": matched["reciprocal_rank"] - cyclic["reciprocal_rank"]}


def review(folder, source_root):
    identities, arrays, inventory = load_originals(folder)
    result, ledger = read_json(folder / "result.json"), read_json(folder / "executed_ledger.json")
    sources = verify_sources(source_root, result)
    inputs, outputs, noises, pairs = (arrays[name] for name in ("inputs.npz", "outputs.npz", "noises.npz", "paired_effects.npz"))
    metrics, recomputed, summaries = Comparisons(), {}, {}
    expected_keys = {f"seed{seed}_{posterior}_{context}_steps{steps}" for seed in SEEDS for posterior in POSTERIORS for context in CONTEXTS for steps in STEPS}
    if len(result["rows"]) != 36 or {row["key"] for row in result["rows"]} != expected_keys:
        raise AssertionError("Registered full 36-plan grid required")
    rows = [(row["key"], row) for row in result["rows"]] + [("baseline_" + row["name"], row) for row in result["baseline_rows"]]
    for key, recorded in rows:
        values = calculate_metrics(outputs[key + "__generated_standardized"], inputs)
        for name, value in values.items():
            metrics.check(key + "__" + name, value, outputs[key + "__" + name])
        aggregate = summary(values)
        for name, value in aggregate.items():
            metrics.check(key + ":result:" + name, value, recorded[name])
        recomputed[key], summaries[key] = values, aggregate
    if set(outputs) != {key + "__" + name for key, values in recomputed.items() for name in values}:
        raise AssertionError("Output NPZ contains missing or additional metrics")
    expected_pairs = {}
    for posterior in POSTERIORS:
        for steps in STEPS:
            effects = []
            for seed in SEEDS:
                effect = paired_effect(recomputed[f"seed{seed}_{posterior}_matched_steps{steps}"], recomputed[f"seed{seed}_{posterior}_cyclic_shift_1_steps{steps}"])
                effects.append(effect)
                expected_pairs.update({f"seed{seed}_{posterior}_steps{steps}__{name}": value for name, value in effect.items()})
            for name in ("mse_reduction", "raw_target_cosine_gain", "recall_at_1_gain", "recall_at_3_gain", "reciprocal_rank_gain"):
                image_mean = np.stack([effect[name] for effect in effects]).mean(0)
                expected_pairs[f"{posterior}_steps{steps}__{name}__image_mean"] = image_mean
                matching = [r for r in result["paired_image_summaries"] if r["posterior"] == posterior and r["steps"] == steps and r["effect"] == name]
                if len(matching) != 1:
                    raise AssertionError("Paired image summary coverage differs")
                metrics.check(f"paired_summary:{posterior}:{steps}:{name}", image_mean, matching[0]["image_means_across_three_noise_draws"])
                metrics.check(f"paired_summary_mean:{posterior}:{steps}:{name}", image_mean.mean(), matching[0]["mean_over_images"])
    if set(expected_pairs) != set(pairs):
        raise AssertionError("Paired NPZ coverage differs")
    for key, value in expected_pairs.items():
        metrics.check("paired:" + key, value, pairs[key])
    # Remaining checks and descriptive summaries are deliberately separate from generation.
    return finish_review(folder, result, ledger, inputs, noises, recomputed, summaries, expected_pairs, identities, inventory, sources, metrics)


def finish_review(folder, result, ledger, inputs, noises, recomputed, summaries, expected_pairs, identities, inventory, sources, metrics):
    consistency = Comparisons()
    consistency.check("standardized_target", (inputs["raw_clip_features"] - inputs["original_mean"]) / inputs["original_std"], inputs["standardized_target"])
    consistency.check("posterior_mean_split", inputs["posterior_encoded"][..., :768], inputs["posterior_mean"])
    consistency.check("posterior_logvar_bias_clamp", np.clip(inputs["posterior_encoded"][..., 768:] - np.float32(2), -15, 5), inputs["posterior_logvar"])
    metadata = read_json(folder / "image_metadata.json")
    for index, row in enumerate(metadata):
        if raw_sha(inputs["preprocessed_images"][index]) != row["preprocessed_sha256"]:
            raise AssertionError("Saved preprocessed image identity differs")
    for name, value in (("identity_copy", inputs["standardized_target"]), ("standardized_zero", np.zeros_like(inputs["standardized_target"]))):
        consistency.check("baseline:" + name, value, recomputed["baseline_" + name]["generated_standardized"])
    for seed in SEEDS:
        consistency.check(f"mean_context:{seed}", inputs["posterior_mean"], inputs[f"seed{seed}__mean__context"])
        sampled = inputs["posterior_mean"] + np.exp(inputs["posterior_logvar"] / np.float32(2)) * noises[f"seed{seed}__posterior_epsilon"]
        # NumPy and the original Torch CPU exp implementation can round differently.
        consistency.check(f"sampled_context:{seed}", sampled, inputs[f"seed{seed}__sampled__context"], 2e-6)
        consistency.check(f"baseline_noise:{seed}", noises[f"seed{seed}__flow_noise"][:, 0], recomputed[f"baseline_initial_noise_seed{seed}"]["generated_standardized"])
    for statistic, recorded in zip(("original_mean", "original_std"), result["preprocessing"]["statistics"], strict=True):
        if raw_sha(inputs[statistic]) != recorded["tensor_sha256"]:
            raise AssertionError("Original standardization tensor binding differs")
    if not np.all(inputs["original_std"] > 0):
        raise AssertionError("Positive original standard deviations required")

    integrity = {row["key"]: row for row in result["input_integrity_checks"]}
    if len(integrity) != 36:
        raise AssertionError("Full paired-input integrity coverage required")
    traces, offset, second_states = ledger["image_flow"]["trace"], 0, {}
    for row in result["rows"]:
        key, seed, steps = row["key"], row["seed"], row["steps"]
        context = inputs[f"seed{seed}__{row['posterior']}__context"]
        if row["context"] == "cyclic_shift_1":
            context = context[(np.arange(8) + 1) % 8]
        context_hash, noise_hash = raw_sha(context), raw_sha(noises[f"seed{seed}__flow_noise"])
        if row["context_sha256"] != context_hash or row["initial_noise_sha256"] != noise_hash:
            raise AssertionError("Saved context/noise does not bind the plan")
        check = integrity[key]
        if not row["inputs_unchanged"] or not check["inputs_unchanged"]:
            raise AssertionError("Original plan records input mutation")
        for phase in ("before", "after"):
            if check["context_sha256_" + phase] != context_hash or check["initial_noise_sha256_" + phase] != noise_hash:
                raise AssertionError("Original before/after input binding differs")
        if row["flow_trace_start"] != offset or row["flow_trace_stop"] != offset + 2 * steps:
            raise AssertionError("Plan trace has gaps or incorrect NFE")
        segment = traces[offset:offset + 2 * steps]
        if segment[0]["raw_sha256"] != noise_hash:
            raise AssertionError("Every plan must restart from its saved initial noise")
        for index in range(steps):
            conditional, unconditional = segment[2 * index:2 * index + 2]
            if conditional["context"] != "conditional" or unconditional["context"] != "unconditional_context_none":
                raise AssertionError("Conditional/unconditional order differs")
            if conditional["raw_sha256"] != unconditional["raw_sha256"] or conditional["context_sha256"] != context_hash or unconditional["context_sha256"] is not None:
                raise AssertionError("CFG pair identity differs")
            for event in (conditional, unconditional):
                if event["class_labels"] != [0] * 8 or max(abs(t - index / steps) for t in event["time"]) > 1e-6:
                    raise AssertionError("Registered class or complete-grid timing differs")
        if steps > 1:
            second_states[(seed, row["posterior"], row["context"], steps)] = segment[2]["raw_sha256"]
        if row["batch_nfe"] != 2 * steps or row["dense_mac"] != steps * 8 * (69206016 + 68026368):
            raise AssertionError("Per-plan actual-call MAC identity differs")
        offset += 2 * steps
    if offset != len(traces) or offset != 792:
        raise AssertionError("Complete flow trace count differs")
    divergent = sum(second_states[(seed, post, context, 7)] != second_states[(seed, post, context, 25)] for seed in SEEDS for post in POSTERIORS for context in CONTEXTS)
    if divergent != 12:
        raise AssertionError("Expected distinct 7/25-step first updates differ from original evidence")
    neural_mac = ledger["clip"]["dense_mac"] + ledger["image_encoder"]["linear_mac"] + ledger["image_flow"]["linear_mac"]
    gallery_mac = (36 * 8 + 5 * 8) * 8 * 768
    if neural_mac != result["actual_cost"]["neural_dense_mac"] or neural_mac + gallery_mac != result["actual_cost"]["total_counted_dense_mac"]:
        raise AssertionError("Observed ledger cost sum differs")

    groups, paired_groups, step_changes = [], [], []
    for post in POSTERIORS:
        for context in CONTEXTS:
            for steps in STEPS:
                values = [recomputed[f"seed{seed}_{post}_{context}_steps{steps}"] for seed in SEEDS]
                groups.append({"posterior": post, "context": context, "steps": steps,
                               "standardized_mse": float(np.mean([v["standardized_mse"] for v in values])),
                               "raw_target_cosine": float(np.mean([v["raw_target_cosine"] for v in values])),
                               "recall_at_1": float(np.mean([v["recall_at_1"] for v in values])),
                               "shifted_context_rank": float(np.mean([v["shifted_context_rank"] for v in values])),
                               "batch_nfe_per_plan": 2 * steps, "dense_mac_per_plan": steps * 8 * (69206016 + 68026368)})
        for steps in STEPS:
            paired_groups.append({"posterior": post, "steps": steps,
                                  **{name: float(expected_pairs[f"{post}_steps{steps}__{name}__image_mean"].mean()) for name in ("mse_reduction", "raw_target_cosine_gain", "recall_at_1_gain", "recall_at_3_gain", "reciprocal_rank_gain")}})
        for seed in SEEDS:
            a, b = (recomputed[f"seed{seed}_{post}_matched_steps{steps}"] for steps in (7, 25))
            cosine_delta, mse_delta = b["raw_target_cosine"] - a["raw_target_cosine"], a["standardized_mse"] - b["standardized_mse"]
            step_changes.append({"posterior": post, "seed": seed, "mse_reduction_7_to_25": float(mse_delta.mean()),
                                 "cosine_gain_7_to_25": float(cosine_delta.mean()),
                                 "images_with_cosine_decline": int((cosine_delta < 0).sum()),
                                 "images_with_mse_increase": int((mse_delta < 0).sum())})
    for row in identities:
        if sha((folder / row["name"]).read_bytes()) != row["sha256"]:
            raise AssertionError("An original artifact changed during the review")
    return {"schema": "hepta.natural36.readonly-original-array-review.v1",
            "observed_original_commit": ORIGINAL_COMMIT,
            "review_script_sha256": sha(Path(__file__).read_bytes()),
            "scope": "Existing fixed eight-image feature arrays only; no model execution, random draws, training, pixel output or new scientific generation.",
            "runtime": {"python": platform.python_version(), "numpy": np.__version__},
            "original_files": identities, "original_file_count": len(identities), "original_total_bytes": sum(r["bytes"] for r in identities),
            "npz_inventory": inventory, "actual_source_bindings": sources,
            "metric_comparison_tolerance": METRIC_ATOL,
            "sampled_context_cross_library_tolerance": 2e-6,
            "metric_verification": metrics.report(), "input_consistency": consistency.report(),
            "outputs_primary_generated_arrays": 41, "outputs_derived_metric_arrays_recomputed": 574,
            "paired_arrays_recomputed": 138, "generated_plans": 36, "generated_image_rows": 288, "baseline_image_rows": 40,
            "paired_input_identity_checks": 36, "flow_trace_events_checked": 792,
            "mean_over_three_noises_and_eight_fixed_images": groups,
            "paired_matched_minus_cyclic": paired_groups,
            "matched_7_to_25_changes_by_seed": step_changes,
            "baseline_summaries": {name.removeprefix("baseline_"): value for name, value in summaries.items() if name.startswith("baseline_")},
            "observed_cost": {"neural_dense_mac": neural_mac, "gallery_dense_mac": gallery_mac,
                              "total_counted_dense_mac": neural_mac + gallery_mac,
                              "flow_batch_nfe": 792, "flow_sample_nfe": 6336,
                              "cost_scope": "Original observed-call mathematical MAC counts, not new measurement or hardware throughput."},
            "trajectory_semantics": {"plans_restart_from_same_saved_initial_noise": True,
                                     "each_step_count_uses_its_own_complete_zero_to_one_grid": True,
                                     "seven_vs_twenty_five_distinct_first_updated_state_cases": divergent,
                                     "shared_trajectory_prefixes": False,
                                     "intermediate_state_tensors_saved": False},
            "original_files_unchanged": True, "model_executed": False, "rng_executed": False,
            "training_executed": False, "scientific_job_replayed": False,
            "interpretation": "Three noise repeats share the same eight targets. Aggregates are descriptive; original model outputs are inputs to this check, not independently regenerated evidence."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--artifacts", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    source_root = args.source_root.resolve()
    folder = (args.artifacts or source_root / RELATIVE_ORIGINALS).resolve()
    if args.output is not None and args.output.resolve().is_relative_to(folder):
        raise ValueError("The original eleven-file namespace is read only")
    report = review(folder, source_root)
    if args.output is not None:
        with args.output.open("x") as stream:
            json.dump(report, stream, indent=2, allow_nan=False)
            stream.write("\n")
        print(json.dumps({"complete": True, "original_files": report["original_file_count"],
                          "original_bytes": report["original_total_bytes"],
                          "metric_verification": report["metric_verification"],
                          "input_consistency": report["input_consistency"]}))
    else:
        print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
