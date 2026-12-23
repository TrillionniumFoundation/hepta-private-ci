"""Evaluate sealed V2 policies on the unused official Optdigits partition.

This module never fits a head or trains a generator. The official test file
must match all old clean data before the official training file is parsed.
No network request is made here: provide the official ZIP and frozen inputs.
"""

import argparse
import json
import platform
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from confirmation_data import (
    FEE, FROZEN_PROTOCOL_SHA256, MASTER_SEED, METRICS, MODES, PARENT, ROUTES,
    SEEDS, SOURCE, align_official_test, array_identity, copy_exclusive,
    corrupt_inputs, digest, duplicate_report, load_protocol, load_sealed_policies,
    official_member, parse_official_csv, read_json, read_npz, save_npz, serial,
    verify_hash, verify_sources_and_bundle, write_json,
)

sys.path.insert(0, str(PARENT))
from fit_policy import metrics, route_laws
from numpy_model import build_tree, load_weights, quality, rollout


def exact_evaluation(weights, inputs, targets, labels, policy, static_route, batch_size=128):
    """Both modes use the same inputs; no route selection or parameter update."""
    count = len(labels)
    rows = {name: np.empty((2, count), dtype=np.float64) for name in METRICS}
    probabilities = np.zeros((2, count, len(ROUTES)), dtype=np.float64)
    for start in range(0, count, batch_size):
        end = min(start + batch_size, count)
        tree = build_tree(weights, inputs[start:end], width=100)
        rewards = quality(tree, targets[start:end], labels[start:end])
        for mode in range(2):
            kwargs = dict(policy=policy) if mode == 0 else dict(static_route=static_route)
            evaluated, _ = metrics(tree, rewards, targets[start:end], labels[start:end], **kwargs)
            for name in METRICS:
                rows[name][mode, start:end] = evaluated[name]
            for route, (mass, _) in route_laws(tree, **kwargs).items():
                probabilities[mode, start:end, ROUTES.index(route)] = mass.sum(tuple(range(1, mass.ndim)))
    if any(not np.isfinite(value).all() for value in rows.values()):
        raise ArithmeticError("Nonfinite exact evaluation")
    rows["route_probabilities"] = probabilities
    return rows


def empty_actual(count):
    shape = (2, count)
    return dict(
        route_code=np.empty(shape, dtype=np.uint8), token=np.empty(shape, dtype=np.uint8),
        image=np.empty(shape + (64,), dtype=np.float32),
        macs=np.empty(shape, dtype=np.int32), wall_seconds=np.empty(shape, dtype=np.float64),
        forced_stop=np.empty(shape, dtype=np.bool_), trace_length=np.empty(shape, dtype=np.uint8),
        trace_token=np.full(shape + (2,), -1, dtype=np.int8),
        trace_action=np.full(shape + (2,), -1, dtype=np.int8),
        trace_spent_before=np.full(shape + (2,), -1, dtype=np.int32),
        trace_controller_macs=np.full(shape + (2,), -1, dtype=np.int16),
        trace_scores=np.zeros(shape + (2, 2), dtype=np.float64),
        trace_scores_count=np.zeros(shape + (2,), dtype=np.uint8))


def actual_evaluation(weights, inputs, targets, labels, policy, static_route, seed):
    """Execute only each selected path. Outcome scoring happens afterwards."""
    count = len(labels)
    records = empty_actual(count)
    for row_id in range(count):
        order = (0, 1) if row_id % 2 == 0 else (1, 0)
        for mode in order:
            rng = np.random.default_rng(np.random.SeedSequence([MASTER_SEED, seed, row_id, mode]))
            started = time.perf_counter()
            result = rollout(weights, inputs[row_id], policy, rng,
                             static_route=None if mode == 0 else static_route)
            elapsed = time.perf_counter() - started
            index = (mode, row_id)
            if result["macs"] > 18000 or len(result["trace"]) > 2:
                raise ArithmeticError("Actual path exceeded the registered execution bounds")
            records["route_code"][index] = ROUTES.index(result["route"])
            records["token"][index] = result["token"]
            records["image"][index] = result["image"]
            records["macs"][index] = result["macs"]
            records["wall_seconds"][index] = elapsed
            records["forced_stop"][index] = result["forced_stop"]
            records["trace_length"][index] = len(result["trace"])
            for step, trace in enumerate(result["trace"]):
                key = index + (step,)
                records["trace_token"][key] = trace["token"]
                records["trace_action"][key] = {"STOP": 0, "T": 1, "I": 2}[trace["action"]]
                records["trace_spent_before"][key] = trace["spent_before"]
                records["trace_controller_macs"][key] = trace["controller_macs"]
                if trace["scores"] is not None:
                    scores = np.asarray(trace["scores"], dtype=np.float64)
                    records["trace_scores"][key + (slice(0, len(scores)),)] = scores
                    records["trace_scores_count"][key] = len(scores)
    pixel_weights = 1 + 3 * targets.astype(np.float64)
    image_error = (((records["image"].astype(np.float64) - targets[None]) ** 2)
                   * pixel_weights[None]).sum(-1) / pixel_weights.sum(-1)[None]
    accuracy = (records["token"] == labels[None]).astype(np.float64)
    records["pixel_error"] = image_error
    records["accuracy"] = accuracy
    records["quality"] = accuracy * (1 - image_error)
    records["utility"] = records["quality"] - FEE * records["macs"]
    return records


