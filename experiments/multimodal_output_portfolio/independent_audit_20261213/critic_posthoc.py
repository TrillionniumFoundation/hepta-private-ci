"""Posthoc frozen-critic diagnostics; never fit, select policies, or alter results."""

import argparse
import json
import os
from pathlib import Path
import time

import numpy as np

from export_v10_scenarios import sha


PREDICTORS = ("early", "late", "forecast_continuation")
METRICS = ("bias", "mae", "mse", "prediction_mean")
ETA = 1.5


def refine_targets(loss, first, last):
    """Exactly the paid-moment target used by pinned symmetry.target."""
    refine = np.flatnonzero(last > 0)
    if len(refine) != 12:
        raise ValueError("expected the twelve original refine paths")
    stop = []
    for path in refine:
        candidates = np.flatnonzero((first == first[path]) & (last == 0))
        if len(candidates) != 1 or first[path] == 0:
            raise ValueError("missing or nonunique same-first stop path")
        stop.append(int(candidates[0]))
    stop = np.asarray(stop)
    target = np.exp(ETA * loss[..., stop]) - np.exp(ETA * loss[..., refine])
    return refine, stop, target


def aggregate_cells(case_index, values):
    """Each model/pairing/actor is a cell; repeated records stay within it."""
    sums = np.zeros((10, 3, 27, *values.shape[1:]))
    counts = np.zeros((10, 3, 27), dtype=np.int64)
    indexes = tuple(case_index.T)
    if case_index.shape != (len(values), 3):
        raise ValueError("case-index shape mismatch")
    if ((case_index < 0).any() or (case_index[:, 0] >= 10).any()
            or (case_index[:, 1] >= 3).any() or (case_index[:, 2] >= 27).any()):
        raise ValueError("invalid anonymous grouping index")
    np.add.at(sums, indexes, values)
    np.add.at(counts, indexes, 1)
    if (counts == 0).any():
        raise ValueError("missing actor/model/pairing cell")
    divisor = counts.reshape(*counts.shape, *([1] * (values.ndim - 1)))
    return (sums / divisor).mean((0, 1)), counts


def bootstrap_weights():
    draw = np.random.default_rng(412513).integers(27, size=(9999, 27))
    return np.stack([np.bincount(row, minlength=27) for row in draw]) / 27.


def describe(actors, weights):
    bootstrap = (weights @ actors.reshape(27, -1)).reshape(9999, *actors.shape[1:])
    return actors.mean(0), np.quantile(bootstrap, [.025, .975], axis=0)


def scalar(mean, ci):
    return dict(estimate=float(mean), ci=np.asarray(ci).tolist())


def predictor_report(actors, weights):
    mean, ci = describe(actors, weights)
    report = {}
    for j, name in enumerate(PREDICTORS):
        report[name] = {metric: scalar(mean[j, k], ci[:, j, k]) for k, metric in enumerate(METRICS)}
        report[name]["rmse"] = scalar(np.sqrt(mean[j, 2]), np.sqrt(ci[:, j, 2]))
    return report


