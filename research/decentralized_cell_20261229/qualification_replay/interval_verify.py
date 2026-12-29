#!/usr/bin/env python3
"""Directed Decimal enclosures of replayed qualification wealth processes."""
import argparse
from decimal import (Context, Decimal, DivisionByZero, InvalidOperation, Overflow,
                     ROUND_CEILING, ROUND_FLOOR, Underflow)
import json
import math
from pathlib import Path
import time
import traceback

import numpy as np

from replay_observer import (CONTROLS, METHODS, REFERENCE_SHA256, SOURCE_SHA256, array_sha256,
                             differences, require, sha256, write_json)

PRECISION = 80
THRESHOLD = Decimal(960)
VARIANTS = ("rational_stakes", "binary64_stakes", "rounded_binary64_products")
RATIONAL_STAKES = tuple(Decimal(s) for s in ("0.25", "0.5", "0.9"))
BINARY_STAKES = tuple(Decimal.from_float(s) for s in (0.25, 0.5, 0.9))
ONE, THREE = Decimal(1), Decimal(3)


def contexts(precision):
    result = []
    for rounding in (ROUND_FLOOR, ROUND_CEILING):
        c = Context(prec=precision, rounding=rounding, Emin=-999999, Emax=999999)
        for signal in (DivisionByZero, InvalidOperation, Overflow, Underflow):
            c.traps[signal] = True
        result.append(c)
    return result


def iter_enclosures(gain, variant, precision=PRECISION):
    """Enclose exact products; every arithmetic operation names its rounding context."""
    require(variant in VARIANTS, "unknown arithmetic variant")
    gain = np.asarray(gain, dtype=np.float64)
    require(gain.ndim == 2 and gain.shape[1] == 4 and len(gain) > 0, "gain matrix shape")
    require(np.isfinite(gain).all() and np.all(np.abs(gain) <= 1), "strict finite gain bound")
    floor, ceiling = contexts(precision)
    lower = [[ONE] * 3 for _ in CONTROLS]
    upper = [[ONE] * 3 for _ in CONTROLS]
    stakes = RATIONAL_STAKES if variant == "rational_stakes" else BINARY_STAKES
    rounded = (gain[:, :, None] * np.asarray((0.25, 0.5, 0.9))[None, None, :]
               if variant == "rounded_binary64_products" else None)
    for t, row in enumerate(gain):
        mixed = []
        for c, value in enumerate(row):
            g = Decimal.from_float(float(value))
            for k, stake in enumerate(stakes):
                if rounded is None:
                    product_lo, product_hi = floor.multiply(stake, g), ceiling.multiply(stake, g)
                else:
                    product_lo = product_hi = Decimal.from_float(float(rounded[t, c, k]))
                factor_lo = floor.add(ONE, product_lo)
                factor_hi = ceiling.add(ONE, product_hi)
                require(factor_lo >= 0, "nonnegative wealth factor required")
                lower[c][k] = floor.multiply(lower[c][k], factor_lo)
                upper[c][k] = ceiling.multiply(upper[c][k], factor_hi)
            sum_lo = floor.add(floor.add(lower[c][0], lower[c][1]), lower[c][2])
            sum_hi = ceiling.add(ceiling.add(upper[c][0], upper[c][1]), upper[c][2])
            mixed.append((floor.divide(sum_lo, THREE), ceiling.divide(sum_hi, THREE)))
        yield mixed


def classification(bounds, threshold=THRESHOLD):
    if all(lo >= threshold for lo, _ in bounds):
        return 1
    if any(hi < threshold for _, hi in bounds):
        return -1
    return 0


def certifies_reported_first(statuses, first):
    if first is None:
        return bool(np.all(statuses == -1))
    return (1 <= first <= len(statuses) and statuses[first - 1] == 1
            and bool(np.all(statuses[:first - 1] == -1)))