def paired_bootstrap(per_seed_gaps, replicates=5000):
    """Fixed seeds travel with each sampled image, not as independent rows."""
    per_image = np.asarray(per_seed_gaps, dtype=np.float64).mean(0)
    count = len(per_image)
    rng = np.random.default_rng(np.random.SeedSequence([MASTER_SEED, count, replicates]))
    means = np.empty(replicates, dtype=np.float64)
    for start in range(0, replicates, 100):
        end = min(start + 100, replicates)
        ids = rng.integers(count, size=(end - start, count))
        means[start:end] = per_image[ids].mean(1)
    return means


def summarize(exact, actual, choices, bootstrap, labels):
    seeds = {}
    for i, seed in enumerate(SEEDS):
        record = dict(static_route=choices[str(seed)]["static_route"] or "STOP",
                      old_validation_fallback_dynamic=choices[str(seed)]["fallback_dynamic"],
                      exact={}, actual={})
        for mode, mode_name in enumerate(MODES):
            record["exact"][mode_name] = {name: float(exact[name][i, mode].mean()) for name in METRICS}
            record["exact"][mode_name]["routes"] = {
                route or "STOP": float(exact["route_probabilities"][i, mode, :, j].mean())
                for j, route in enumerate(ROUTES)}
            record["actual"][mode_name] = {name: float(actual[name][i, mode].mean()) for name in METRICS}
            record["actual"][mode_name]["routes"] = {
                route or "STOP": int((actual["route_code"][i, mode] == j).sum())
                for j, route in enumerate(ROUTES)}
            record["actual"][mode_name]["total_wall_seconds"] = float(actual["wall_seconds"][i, mode].sum())
        record["exact_paired_difference"] = {
            name: float((exact[name][i, 0] - exact[name][i, 1]).mean()) for name in METRICS}
        record["actual_paired_difference"] = {
            name: float((actual[name][i, 0] - actual[name][i, 1]).mean()) for name in METRICS}
        selected_mode = 0 if choices[str(seed)]["fallback_dynamic"] else 1
        record["fixed_fallback_exact"] = {
            name: float(exact[name][i, selected_mode].mean()) for name in METRICS}
        seeds[str(seed)] = record
    differences = exact["utility"][:, 0] - exact["utility"][:, 1]
    return dict(
        schema="hepta.ndu.confirmation.official-optdigits-tra.results.v1",
        protocol_sha256=FROZEN_PROTOCOL_SHA256, seeds=seeds,
        primary_mean_gap=float(differences.mean()),
        primary_per_seed_gap=differences.mean(1).tolist(),
        paired_image_bootstrap_95=np.quantile(bootstrap, [0.025, 0.975]).tolist(),
        mean_exact_differences={name: float((exact[name][:, 0] - exact[name][:, 1]).mean()) for name in METRICS},
        all_row_count=len(labels), label_counts=np.bincount(labels, minlength=10).tolist(),
        generator_seed_count=len(SEEDS), corruption_realizations_per_row=1,
        maximum_expected_probability_mass_error=float(np.max(np.abs(exact["route_probabilities"].sum(-1) - 1))),
        maximum_actual_macs=int(actual["macs"].max()),
        generator_updated=False, policy_refitted=False, route_reselected=False,
        all_rows_including_duplicates_retained=True,
        benchmark="UCI Optdigits; previously unused official tra partition",
        metadata_declares_writers_disjoint_from_old_partition=True,
        per_row_writer_ids_available=False, writer_cluster_interval=False,
        new_benchmark=False, all_modality_generalization_established=False,
        interval_scope="Paired image-row bootstrap for three fixed seeds. It does not model writer clusters, retraining uncertainty or new task distributions.",
        interpretation="Report positive or negative confirmation without selecting a new head, route, corruption, subset or fallback from these outcomes.")


