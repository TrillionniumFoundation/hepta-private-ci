"""Audit saved fixed-panel quality evidence without fitting or native forwards."""
import os
for _key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_key] = "1"
import argparse
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
import struct
import numpy as np

from audit_ce_evidence import (FAMILIES, METHODS, LABEL_SHA, TEST_LABEL_SHA,
                               pinned, verify, logits, metrics)

PROTOCOL_SHA = "1de8bee84b969a42034292bc41912acf32cae53cbd039e3fa4ff49cbf5908e16"
RUNNER_SHA = "b8aad154a88b20d855db2d930d5cc845e261c9fad7111f7673e2033711099ff3"
MODEL_SHA = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
HISTORICAL = {"historical_h48_ce": 3307, "historical_h48_q48_ce": 3319}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def same_metrics(actual, reported):
    assert actual["correct"] == reported["correct"]
    for name in ("nll", "brier"):
        assert abs(actual[name] - reported[name]) < 1e-12


def pair(left, right, first, second, labels):
    a, b = np.argmax(first, axis=1), np.argmax(second, axis=1)
    ca, cb = a == labels, b == labels
    return {"left": left, "right": right, "rows": len(labels),
            "prediction_changes": int(np.count_nonzero(a != b)),
            "argmax_all_equal": bool(np.array_equal(a, b)),
            "logits_all_bit_equal": first.tobytes() == second.tobytes(),
            "max_logit_absolute_difference": float(np.max(abs(first.astype(np.float64) - second.astype(np.float64)))),
            "right_rescues_left": int(np.count_nonzero(~ca & cb)),
            "right_regresses_left": int(np.count_nonzero(ca & ~cb)),
            "both_correct": int(np.count_nonzero(ca & cb)),
            "both_wrong": int(np.count_nonzero(~ca & ~cb))}


def verify_pair(actual, saved):
    for key, value in actual.items():
        if key == "max_logit_absolute_difference":
            assert abs(value - saved[key]) <= 1e-12
        else:
            assert value == saved[key], (key, value, saved[key])


def exact_f32_product(alpha, bits):
    # Independent exact-rational nearest-neighbor rounding, rather than the
    # original significand/divmod implementation. Positive alpha preserves sign.
    sign, magnitude_bits = bits & 0x80000000, bits & 0x7fffffff
    if magnitude_bits == 0:
        return bits
    magnitude = struct.unpack("<f", struct.pack("<I", magnitude_bits))[0]
    exact = Fraction.from_float(alpha) * Fraction.from_float(magnitude)
    approximate = struct.unpack("<I", struct.pack("<f", alpha*magnitude))[0]
    candidates = [b for b in (approximate-1, approximate, approximate+1) if 0 <= b < 0x7f800000]
    def distance(b):
        value = struct.unpack("<f", struct.pack("<I", b))[0]
        return abs(Fraction.from_float(value) - exact), b & 1
    return sign | min(candidates, key=distance)


def head(raw):
    assert raw[:8] == b"HCPHEAD1"
    dimension = struct.unpack_from("<I", raw, 8)[0]
    assert dimension in (48, 96) and len(raw) == 12 + 40*(dimension+1)
    values = np.frombuffer(raw, dtype="<f4", offset=12)
    return values[:10*dimension].reshape(10, dimension), values[10*dimension:]


