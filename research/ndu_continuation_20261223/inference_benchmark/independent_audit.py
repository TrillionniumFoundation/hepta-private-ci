"""Audit archived benchmark data without importing or rerunning its generator."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import platform
import zipfile

import numpy as np

ARCHIVE_SHA = "74ab71402d70a001af6b91dd2c504df4ce5f79f4c6c44045cc76baad7cc5e9c6"
CONFIRMATION_SHA = "fb65bafe5905fddebe487cb5bf810bef3347a7f9381cd57ebefc4b0bec7f6264"
SEEDS = (1103, 2207, 3301)
ARMS = ("raw_json_frozen", "prepared_arrays_frozen", "prepared_numpy", "prepared_hia", "static_t")
ROUTES, ACTIONS = ("", "T", "TI", "I", "IT"), ("STOP", "T", "I")
N = 3823


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def archive_files(path, expected_sha, expected_bytes):
    raw = path.read_bytes()
    assert len(raw) == expected_bytes and digest(raw) == expected_sha, "Outer archive identity"
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)) and archive.testzip() is None
        assert all(not PurePosixPath(n).is_absolute() and ".." not in PurePosixPath(n).parts for n in names)
        files = {name: archive.read(name) for name in names}
    manifest = json.loads(files["FILE_MANIFEST.json"])["files"]
    assert set(files) == set(manifest) | {"FILE_MANIFEST.json"}
    for name, expected in manifest.items():
        assert len(files[name]) == expected["bytes"] and digest(files[name]) == expected["sha256"], name
    return files


def arrays(raw):
    with np.load(io.BytesIO(raw), allow_pickle=False) as data:
        return {name: data[name].copy() for name in data.files}


def near(actual, expected, tolerance=1e-14):
    np.testing.assert_allclose(actual, expected, rtol=tolerance, atol=tolerance)


def record(data, index):
    trace = []
    for step in range(int(data["trace_length"][index])):
        key = index + (step,)
        count = int(data["trace_scores_count"][key])
        assert 0 <= count <= 2
        trace.append(dict(token=int(data["trace_token"][key]),
            action=ACTIONS[int(data["trace_action"][key])],
            spent_before=int(data["trace_spent_before"][key]),
            controller_macs=int(data["trace_controller_macs"][key]),
            scores=data["trace_scores"][key][:count].tolist() if count else None))
    return dict(route=ROUTES[int(data["route_code"][index])], token=int(data["token"][index]),
        macs=int(data["macs"][index]), forced_stop=bool(data["forced_stop"][index]), trace=trace)


def identity(header, image):
    return hashlib.sha256(json.dumps(header, sort_keys=True, separators=(",", ":"),
        allow_nan=False).encode() + b"\0" + image.tobytes()).digest()


def compare_headers(left, right, image_left, image_right):
    flags = [left[k] != right[k] for k in ("route", "token", "macs", "forced_stop")]
    trace_changed = len(left["trace"]) != len(right["trace"])
    scores_changed, score_error = trace_changed, 0.0
    for a, b in zip(left["trace"], right["trace"]):
        trace_changed |= any(a[k] != b[k] for k in ("token", "action", "spent_before", "controller_macs"))
        if a["scores"] is None or b["scores"] is None:
            scores_changed |= (a["scores"] is None) != (b["scores"] is None)
        else:
            aa, bb = np.asarray(a["scores"], np.float64), np.asarray(b["scores"], np.float64)
            scores_changed |= aa.shape != bb.shape or aa.tobytes() != bb.tobytes()
            if aa.shape == bb.shape:
                score_error = max(score_error, float(np.max(np.abs(aa - bb))))
    image_changed = image_left.tobytes() != image_right.tobytes()
    image_error = float(np.max(np.abs(image_left.astype(float) - image_right.astype(float))))
    flags.extend((trace_changed, image_changed, scores_changed,
                  identity(left, image_left) != identity(right, image_right)))
    return np.asarray(flags), np.asarray((score_error, image_error))


def verify_canonical(data, timed):
    np.testing.assert_array_equal(data["generator_seed"], SEEDS)
    np.testing.assert_array_equal(data["official_tra_row_id"], np.arange(N))
    np.testing.assert_array_equal(data["arm_name"], ARMS)
    assert data["image"].shape == (3, 5, N, 64) and data["image"].dtype == np.float32
    assert data["trace_scores"].shape == (3, 5, N, 2, 2) and data["trace_scores"].dtype == np.float64
    assert np.isfinite(data["image"]).all() and np.isfinite(data["trace_scores"]).all()
    assert ((data["token"] >= 0) & (data["token"] < 10)).all()
    assert ((data["image"] >= 0) & (data["image"] <= 1)).all()
    assert (data["macs"] <= 18000).all()
    # The frozen generator names route exhaustion "forced_stop"; it is not a budget error.
    np.testing.assert_array_equal(data["forced_stop"], np.isin(data["route_code"], (2, 4)))
    assert ((data["trace_length"] >= 1) & (data["trace_length"] <= 2)).all()
    assert timed["output_digests"].shape == (3, N, 3, 5, 32)
    assert timed["differences"].shape == (3, 3, 5, N, 8)
    assert timed["maximum_errors"].shape == (3, 3, 5, N, 2)
    verified = 0
    for seed_index in range(3):
        for row in range(N):
            reference = record(data, (seed_index, 0, row))
            reference_image = data["image"][seed_index, 0, row]
            for arm in range(5):
                index = (seed_index, arm, row)
                candidate, image = record(data, index), data["image"][index]
                calculated = np.frombuffer(identity(candidate, image), np.uint8)
                for repetition in range(3):
                    np.testing.assert_array_equal(calculated, timed["output_digests"][seed_index, row, repetition, arm])
                flags, error = compare_headers(candidate, reference, image, reference_image)
                for repetition in range(3):
                    np.testing.assert_array_equal(flags, timed["differences"][repetition, seed_index, arm, row])
                    np.testing.assert_array_equal(error, timed["maximum_errors"][repetition, seed_index, arm, row])
                verified += 1
    assert not timed["differences"][:, :, :4].any()
    assert not timed["repeat_changed"].any()
    assert (data["route_code"][:, 4] == 1).all() and (data["macs"][:, 4] == 8992).all()
    return dict(canonical_records_reconstructed=verified, timed_record_digests_verified=3*verified,
        all_three_prepared_arms_byte_identical=True, all_later_rounds_identical=True,
        static_t_discrete_route_and_cost_verified=True)


def verify_timing(timed, warm, results):
    times, total = timed["rollout_ns"], timed["request_ns"]
    assert times.shape == total.shape == (3, 3, 5, N)
    assert times.dtype == total.dtype == np.int64
    assert (times > 0).all() and (total >= times).all()
    assert warm["rollout_ns"].shape == warm["request_ns"].shape == (3, 5, 32)
    assert (warm["rollout_ns"] > 0).all() and (warm["request_ns"] >= warm["rollout_ns"]).all()
    assert warm["differences"].shape == (3, 5, 32, 8) and not warm["differences"][:, :4].any()
    order = np.zeros((3, 3, 5, 5), np.int64)
    for repetition in range(3):
        for seed_index in range(3):
            for row in range(N):
                shift = (repetition + seed_index + row) % 5
                for position in range(5):
                    order[repetition, seed_index, (position + shift) % 5, position] += 1
    np.testing.assert_array_equal(order, timed["order_positions"])
    rows, details = [], []
    means = times.mean(axis=(0, 1, 3)) / 1e9
    for arm, name in enumerate(ARMS):
        values = times[:, :, arm].astype(float) / 1e9
        observed = results["timings"][name]
        assert observed["path_count"] == values.size == 34407
        calculations = dict(total_rollout_seconds=values.sum(), mean_rollout_seconds=values.mean(),
            median_rollout_seconds=np.median(values), p05_p95_rollout_seconds=np.quantile(values, [.05, .95]),
            total_rng_and_rollout_seconds=total[:, :, arm].sum()/1e9,
            per_round_seed_mean_rollout_seconds=values.mean(-1),
            per_round_seed_total_rollout_seconds=values.sum(-1),
            warmup_rollout_seconds=warm["rollout_ns"][:, arm].sum()/1e9,
            warmup_rng_and_rollout_seconds=warm["request_ns"][:, arm].sum()/1e9)
        for key, value in calculations.items():
            near(value, observed[key])
        rows.append(dict(arm=name, timed_paths=values.size, mean_ms=means[arm]*1000,
            median_ms=float(np.median(values))*1000,
            raw_over_arm=float(means[0]/means[arm]), static_over_arm=float(means[4]/means[arm])))
        for repetition in range(3):
            for seed_index, seed in enumerate(SEEDS):
                details.append(dict(arm=name, round=repetition, seed=seed,
                    mean_ms=float(values[repetition, seed_index].mean()*1000),
                    total_seconds=float(values[repetition, seed_index].sum())))
    for base, candidate in ((0, 1), (1, 2), (2, 3), (4, 2), (4, 3)):
        left, right = times[:, :, base].astype(float), times[:, :, candidate].astype(float)
        ratio = results["timing_ratios"][ARMS[base]+"/"+ARMS[candidate]]
        near(left.sum()/right.sum(), ratio["ratio_of_total_rollout_times"])
        near(np.median(left/right), ratio["median_paired_path_time_ratio"])
        near(left.sum(-1)/right.sum(-1), ratio["per_round_seed_ratio_of_totals"])
    assert results["timed_paths"] == times.size == 172035 and results["warmup_paths"] == 480
    return rows, details, dict(
        raw_to_prepared_numpy_speed_ratio=float(means[0]/means[2]),
        hia_relative_to_prepared_numpy_extra_time=float(means[3]/means[2]-1),
        prepared_numpy_relative_to_static_extra_time=float(means[2]/means[4]-1),
        prepared_hia_relative_to_static_extra_time=float(means[3]/means[4]-1),
        all_45_seed_round_means_and_five_ratio_pairs_verified=True,
        arm_order_counts_reconstructed=True,
        warmup_scope="Retained timer constraints/totals and dynamic-equivalence flags checked; full warmup output bytes were not archived.",
        timing_scope="Archived observations, not a fresh timing run. Repeats reuse the same output streams and are not independent model trials.")


def verify_scores(data, scores, inputs, results):
    target, label = inputs["clean_target"].astype(float), inputs["label"]
    weight = 1 + 3 * target
    error = ((data["image"].astype(float) - target[None, None])**2 * weight[None, None]).sum(-1)
    error /= weight.sum(-1)[None, None]
    accuracy = (data["token"] == label[None, None]).astype(float)
    quality = accuracy * (1-error)
    calculated = dict(utility=quality-5e-6*data["macs"], quality=quality,
                      accuracy=accuracy, pixel_error=error, macs=data["macs"])
    maximum = {}
    for metric, values in calculated.items():
        assert scores[metric].shape == (3, 5, N) and np.isfinite(scores[metric]).all()
        near(values, scores[metric])
        maximum[metric] = float(np.max(np.abs(values-scores[metric])))
        for arm, name in enumerate(ARMS):
            near(values[:, arm].mean(), results["canonical_first_round_scores"][name][metric])
    return dict(maximum_recomputed_score_errors=maximum,
        canonical_dynamic_minus_static_sampled_utility=float((calculated["utility"][:, 0]-calculated["utility"][:, 4]).mean()),
        score_scope="One preserved first-round sample per seed and row; this does not replace the earlier exact-expectation confirmation.")


def verify_provenance(files, confirmation, local_source):
    protocol = json.loads(files["source/PROTOCOL.json"])
    identities = json.loads(files["INPUT_IDENTITIES.json"])
    seal = json.loads(files["GENERATION_SEALED_BEFORE_SCORING.json"])
    assert seal["generation_complete"] and not seal["targets_decoded"]
    assert seal["timed_path_count"] == 172035
    for name, sha in identities["source_sha256"].items():
        assert digest(files["source/"+name]) == sha == seal["source_sha256"][name]
        assert files["source/"+name] == (local_source/name).read_bytes()
    assert identities["protocol_sha256"] == digest(files["source/PROTOCOL.json"])
    assert identities["confirmation_input"] == protocol["inputs"]
    assert files["source/numpy_model.py"] == confirmation["source/numpy_model.py"]
    assert digest(files["source/numpy_model.py"]) == identities["frozen_model_sha256"]
    for name, sha in protocol["inputs"]["hia_file_sha256"].items():
        assert digest(files["source/hia_gate/"+name]) == sha
    for name, sha in seal["files"].items():
        assert digest(files[name]) == sha
    policies_raw = confirmation["v2_selection/policies.json"]
    assert digest(policies_raw) == identities["policy_sha256"]
    assert digest(confirmation["confirmation_inputs.npz"]) == identities["corrupted_input_npz_sha256"]
    policies = json.loads(policies_raw)
    for seed in SEEDS:
        name = f"frozen_weights/seed_{seed}.npz"
        assert files[name] == confirmation[f"old_bundle/run/training/seed_{seed}/joint.npz"]
        assert digest(files[name]) == policies[str(seed)]["checkpoint_sha256"]
    return dict(benchmark_archive_members=len(files), confirmation_archive_members=len(confirmation),
        all_manifests_and_source_bytes_verified=True, fixed_model_and_policy_identity_verified=True,
        generation_seal_consistent=True)


def run(archive, confirmation, output):
    source = Path(__file__).resolve().parent
    output.mkdir(parents=True, exist_ok=False)
    files = archive_files(archive, ARCHIVE_SHA, 17015515)
    original = archive_files(confirmation, CONFIRMATION_SHA, 9221712)
    provenance = verify_provenance(files, original, source)
    data, timed = arrays(files["canonical_outputs.npz"]), arrays(files["all_timed_paths.npz"])
    results = json.loads(files["results.json"])
    canonical = verify_canonical(data, timed)
    assert files["repeat_changes.jsonl"] == b""
    rows, details, timing = verify_timing(timed, arrays(files["warmup.npz"]), results)
    score = verify_scores(data, arrays(files["canonical_scoring.npz"]),
                          arrays(original["confirmation_inputs.npz"]), results)
    report = dict(schema="hepta.ndu.inference-benchmark.independent-audit.v1", passed=True,
        archive_sha256=ARCHIVE_SHA, confirmation_sha256=CONFIRMATION_SHA,
        checker_sha256=digest(Path(__file__).read_bytes()), python=platform.python_version(), numpy=np.__version__,
        provenance=provenance, canonical=canonical, timing=timing, scoring=score,
        native_scope="This checker verifies retained native outputs against fresh raw outputs. The separate integer-semantic audit checks the Q24 contract and resource ledger.",
        independence="Does not import benchmark, records, prepared, model, or HIA code; no generator or timing rerun.")
    for name, table in (("timing_summary.csv", rows), ("timing_all_seed_rounds.csv", details)):
        with (output/name).open("x", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(table[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(table)
    with (output/"summary.json").open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--confirmation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.archive, args.confirmation, args.output), indent=2))