def preserve_inputs(out, bundle, policies_dir, official_zip, protocol):
    copy_exclusive(official_zip, out / "official/optical_recognition_handwritten_digits.zip")
    for name in protocol["provenance"]["old_bundle_files_sha256"]:
        copy_exclusive(bundle / name, out / "old_bundle" / name)
    for name in ("policies.json", "SELECTION_FIXED_BEFORE_TEST.json", "training_split.json", "environment.json"):
        copy_exclusive(policies_dir / name, out / "v2_selection" / name)
    for name in protocol["provenance"]["v2_source_sha256"]:
        copy_exclusive(PARENT / name, out / "source" / name)
    for name in ("confirmation.py", "confirmation_data.py", "PROTOCOL.json"):
        copy_exclusive(SOURCE / name, out / "source/confirmation" / name)
    if (SOURCE / "README_ZH.md").exists():
        copy_exclusive(SOURCE / "README_ZH.md", out / "source/confirmation/README_ZH.md")


def package_result(out, limit):
    paths = sorted(path for path in out.rglob("*") if path.is_file())
    file_manifest = {str(path.relative_to(out)): dict(bytes=path.stat().st_size, sha256=digest(path))
                     for path in paths}
    manifest_path = out / "FILE_MANIFEST.json"
    write_json(manifest_path, dict(schema="hepta.ndu.confirmation.files.v1", files=file_manifest,
                                   self_and_archive_excluded=True))
    archive_path = out / "confirmation_results.zip"
    with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in paths + [manifest_path]:
            archive.write(path, str(path.relative_to(out)))
    if archive_path.stat().st_size > limit:
        raise RuntimeError("Confirmation archive exceeds the frozen 32 MiB limit; preserve payload and report packaging failure")
    receipt = dict(status="packaged", archive=archive_path.name, bytes=archive_path.stat().st_size,
                   sha256=digest(archive_path), file_manifest_sha256=digest(manifest_path),
                   payload_file_count=len(paths) + 1)
    write_json(out / "ARCHIVE_RECEIPT.json", receipt)
    return receipt