def main(args):
    selection_dir, quality_dir = args.selection, args.quality
    selection = json.loads((selection_dir / "SELECTION.json").read_bytes())
    quality = json.loads((quality_dir / "RESULT.json").read_bytes())
    freeze = verify(selection_dir, "FROZEN_SELECTION.json", args.expected_freeze_sha)
    quality_seal = verify(quality_dir)
    assert quality["selection_freeze_sha256"] == freeze
    assert selection["protocol_sha256"] == quality["protocol_sha256"] == PROTOCOL_SHA
    assert selection["runner_sha256"] == quality["runner_sha256"] == RUNNER_SHA
    assert selection["status"] == "selection_frozen" and selection["terminal_fits"] == 18
    assert quality["status"] == "completed_fixed_public_test_regression"
    assert quality["public_test_historically_observed"] and quality["pre_protocol_test_source_hash_read_disclosed"]
    assert quality["additional_calibrations"] == quality["backward_calls"] == 0
    assert quality["production_modified"] is False
    assert selection["test_bytes_read_in_this_select"] == 0
    assert selection["calibrations"] == 19
    train_y = np.frombuffer(pinned(args.data / "training/labels.u8", LABEL_SHA), dtype="u1")
    test_y = np.frombuffer(pinned(args.data / "public_test/labels.u8", TEST_LABEL_SHA), dtype="u1")
    parent = pinned(args.data / "source/model.bin", MODEL_SHA)
    fit = np.arange(7494) % 5 != 0
    assert int(fit.sum()) == 5995 and int((~fit).sum()) == 1499
    candidates = {row["candidate_id"]: row for row in selection["candidates"]}
    raw_ids = {f"{family}_{method}_l{li}" for family, method, li in itertools.product(FAMILIES, METHODS, range(3))}
    expected_candidates = raw_ids | {name + "_cal" for name in raw_ids} | {"parent_raw", "parent_raw_cal"} | set(HISTORICAL)
    assert set(candidates) == expected_candidates and len(candidates) == 40
    cached, raw_heads, recomputed_validation = {}, {}, {}
    calibration_errors = []
    for identifier, entry in candidates.items():
        raw = pinned(selection_dir / (identifier + ".head"), entry["head_sha256"])
        head(raw)
        raw_heads[identifier] = raw
        z = logits(selection_dir / (identifier + ".logits"), 7494)
        cached[identifier] = z
        train_metrics, val_metrics = metrics(z[fit], train_y[fit]), metrics(z[~fit], train_y[~fit])
        same_metrics(train_metrics, entry["fit"])
        same_metrics(val_metrics, entry["validation"])
        recomputed_validation[identifier] = val_metrics
    for identifier, entry in candidates.items():
        if not entry["calibrated_flag"]:
            continue
        base = identifier[:-4]
        alpha = entry["alpha"]
        assert math.isfinite(alpha) and .01 <= alpha <= 100 and alpha.hex() == entry["alpha_hex"]
        assert entry["calibration"]["updates"] == 64 and entry["calibration"]["evaluations"] == 68
        raw = raw_heads[base]
        bits = struct.unpack("<" + "I"*((len(raw)-12)//4), raw[12:])
        materialized = raw[:12] + struct.pack("<" + "I"*len(bits), *(exact_f32_product(alpha, b) for b in bits))
        assert materialized == raw_heads[identifier]
        error = float(np.max(abs(cached[identifier].astype(np.float64) - alpha*cached[base].astype(np.float64))))
        recorded = json.loads((selection_dir / (base + ".calibration_machine_error.json")).read_bytes())
        assert error == recorded["max_abs_actual_vs_scaled_logit"]
        calibration_errors.append({"identifier": identifier, "alpha": alpha, "actual_vs_scaled_logit_max_absolute_error": error})
    def ordering(identifier):
        row = candidates[identifier]
        metric = recomputed_validation[identifier]
        return metric["nll"], -metric["correct"], row["lambda_index"], row["calibrated_flag"], identifier
    required = {"parent_raw", "parent_raw_cal", *HISTORICAL, *raw_ids}
    winners = {}
    for family, method in itertools.product(FAMILIES, METHODS):
        key = family + "_" + method
        pool = [identifier for identifier, entry in candidates.items() if entry["parent_baseline"] or
                (not entry["historical_comparator"] and entry["family"] == family and entry["method"] == method)]
        for field in ("primary_selection", "converged_only_selection"):
            allowed = pool if field == "primary_selection" else [identifier for identifier in pool
                       if candidates[identifier]["parent_baseline"] or candidates[identifier]["solver_converged"]]
            winner = min(allowed, key=ordering)
            saved = selection[field][key]
            assert winner == saved["winner"] and saved["pool_size"] == len(allowed)
            assert quality[field][key] == saved
            required.add(winner)
            if field == "primary_selection":
                winners[key] = winner
    assert selection["evaluation_ids"] == sorted(required)
    assert len(required) == 22 and set(quality["results"]) == required
    assert quality["identity_count"] == 22
    test_logits, quality_rows, native_unique = {}, [], set()
    full_forwards = 0
    for identifier in selection["evaluation_ids"]:
        record, entry = quality["results"][identifier], candidates[identifier]
        actual_name = record.get("identical_head_reused_from", identifier)
        assert record["candidate_id"] == identifier and record["head_sha256"] == entry["head_sha256"]
        for key in ("solver_converged", "calibrated_flag"):
            assert record[key] == entry[key]
        assert raw_heads[actual_name] == raw_heads[identifier]
        z_train = logits(quality_dir / (actual_name + ".train.logits"), 7494)
        z_test = logits(quality_dir / (actual_name + ".test.logits"), 3498)
        assert z_train.tobytes() == cached[identifier].tobytes()
        assert record["full_cached_bit_parity"] is True
        same_metrics(metrics(z_train[fit], train_y[fit]), record["fit"])
        same_metrics(metrics(z_train[~fit], train_y[~fit]), record["validation"])
        recomputed = metrics(z_test, test_y)
        same_metrics(recomputed, record["public_test"])
        if identifier in HISTORICAL:
            assert recomputed["correct"] == HISTORICAL[identifier]
        w, bias = head(raw_heads[identifier])
        materialized = parent[:8704] + w[:, :48].astype("<f4").tobytes() + bias.astype("<f4").tobytes()
        assert (quality_dir / (actual_name + ".hcsnpd01.bin")).read_bytes() == materialized
        assert len(materialized) == 10664 and materialized[:8704] == parent[:8704]
        assert record["structural_extension"] == (w.shape[1] == 96)
        if w.shape[1] == 96:
            assert (quality_dir / (actual_name + ".q_weights.f32")).read_bytes() == w[:, 48:].astype("<f4").tobytes()
        for key in ("train_native", "test_native"):
            native = record[key]["native"]
            assert native["event_parity"] and native["non_readout_unchanged"]
            assert native["physical_model_sha256"] == sha(materialized)
        if actual_name not in native_unique:
            full_forwards += sum(record[key]["native"]["full_forwards"] for key in ("train_native", "test_native"))
        native_unique.add(actual_name)
        test_logits[identifier] = z_test
        quality_rows.append({"identifier": identifier, "correct": recomputed["correct"],
                             "accuracy": recomputed["correct"]/3498, "nll": recomputed["nll"],
                             "brier": recomputed["brier"], "head_sha256": entry["head_sha256"],
                             "solver_converged": entry["solver_converged"], "calibrated_flag": entry["calibrated_flag"]})
    assert len(native_unique) == quality["unique_evaluated_heads"]
    assert full_forwards == quality["full_native_forwards"]
    pair_rows = []
    for saved in quality["same_lambda_raw_pairs"]:
        left, right = saved["left"], saved["right"]
        actual = pair(left, right, test_logits[left], test_logits[right], test_y)
        verify_pair(actual, saved)
        selection_pair = next(p for p in selection["same_lambda_raw_pairs"] if p["left"] == left and p["right"] == right)
        for split, mask in (("fit", fit), ("validation", ~fit)):
            verify_pair(pair(left, right, cached[left][mask], cached[right][mask], train_y[mask]), selection_pair[split])
        left_words = np.frombuffer(raw_heads[left], dtype="<u4", offset=12)
        right_words = np.frombuffer(raw_heads[right], dtype="<u4", offset=12)
        different = int(np.count_nonzero(left_words != right_words))
        assert different == selection_pair["physical_f32_different_words"]
        pair_rows.append({**actual, "f32_head_different_words": different,
                          "same_correct_count": metrics(test_logits[left], test_y)["correct"] == metrics(test_logits[right], test_y)["correct"]})
    assert len(pair_rows) == 18
    historical_pairs = []
    for saved in quality["parent_and_historical_comparisons"]:
        actual = pair(saved["left"], saved["right"], test_logits[saved["left"]], test_logits[saved["right"]], test_y)
        verify_pair(actual, saved)
        historical_pairs.append(actual)
    result = {
        "schema": "hepta.hcsn.independent-quality-evidence-audit.v1",
        "all_seals_source_identities_verified": True,
        "selection_freeze_sha256": freeze, "quality_seal_sha256": quality_seal,
        "quality_result_sha256": sha((quality_dir / "RESULT.json").read_bytes()),
        "quality_protocol_sha256": PROTOCOL_SHA, "quality_runner_sha256": RUNNER_SHA,
        "candidate_count": len(candidates), "fixed_panel_count": len(required),
        "unique_native_heads": len(native_unique), "original_native_forward_count": full_forwards,
        "all_fit_validation_metrics_from_40_saved_logit_files_reproduced": True,
        "all_19_fixed_calibrations_and_exact_one_RNE_heads_verified": True,
        "selection_reproduced_from_validation_only": True,
        "historical_comparators_excluded_from_selection": True,
        "all_22_panel_saved_predictions_metrics_native_cache_and_model_prefixes_verified": True,
        "alias_metadata_matches_current_candidate": True,
        "public_test_is_historically_observed_regression": True,
        "selected_winners": winners, "quality_rows": quality_rows,
        "same_lambda_raw_pairs": pair_rows, "parent_and_historical_pairs": historical_pairs,
        "calibration_machine_errors": calibration_errors,
        "original_select_wall_seconds": selection["wall_seconds"],
        "original_evaluate_wall_seconds": quality["wall_seconds"],
        "original_cached_head_rows": selection["native_cached_head_rows"],
        "new_fits": 0, "new_native_forwards": 0, "new_candidate_selection_or_test_tuning": 0,
        "audit_scope": "independent recomputation from sealed saved logits/heads; no candidate execution",
    }
    with args.out.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"out": str(args.out), "panel": len(required), "unique_native_heads": len(native_unique),
                      "winners": winners, "all_same_lambda_argmax_equal": all(p["argmax_all_equal"] for p in pair_rows)}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--selection", required=True, type=Path)
    parser.add_argument("--quality", required=True, type=Path)
    parser.add_argument("--expected-freeze-sha", required=True)
    parser.add_argument("--out", required=True, type=Path)
    main(parser.parse_args())