def audit_variant(gain, variant, reported_first, replay_first, float_mask,
                  precision=PRECISION, threshold=THRESHOLD):
    statuses = np.empty(len(gain), dtype="i1")
    blockers = np.full(len(gain), 255, dtype="u1")
    records, final_bounds = [], None
    special = {1, len(gain)}
    for first in (reported_first, replay_first):
        if first is not None:
            special.update(p for p in (first - 1, first, first + 1) if 1 <= p <= len(gain))
    required_before = len(gain) if reported_first is None else reported_first - 1
    largest_blocking_upper, blocking_prefix, blocked_required = None, None, 0
    first_true = first_possible = None
    ambiguous, resolved_float_differences = [], []
    for prefix, bounds in enumerate(iter_enclosures(gain, variant, precision), start=1):
        status = classification(bounds, threshold)
        statuses[prefix - 1] = status
        if status == 1 and first_true is None:
            first_true = prefix
        if status != -1 and first_possible is None:
            first_possible = prefix
        if status == 0:
            ambiguous.append(prefix)
        if status == -1:
            control = min(range(4), key=lambda c: bounds[c][1])
            blockers[prefix - 1] = control
            if prefix <= required_before:
                blocked_required += 1
            if prefix <= required_before and (largest_blocking_upper is None
                                             or bounds[control][1] > largest_blocking_upper):
                largest_blocking_upper, blocking_prefix = bounds[control][1], prefix
        float_crossed = int(float_mask[prefix - 1]) == 15
        differs = status != 0 and ((status == 1) != float_crossed)
        if differs:
            resolved_float_differences.append(prefix)
        if prefix in special or status == 0 or differs:
            records.append(dict(prefix=prefix, classification=status,
                                float_control_cross_mask=int(float_mask[prefix - 1]),
                                bounds={c: [str(lo), str(hi)] for c, (lo, hi) in zip(CONTROLS, bounds)}))
        final_bounds = bounds
    floor, _ = contexts(precision)
    margin = (str(floor.subtract(threshold, largest_blocking_upper))
              if largest_blocking_upper is not None and blocked_required == required_before else None)
    summary = dict(variant=variant, precision=precision, threshold=str(threshold),
                   first_certified_joint_crossing=first_true, first_possible_joint_crossing=first_possible,
                   original_first=reported_first, replay_first=replay_first,
                   certifies_original=bool(certifies_reported_first(statuses, reported_first)),
                   certifies_replay=bool(certifies_reported_first(statuses, replay_first)),
                   ambiguous_prefixes=ambiguous, resolved_float_differences=resolved_float_differences,
                   required_non_crossing_prefixes=required_before,
                   certified_required_non_crossing_prefixes=blocked_required,
                   minimum_certified_blocking_margin=margin, blocking_margin_prefix=blocking_prefix,
                   critical_or_ambiguous_or_different_prefixes=records,
                   final_bounds={c: [str(lo), str(hi)] for c, (lo, hi) in zip(CONTROLS, final_bounds)})
    return summary, statuses, blockers


def float_evidence(gain):
    """Diagnostic reproduction of the frozen floating-point calculation, without fitting."""
    evidence = []
    for c in range(4):
        logs = np.cumsum(np.log1p(gain[:, c, None] * np.asarray((0.25, 0.5, 0.9))[None, :]), axis=0)
        maximum = logs.max(axis=1)
        evidence.append(maximum + np.log(np.exp(logs - maximum[:, None]).mean(axis=1)))
    return np.column_stack(evidence).astype("<f8")