def run(bundle, policies_dir, official_zip, output):
    """Frozen full-population confirmation; consumes supplied files only."""
    bundle, policies_dir = Path(bundle), Path(policies_dir)
    official_zip, out = Path(official_zip), Path(output)
    protocol = load_protocol()
    out.mkdir(parents=True, exist_ok=False)
    began = time.perf_counter()
    try:
        identities = verify_sources_and_bundle(protocol, bundle)
        choices = load_sealed_policies(policies_dir, bundle, protocol)
        official_identity = dict(sha256=digest(official_zip), bytes=official_zip.stat().st_size,
                                 source="Received ZIP from the official UCI download; source relation independently checked below")
        source_before = dict(identities)
        preserve_inputs(out, bundle, policies_dir, official_zip, protocol)
        write_json(out / "INPUT_IDENTITIES.json", dict(
            source_and_old_bundle=identities, official_zip=official_identity,
            selected_policy_sha256=digest(policies_dir / "policies.json"),
            selection_seal_sha256=digest(policies_dir / "SELECTION_FIXED_BEFORE_TEST.json")))
        write_json(out / "environment.json", dict(
            python=platform.python_version(), numpy=np.__version__, platform=platform.platform(),
            started_at_utc=datetime.now(timezone.utc).isoformat(),
            protocol_sha256=FROZEN_PROTOCOL_SHA256,
            selected_v2_environment=read_json(policies_dir / "environment.json"),
            computation="Frozen float32 generator, float64 continuation heads; exact finite expected law and independently executed selected paths"))
        metadata = protocol["official_metadata_claim"]
        with zipfile.ZipFile(out / "official/optical_recognition_handwritten_digits.zip") as archive:
            tes_payload, tes_identity = official_member(archive, "optdigits.tes")
            tes_pixels, tes_labels = parse_official_csv(
                tes_payload, metadata["optdigits.tes_rows"], metadata["test_label_counts"])
            relation = align_official_test(tes_pixels, tes_labels, bundle)
            write_json(out / "SOURCE_RELATION_PASSED.json", dict(
                **relation, official_tes=tes_identity,
                tra_content_parsed_before_gate=False, protocol_sha256=FROZEN_PROTOCOL_SHA256))
            # The new partition is not read or parsed until the exact old-source gate passes.
            tra_payload, tra_identity = official_member(archive, "optdigits.tra")
            tra_pixels, tra_labels = parse_official_csv(
                tra_payload, metadata["optdigits.tra_rows"], metadata["training_label_counts"])
        write_json(out / "OFFICIAL_MEMBERS.json", {"optdigits.tes": tes_identity, "optdigits.tra": tra_identity})
        write_json(out / "DUPLICATES.json", duplicate_report(tra_pixels, tra_labels, tes_pixels, tes_labels))
        data = corrupt_inputs(tra_pixels, tra_labels)
        inputs_receipt = save_npz(out / "confirmation_inputs.npz", data)
        write_json(out / "CORRUPTION_FIXED_BEFORE_SCORING.json", dict(
            source_relation_passed=True, input_arrays=inputs_receipt,
            corruption=protocol["corruption"], all_rows_retained=True,
            policy_sha256=digest(policies_dir / "policies.json"), labels_never_passed_to_rollout=True))
        exact_runs, actual_runs = [], []
        for seed in SEEDS:
            choice = choices[str(seed)]
            weights = load_weights(bundle / f"run/training/seed_{seed}/joint.npz")
            policy, static_route = choice["policies"]["100"], choice["static_route"]
            exact_runs.append(exact_evaluation(weights, data["x"], data["clean_target"], data["label"],
                                               policy, static_route, protocol["evaluation"]["batch_size"]))
            actual_runs.append(actual_evaluation(weights, data["x"], data["clean_target"], data["label"],
                                                 policy, static_route, seed))
            print(json.dumps(dict(stage="confirmation_seed_completed", seed=seed,
                                  all_rows=len(data["label"]), elapsed_seconds=time.perf_counter() - began)), flush=True)
        exact = {name: np.stack([result[name] for result in exact_runs]) for name in exact_runs[0]}
        actual = {name: np.stack([result[name] for result in actual_runs]) for name in actual_runs[0]}
        gaps = exact["utility"][:, 0] - exact["utility"][:, 1]
        bootstrap = paired_bootstrap(gaps, protocol["uncertainty"]["bootstrap_replicates"])
        exact_receipt = save_npz(out / "exact_per_input.npz", {
            **exact, "official_tra_row_id": data["official_tra_row_id"],
            "generator_seed": np.asarray(SEEDS, dtype=np.int64), "paired_utility_gap": gaps})
        actual_receipt = save_npz(out / "actual_paths.npz", {
            **actual, "official_tra_row_id": data["official_tra_row_id"],
            "generator_seed": np.asarray(SEEDS, dtype=np.int64)})
        bootstrap_receipt = save_npz(out / "bootstrap.npz", {"paired_mean_gap": bootstrap})
        write_json(out / "ARRAY_LAYOUTS.json", dict(
            seed_order=list(SEEDS), mode_order=list(MODES), route_code_order=[r or "STOP" for r in ROUTES],
            trace_action_codes={"0": "STOP", "1": "T", "2": "I", "-1": "absent"},
            trace_slots=2, absent_trace_score="Zero padding with trace_scores_count=0",
            exact=exact_receipt, actual=actual_receipt, bootstrap=bootstrap_receipt))
        summary = summarize(exact, actual, choices, bootstrap, data["label"])
        write_json(out / "results.json", summary)
        if verify_sources_and_bundle(protocol, bundle) != source_before:
            raise RuntimeError("Source or old bundle changed during confirmation")
        verify_hash(official_zip, official_identity["sha256"])
        verify_hash(policies_dir / "policies.json", digest(out / "v2_selection/policies.json"))
        write_json(out / "completion.json", dict(
            status="evaluation_completed", wall_seconds=time.perf_counter() - began,
            primary_mean_gap=summary["primary_mean_gap"], all_rows=len(data["label"]),
            protocol_sha256=FROZEN_PROTOCOL_SHA256, source_relation_passed=True,
            labels_or_results_used_to_fit_or_select=False, packaging_receipt="ARCHIVE_RECEIPT.json"))
        receipt = package_result(out, protocol["artifact"]["archive_byte_limit"])
        return dict(results=summary, archive=receipt)
    except Exception as error:
        write_json(out / "FAILURE.json", dict(
            status="aborted", exception=type(error).__name__, message=str(error),
            protocol_sha256=FROZEN_PROTOCOL_SHA256, elapsed_seconds=time.perf_counter() - began,
            interpretation="Preserved failure; do not reinterpret as a completed confirmation or silently change the frozen design"))
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--policies-dir", type=Path, required=True)
    parser.add_argument("--official-zip", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.bundle, args.policies_dir, args.official_zip, args.output),
                     default=serial, allow_nan=False))