def run(args, receipt):
    exported = json.loads(args.export_receipt.read_text())
    audit = json.loads(args.audit_receipt.read_text())
    protocol = json.loads(args.protocol.read_text())
    protocol_hash = sha(args.protocol)
    assert protocol_hash == args.protocol.with_suffix(".sha256").read_text().split()[0]
    assert protocol["designation"] == "posthoc_diagnostic"
    assert exported["status"] == audit["status"] == "passed"
    cache_hash = sha(args.cache)
    assert cache_hash == exported["cache_sha256"] == audit["source_cache_sha256"]
    assert exported["protocol_sha256"] == audit["protocol_sha256"] == protocol["original_protocol_sha256"]
    with np.load(args.cache, allow_pickle=False) as archive:
        data = {name: archive[name] for name in ("case_index", "scoring_terminal_loss", "path_first",
                "path_last", "path_increment", "visible_early", "visible_forecast", "stage2_benefits",
                "source_commit", "subset", "protocol_sha256")}
    assert str(data["source_commit"]) == protocol["source_commit"]
    assert str(data["protocol_sha256"]) == protocol["original_protocol_sha256"]
    assert str(data["subset"]) in protocol["subsets"]
    for value in data.values():
        if value.dtype.kind in "fc" and not np.isfinite(value).all():
            raise ValueError("nonfinite numerical input")
    refine, stop, target = refine_targets(data["scoring_terminal_loss"], data["path_first"], data["path_last"])
    first, last = data["path_first"][refine], data["path_last"][refine]
    early = data["visible_early"][:, :, refine]
    late_block = data["stage2_benefits"][:, 3]
    late = late_block[:, :, first - 1, last]
    forecast = data["visible_forecast"].mean(2)
    continuation = forecast[:, :, refine] - forecast[:, :, stop]
    prediction = np.stack((early, late, continuation), axis=-1)
    if prediction.shape != (*target.shape, 3):
        raise ValueError("predictor/target alignment mismatch")
    error = prediction - target[..., None]
    sample = np.stack((error, np.abs(error), error ** 2, prediction), axis=-1).mean(1)
    actors, counts = aggregate_cells(data["case_index"], sample)
    actor_target, _ = aggregate_cells(data["case_index"], target.mean(1))
    actor_tower, _ = aggregate_cells(data["case_index"], (late - early).mean(1))
    np.testing.assert_allclose(actor_tower, actors[:, :, 1, 3] - actors[:, :, 0, 3], atol=1e-12, rtol=0.)
    weights = bootstrap_weights()
    overall = predictor_report(actors.mean(1), weights)
    tower_mean, tower_ci = describe(actor_tower, weights)
    target_mean, target_ci = describe(actor_target, weights)
    by_path = []
    for k, path in enumerate(refine):
        by_path.append(dict(path=int(path), stop_path=int(stop[k]), first=int(first[k]), last=int(last[k]),
                            target=scalar(target_mean[k], target_ci[:, k]),
                            predictors=predictor_report(actors[:, k], weights),
                            late_minus_early=scalar(tower_mean[k], tower_ci[:, k])))
    avg_tower, avg_tower_ci = describe(actor_tower.mean(1), weights)
    avg_target, avg_target_ci = describe(actor_target.mean(1), weights)
    original_gain = exported["replay"]["equal"]["first_gain"]
    robust_gain = audit["mean_pure_proxy_lower_gain"] / 2
    scales = dict(original_mean_first_choice_gain_per_request=original_gain,
                  robust_mean_lower_value_gain_per_request=robust_gain,
                  warning=protocol["scale_comparison"])
    scales["descriptive_MAE_ratios"] = {name: {
        "to_original_mean_first_choice_gain": overall[name]["mae"]["estimate"] / original_gain if original_gain > 0 else None,
        "to_robust_mean_lower_value_gain": overall[name]["mae"]["estimate"] / robust_gain if robust_gain > 0 else None}
        for name in PREDICTORS}
    destination = args.output / "actor_diagnostics.npz"
    np.savez_compressed(destination, actor_metrics=actors, actor_target=actor_target,
                        actor_late_minus_early=actor_tower, refine_paths=refine, stop_paths=stop,
                        counts=counts, metric_names=np.array(METRICS), predictor_names=np.array(PREDICTORS))
    receipt.update(status="passed", schema="frozen_v10_critic_posthoc_v1", designation="posthoc_diagnostic",
                   subset=str(data["subset"]), source_commit=str(data["source_commit"]),
                   source_cache_sha256=cache_hash, source_export_receipt_sha256=sha(args.export_receipt),
                   source_audit_receipt_sha256=sha(args.audit_receipt), protocol_sha256=protocol_hash,
                   original_protocol_sha256=protocol["original_protocol_sha256"], script_sha256=sha(__file__),
                   actor_count=27, model_count=10, pairing_count=3, refine_path_count=12,
                   overall_predictors=overall, overall_target=scalar(avg_target, avg_target_ci),
                   overall_late_minus_early=scalar(avg_tower, avg_tower_ci), by_path=by_path,
                   scale_comparison=scales, target_definition=protocol["target"],
                   cost_alignment=protocol["cost_alignment"], aggregation=protocol["aggregation"],
                   tower_scope=protocol["tower_check"], limitations=protocol["limitations"],
                   actor_artifact_sha256=sha(destination), actor_artifact_bytes=destination.stat().st_size)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cache", "export-receipt", "audit-receipt", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--protocol", type=Path, default=Path(__file__).parent / "V10_CRITIC_POSTHOC_PROTOCOL.json")
    args = parser.parse_args()
    os.umask(0o077)
    args.output.mkdir(parents=True, exist_ok=False)
    receipt = dict(status="running", designation="posthoc_diagnostic", numpy_version=np.__version__)
    wall, cpu = time.perf_counter(), time.process_time()
    try:
        run(args, receipt)
    except Exception as exc:
        receipt.update(status="failed", failure_type=type(exc).__name__, failure=str(exc))
        (args.output / "actor_diagnostics.npz").unlink(missing_ok=True)
        raise
    finally:
        receipt.update(wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu)
        (args.output / "summary.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