def verify_candidate(directory, record, reference_decision, output):
    path = directory / record["file"]
    require(path.parent == directory and path.suffix == ".npz", "unsafe witness filename")
    require(sha256(path) == record["sha256"], "witness NPZ identity")
    require(record["controls"] == list(CONTROLS) and record["loss_methods"] == list(METHODS),
            "witness semantic column identities")
    with np.load(path, allow_pickle=False) as payload:
        require(set(payload.files) == {"gain", "normalized_loss", "declared_cost", "gain_bound",
                "alpha", "truth_pair", "binary_control_cross_mask"}, "witness field set")
        gain, loss = payload["gain"], payload["normalized_loss"]
        cost, bound, alpha = payload["declared_cost"], float(payload["gain_bound"]), float(payload["alpha"])
        mask, pair = payload["binary_control_cross_mask"], payload["truth_pair"]
        require(gain.shape == (8192, 4) and loss.shape == (8192, 5), "witness gain/loss dimensions")
        require(cost.shape == (5,) and mask.shape == (8192,) and pair.shape == (8192, 2), "witness dimensions")
        require(gain.dtype == np.dtype("<f8") and loss.dtype == np.dtype("<f8"), "binary64 storage required")
        require(mask.dtype == np.dtype("u1") and pair.dtype == np.dtype("u1") and np.all(mask <= 15),
                "witness truth and control-mask representation")
        require(np.isfinite(loss).all() and ((loss >= 0) & (loss <= 1)).all(), "strict finite loss bound")
        require(np.isfinite(cost).all() and np.isfinite(bound) and bound > 0, "finite declared cost and bound")
        require(alpha.hex() == float(record["decision"]["alpha"]).hex()
                and bound.hex() == float(record["decision"]["bound"]).hex(), "decision scalar bindings")
        require(alpha == 0.05 / 48 and math.log(1 / alpha).hex() == record["float_log_threshold_hex"],
                "unchanged alpha and original floating threshold")
        require(((pair >= 0) & (pair < 4)).all(), "component truth range")
        require(array_sha256(gain) == record["gain_sha256"] and
                array_sha256(loss) == record["normalized_loss_sha256"], "witness array identities")
        reconstructed = (loss[:, 1:] - loss[:, 0, None] + cost[None, 1:] - cost[0]) / bound
        same_gain = np.all(reconstructed.view("<u8") == gain.view("<u8"))
        evidence = float_evidence(gain)
        evidence_same = array_sha256(evidence) == record["binary_log_evidence_sha256"]
        gain_mean_differences = differences(record["decision"]["mean_normalized_gains"],
            {c: float(np.array(gain[:, i], copy=True).mean()) for i, c in enumerate(CONTROLS)})
        reconstructed_mask = np.zeros(8192, dtype="u1")
        for i in range(4):
            reconstructed_mask |= ((evidence[:, i] >= math.log(1 / alpha)).astype("u1") << i)
        mask_differences = (np.flatnonzero(reconstructed_mask != mask) + 1).tolist()
        summaries, classifications = {}, {}
        for variant in VARIANTS:
            summary, statuses, blockers = audit_variant(
                gain, variant, reference_decision["first_all_crossing"],
                record["decision"]["first_all_crossing"], mask)
            summaries[variant] = summary
            classifications[variant] = statuses
            classifications[variant + "_blocking_control"] = blockers
        classifications["observed_float_control_mask"] = mask
        stem = f'{record["context"]}-{record["seed"]}'
        np.savez_compressed(output / (stem + ".prefixes.npz"), **classifications)
        variant_differences = []
        for left, right in zip(VARIANTS[:-1], VARIANTS[1:]):
            a, b = classifications[left], classifications[right]
            variant_differences.append(dict(left=left, right=right,
                differing_prefixes=(np.flatnonzero(a != b) + 1).tolist(),
                opposite_certified_prefixes=(np.flatnonzero(a * b == -1) + 1).tolist()))
        result = dict(seed=record["seed"], context=record["context"],
                      gain_reconstructed_bit_exact=bool(same_gain),
                      gain_reconstruction_mismatch_indices=np.argwhere(
                          reconstructed.view("<u8") != gain.view("<u8")).tolist(),
                      float_evidence_digest_matches=evidence_same, float_mask_different_prefixes=mask_differences,
                      observed_gain_mean_differences=gain_mean_differences,
                      variants=summaries, variant_classification_differences=variant_differences,
                      reference_decision_differences=differences(reference_decision, record["decision"]))
        result["all_checks_certified"] = bool(same_gain and evidence_same and not mask_differences
            and not gain_mean_differences
            and not result["reference_decision_differences"] and all(
                s["certifies_original"] and s["certifies_replay"] and not s["ambiguous_prefixes"]
                and not s["resolved_float_differences"] for s in summaries.values()))
        write_json(output / (stem + ".json"), result)
        return result


def verify_all(witness_index, reference_path, output):
    witness_index, reference_path, output = Path(witness_index), Path(reference_path), Path(output)
    require(not output.exists(), "refusing to overwrite interval output")
    require(sha256(reference_path) == REFERENCE_SHA256, "reference identity")
    index = json.loads(witness_index.read_text())
    require(index["source_sha256"] == SOURCE_SHA256 and index["reference_sha256"] == REFERENCE_SHA256,
            "witness provenance pins")
    output.mkdir(parents=True)
    reference = json.loads(reference_path.read_text())
    decisions = {(d["seed"], d["context"]): d["decision"] for d in reference["details"]}
    started, results, failures = time.monotonic(), [], []
    for record in index["candidates"]:
        try:
            results.append(verify_candidate(witness_index.parent, record,
                           decisions[record["seed"], record["context"]], output))
        except BaseException as error:
            failures.append(dict(seed=record["seed"], context=record["context"],
                                 error=repr(error), traceback=traceback.format_exc()))
    keys = [(r["seed"], r["context"]) for r in index["candidates"]]
    complete = index["complete"] and len(keys) == 48 and len(set(keys)) == 48 and set(keys) == set(decisions)
    floor, _ = contexts(PRECISION)
    summary = dict(schema="hepta.qualification-decimal-verification.v1", precision=PRECISION,
                   threshold="960", variants=list(VARIANTS), complete_48_candidate_grid=bool(complete),
                   verified_candidates=len(results), failures=failures,
                   all_checks_certified=bool(complete and not failures and all(r["all_checks_certified"] for r in results)),
                   stake_binary64_minus_rational=[str(floor.subtract(b, r))
                                                  for b, r in zip(BINARY_STAKES, RATIONAL_STAKES)],
                   candidate_outcomes=[dict(seed=r["seed"], context=r["context"],
                                            all_checks_certified=r["all_checks_certified"]) for r in results],
                   elapsed_seconds=time.monotonic() - started,
                   input_scope="exact dyadic observed gains; no physical-loss or historical-array certification",
                   new_alpha=0, adoption_changed=False)
    write_json(output / "INTERVAL_SUMMARY.json", summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--witness-index", required=True, type=Path)
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    summary = verify_all(args.witness_index, args.reference, args.output)
    print(json.dumps(summary, ensure_ascii=False))
    raise SystemExit(0 if summary["all_checks_certified"] else 1)
