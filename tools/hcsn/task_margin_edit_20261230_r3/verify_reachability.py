"""Verify the two stored reachability proofs without a solver or neuron calls."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import time
import uuid
import zipfile

import numpy as np

ARCHIVE_SHA = "7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9"
RESULT_SHA = "9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4"
SOURCE_COMMIT = "36dfe373f20fa2e26eaf835b95d5a27e210aa703"


def rational(value):
    return Fraction.from_float(float(value))


def lower_float(value):
    number = float(value)
    return math.nextafter(number, -math.inf) if rational(number) > value else number


def upper_float(value):
    number = float(value)
    return math.nextafter(number, math.inf) if rational(number) < value else number


def inspect_representation(name, rows, saved, old, candidate):
    h = np.asarray([r["features"][name] for r in rows], dtype=np.float64)
    labels = np.asarray([r["label"] for r in rows])
    is_static = np.asarray([r["kind"] == "static" for r in rows])
    assert old.shape == candidate.shape == (2, 24)
    assert old.dtype == candidate.dtype == np.dtype("<f4")
    assert np.isfinite(h).all() and np.isfinite(candidate).all()
    assert np.array_equal(old[0], -old[1])
    assert np.array_equal(candidate[0], -candidate[1])
    prior_values = h @ old.astype(np.float64).T
    prior_score = prior_values[:, 1] - prior_values[:, 0]
    prior_label = np.where(prior_score > 0, 1, -1)
    original_correct = is_static & (prior_label == labels)
    selected_rows = []
    selected_seeds = []
    old_errors = 0
    for seed in sorted(set(r["seed"] for r in rows if r["kind"] == "static")):
        pair = [i for i, r in enumerate(rows) if r["kind"] == "static" and r["seed"] == seed]
        assert len(pair) == 2 and {rows[i]["mirror"] for i in pair} == {-1, 1}
        errors = sum(int(prior_label[i] != labels[i]) for i in pair)
        if errors and old_errors < math.ceil(is_static.sum() / 20):
            selected_rows.extend(pair)
            selected_seeds.append(seed)
            old_errors += errors
    selected = set(selected_rows)
    indices = [i for i in range(len(rows)) if i in selected or not is_static[i] or original_correct[i]]
    signs = [int(labels[i] if i in selected else prior_label[i]) for i in indices]
    margins = [.0001 if i in selected else max(.05 * abs(float(prior_score[i])), .0001) for i in indices]
    scales = np.sqrt(np.maximum(np.mean(h * h, axis=0), 1e-12))
    assert indices == saved["constraint_row_indices"]
    assert selected_rows == saved["selected_target_row_indices"]
    assert selected_seeds == saved["selected_seeds"]
    assert [rows[i]["row_id"] for i in indices] == saved["constraint_row_ids"]
    assert signs == saved["constraint_signs"] and margins == saved["required_margins"]
    assert np.array_equal(scales, saved["rms"])
    roles = ["selected_static_truth" if i in selected else
             ("dynamic_old_sign" if not is_static[i] else "correct_static_old_sign") for i in indices]
    assert roles == saved["constraint_roles"]
    a = [[sign * rational(x) for x in h[i]] for i, sign in zip(indices, signs)]
    prior = [rational(old[1, j]) - rational(old[0, j]) for j in range(24)]
    scale = [rational(x) for x in scales]
    rhs = [rational(mu) - sum(x * w for x, w in zip(row, prior)) for row, mu in zip(a, margins)]
    certificate = saved["exact_required_margin_dual"]
    multiplier = [rational(x) for x in certificate["unscaled_nonnegative_multipliers"]]
    factor = Fraction(certificate["normalization_exact"])
    assert len(multiplier) == len(indices) and min(multiplier) >= 0 and factor >= 1
    normalized = [x / factor for x in multiplier]
    projection = [sum(a[i][j] * normalized[i] for i in range(len(a))) for j in range(24)]
    dual_slack = [scale[j] - abs(projection[j]) for j in range(24)]
    assert min(dual_slack) >= 0
    bound = sum(x * c for x, c in zip(normalized, rhs))
    assert bound == Fraction(certificate["lower_bound_exact"])
    assert lower_float(bound) == certificate["lower_bound_rounded_down"]
    assert bound > 4 and certificate["required_margin_budget_four_infeasible_proved"]
    effective = [rational(candidate[1, j]) - rational(candidate[0, j]) for j in range(24)]
    norm = sum(scale[j] * abs(effective[j] - prior[j]) for j in range(24))
    evaluated = h @ candidate.astype(np.float64).T
    actual_score = evaluated[:, 1] - evaluated[:, 0]
    predictions = np.where(actual_score > 0, 1, -1)
    unit = Fraction(1, 2**53)
    gamma = 51 * unit / (1 - 51 * unit)
    epsilon = Fraction(100, 2**1074)
    signed_lower = []
    for i, sign, margin in zip(indices, signs, margins):
        exact_score = sum(rational(h[i, j]) * effective[j] for j in range(24))
        magnitude = sum(abs(rational(h[i, j]) * rational(candidate[k, j]))
                        for j in range(24) for k in (0, 1))
        error = gamma * magnitude + epsilon
        lower = sign * exact_score - error
        assert abs(rational(actual_score[i]) - exact_score) <= error
        assert lower >= rational(margin)
        signed_lower.append(lower)
    assert norm > 4
    assert upper_float(norm) == saved["stored_check"]["stored_rms_coordinate_l1_update"]
    assert lower_float(min(signed_lower)) == saved["stored_check"]["minimum_certified_signed_margin"]
    assert not saved["stored_check"]["accepted"]
    assert saved["stored_check"]["exact_stored_margin_pass"]
    assert not saved["stored_check"]["stored_metric_budget_pass"]
    assert np.all(predictions[selected_rows] == labels[selected_rows])
    assert np.all(predictions[original_correct] == prior_label[original_correct])
    assert np.all(predictions[~is_static] == prior_label[~is_static])
    accuracy = float(np.mean(predictions[is_static] == labels[is_static]))
    old_accuracy = float(np.mean(prior_label[is_static] == labels[is_static]))
    assert accuracy == saved["training_static_accuracy"]
    assert old_accuracy == saved["training_prior_static_accuracy"]
    assert hashlib.sha256(candidate.tobytes()).hexdigest() == saved["stored_field_sha256"]
    return dict(selected_seeds=selected_seeds, selected_old_errors=old_errors,
        protected_rows=len(indices), dynamic_rows=int((~is_static).sum()),
        old_correct_static_rows=int(original_correct.sum()),
        exact_dual_lower_bound=str(bound), dual_lower_bound_rounded_down=lower_float(bound),
        minimum_exact_dual_slack=str(min(dual_slack)), dual_inequalities_pass=True,
        required_budget_four_infeasible_for_fixed_constraints=True,
        actual_stored_cost_exact=str(norm), actual_stored_cost_rounded_up=upper_float(norm),
        all_stored_margin_checks_pass=True, stored_budget_rejected=True,
        static_training_accuracy_before=old_accuracy, static_training_accuracy_after=accuracy,
        changed_dynamic_predictions=0, lost_original_correct_static=0,
        field_sha256=hashlib.sha256(candidate.tobytes()).hexdigest())


def main(training_archive, result_path, fields_path, output_file):
    started = time.perf_counter()
    raw = Path(training_archive).read_bytes()
    result_bytes = Path(result_path).read_bytes()
    fields_bytes = Path(fields_path).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == ARCHIVE_SHA
    assert hashlib.sha256(result_bytes).hexdigest() == RESULT_SHA
    result = json.loads(result_bytes)
    assert result["source_commit"] == SOURCE_COMMIT
    assert result["status"] == "completed" and result["actual_lp_call_attempts"] == 2
    assert result["core_forward_calls"] == result["new_episode_seeds_executed"] == 0
    assert not result["decoded_calibration_or_heldout_members"]
    assert hashlib.sha256(fields_bytes).hexdigest() == result["field_archive_sha256"]
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        train = archive.read("results/TRAIN_EPISODES.jsonl.gz")
        priors = archive.read("results/FIELDS.npz")
    rows = [json.loads(line) for line in gzip.decompress(train).splitlines()]
    assert len(rows) == 384 and all(r["split"] == "train" for r in rows)
    assert hashlib.sha256(train).hexdigest() == result["training_member_sha256"]
    report = dict(schema="hepta.hcsn.task-margin-reachability-independent-check.v1",
        execution_id=str(uuid.uuid4()), utc=datetime.now(timezone.utc).isoformat(),
        python=platform.python_version(), numpy=np.__version__,
        source_commit=SOURCE_COMMIT, reachability_execution_id=result["execution_id"],
        input_archive_sha256=ARCHIVE_SHA, result_sha256=RESULT_SHA,
        verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        solver_calls=0, core_forward_calls=0, new_seeds=0,
        decoded_heldout_or_calibration=False, checks={})
    with np.load(io.BytesIO(priors), allow_pickle=False) as old, np.load(io.BytesIO(fields_bytes), allow_pickle=False) as fields:
        for name in ("hcsn", "ewma"):
            prior = old[name + "_prior"]
            assert np.array_equal(prior, fields[name + "_prior"])
            report["checks"][name] = inspect_representation(
                name, rows, result["probes"][name], prior, fields[name + "_probe"])
    report.update(all_checks_pass=True, elapsed_seconds=time.perf_counter()-started,
        scope="Stored rows and this fixed repair/protection set only. No optimizer, unseen-task retention, unrounded-feature enclosure or alternative-repair impossibility.")
    Path(output_file).write_text(json.dumps(report, indent=2, allow_nan=False) + chr(10))
    print(json.dumps(report, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--training-archive", required=True)
    parser.add_argument("--result", required=True)
    parser.add_argument("--fields", required=True)
    parser.add_argument("--output-file", required=True)
    args = parser.parse_args()
    main(args.training_archive, args.result, args.fields, args.output_file)

