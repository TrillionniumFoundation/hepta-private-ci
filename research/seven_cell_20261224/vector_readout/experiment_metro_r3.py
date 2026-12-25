"""Prospectively frozen development comparison; never an unseen-project claim."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
from hashlib import sha256
from html.parser import HTMLParser
from itertools import product
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback
from urllib.parse import urljoin, urlparse
import urllib.request

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np

from adapter import Q
from metro_analysis import FACTORS, condition, final_report, forward_benchmark, iso_week, measures, native_forward, weighted_ridge
from metro_state import fit_statistics, load_archive, windows
from metro_streaming import baseline_streaming_benchmark, replay, streaming_benchmark, verify_recovery
from signed_adapter import SignedReadout

PAGE = "https://archive.ics.uci.edu/dataset/492/metro+interstate+traffic+volume"
R2_SHA = "05f6f1604e8f76407c5197a7a41c88c2723318fe493c9ea3084bbb147732737c"
BASELINES = ("persistence", "previous_day", "previous_week", "fit_mean")
_ARTIFACT_IO_SECONDS = 0.0


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    global _ARTIFACT_IO_SECONDS
    started = time.perf_counter()
    def scalar(item):
        if isinstance(item, np.ndarray):
            return item.tolist()
        if isinstance(item, np.generic):
            return item.item()
        raise TypeError(type(item).__name__)
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False, default=scalar) + "\n")
    _ARTIFACT_IO_SECONDS += time.perf_counter() - started


def save_npz(path, **arrays):
    global _ARTIFACT_IO_SECONDS
    started = time.perf_counter()
    np.savez_compressed(path, **arrays)
    _ARTIFACT_IO_SECONDS += time.perf_counter() - started


def artifact_digest(path):
    global _ARTIFACT_IO_SECONDS
    started = time.perf_counter()
    value = digest(path)
    _ARTIFACT_IO_SECONDS += time.perf_counter() - started
    return value


def download(archive):
    class Links(HTMLParser):
        def __init__(self):
            super().__init__()
            self.urls = []
        def handle_starttag(self, tag, attrs):
            if tag == "a":
                href = dict(attrs).get("href", "")
                url = urljoin(PAGE, href)
                parsed = urlparse(url)
                if (parsed.scheme == "https" and parsed.hostname == "archive.ics.uci.edu"
                        and parsed.path.startswith("/static/public/492/") and parsed.path.endswith(".zip")):
                    self.urls.append(url)
    started = datetime.now(timezone.utc).isoformat()
    with urllib.request.urlopen(PAGE, timeout=60) as response:
        metadata = response.read()
    links = Links()
    links.feed(metadata.decode("utf-8"))
    urls = sorted(set(links.urls))
    if len(urls) != 1:
        raise ValueError("official metadata did not expose exactly one UCI 492 Download archive")
    with urllib.request.urlopen(urls[0], timeout=60) as response:
        payload = response.read(16 * 1024 * 1024 + 1)
    if len(payload) > 16 * 1024 * 1024:
        raise ValueError("unexpected archive extent")
    archive.parent.mkdir(parents=True, exist_ok=True)
    with archive.open("xb") as output:
        output.write(payload)
    return {"metadata_url": PAGE, "metadata_sha256": sha256(metadata).hexdigest(),
            "download_url": urls[0], "started_utc": started,
            "completed_utc": datetime.now(timezone.utc).isoformat(), "archive_bytes": len(payload),
            "archive_sha256": sha256(payload).hexdigest(), "source_kind": "public_prospective_development"}


def restore_units(scores, floating, center, scale):
    actual = center[:, None] + scale[:, None] * (scores / Q)
    reference = center[:, None] + scale[:, None] * floating
    worst = Fraction(0)
    for i, row in enumerate(scores):
        anchor, factor = Fraction(float(center[i])), Fraction(float(scale[i]))
        for h, score in enumerate(row):
            exact = anchor + factor * Fraction(int(score), Q)
            worst = max(worst, abs(Fraction(float(actual[i, h])) - exact))
    return actual, reference, {"max_host_float64_inverse_roundoff": float(worst),
                               "max_native_vs_float_source_unit_error": float(np.max(np.abs(actual - reference)))}


def run(args):
    global _ARTIFACT_IO_SECONDS
    root = Path(__file__).resolve().parent
    if digest(args.source_manifest) != args.expected_manifest_sha256:
        raise ValueError("source manifest identity mismatch")
    manifest = json.loads(Path(args.source_manifest).read_text())
    for name, expected in manifest["files"].items():
        if digest(root / name) != expected:
            raise ValueError(f"frozen source changed: {name}")
    if digest(root / "NEXT_PRED_PROTOCOL_ZH.md") != R2_SHA:
        raise ValueError("R2 was modified instead of preserving its original bytes")
    receipt = json.loads(Path(args.build_receipt).read_text())
    if receipt["source_sha256"] != digest(root / "readout_signed.hepta"):
        raise ValueError("native build does not match the frozen signed HIA source")
    reader = SignedReadout(args.native, expected_sha256=receipt["image_sha256"])
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    _ARTIFACT_IO_SECONDS = 0.0
    progress = {"release_commit": args.release_commit, "source_manifest_sha256": digest(args.source_manifest),
                "source_files": manifest["files"], "build": receipt, "python": platform.python_version(),
                "numpy": np.__version__, "machine": platform.machine(), "synthetic_fixture": args.synthetic_fixture,
                "thread_environment": {k: os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")},
                "fit_started": False, "selection_scored": False, "final_scored": False,
                "independent_project_unseen_confirmation": False}
    save(out / "run_started.json", progress)
    timings = {}
    try:
        tick = time.perf_counter()
        archive = Path(args.archive)
        if args.synthetic_fixture:
            source = {"source_kind": "synthetic_contract_check", "archive_sha256": digest(archive)}
        else:
            if archive.exists():
                raise ValueError("first-access run refuses a pre-existing archive")
            source = download(archive)
        timings["download_seconds"] = time.perf_counter() - tick
        save(out / "source_access.json", source)
        tick = time.perf_counter()
        rows, clock, canonical = load_archive(archive)
        timings["parse_canonicalize_seconds"] = time.perf_counter() - tick
        save(out / "canonicalization.json", canonical)
        save_npz(out / "canonical.npz", rows=rows, clock=clock)
        n = len(rows)
        b1, b2 = int(.4 * n), int(.6 * n)
        bounds = {"fit": (0, b1), "selection": (b1 + 174, b2), "final": (b2 + 174, n)}
        ends = {name: windows(clock, *limits) for name, limits in bounds.items()}
        weeks = sorted({iso_week(clock[t]) for t in ends["final"]})
        counts = {name: len(value) for name, value in ends.items()}
        eligible = counts["fit"] >= 512 and counts["selection"] >= 256 and counts["final"] >= 512 and len(weeks) >= 12
        save(out / "qualification.json", {"bounds": bounds, "endpoint_counts": counts,
                                           "final_iso_weeks": weeks, "eligible": eligible,
                                           "qualification_uses_clocks_and_completeness_only": True})
        save_npz(out / "indices.npz", **ends)
        if not eligible:
            timings["parent_result_write_compress_hash_seconds_before_run_summary"] = _ARTIFACT_IO_SECONDS
            save(out / "run.json", {**progress, "outcome": "data_eligibility_failed", "counts": counts,
                                     "timings": timings, "total_seconds": time.perf_counter() - started})
            return 3
        return scientific_run(rows, clock, bounds, ends, args, out, reader, progress, timings, started)
    except Exception as error:
        save(out / "failure.json", {**progress, "error_type": type(error).__name__, "error": str(error),
                                     "final_marker_exists": (out / "FINAL_SCORE_ONCE.json").exists(), "timings": timings})
        (out / "failure_traceback.txt").write_text(traceback.format_exc())
        raise


def scientific_run(rows, clock, bounds, ends, args, out, reader, progress, timings, started):
    global _ARTIFACT_IO_SECONDS
    stats = fit_statistics(rows[:bounds["fit"][1]])
    target_fit = np.column_stack([rows[ends["fit"] + h, 4] for h in (1, 6)])
    variance = target_fit.var(axis=0)
    if np.any(variance <= 0):
        raise ValueError("fit target variance must be positive for both horizons")
    low, high, mean = target_fit.min(0), target_fit.max(0), target_fit.mean(0)
    checkpoint = int(ends["selection"][len(ends["selection"]) // 2])
    matrices, input_checks, prefix_checks = {}, {}, {}
    tick = time.perf_counter()
    for S, N in product(range(2), repeat=2):
        key = f"s{S}_n{N}"
        matrices[key] = {name: replay(rows, clock, limits, ends[name], S, N, stats,
                                      checkpoint=checkpoint if name == "selection" else None)
                         for name, limits in bounds.items()}
        input_checks[key] = {name: value["diagnostics"] for name, value in matrices[key].items()}
        changed = rows.copy()
        changed[checkpoint + 1:bounds["selection"][1]] += 1_000_000
        altered = replay(changed, clock, bounds["selection"], ends["selection"], S, N, stats)
        prefix = ends["selection"] <= checkpoint
        equal = all(np.array_equal(altered[field][prefix], matrices[key]["selection"][field][prefix])
                    for field in ("features", "anchor", "scale", "raw_y"))
        if not equal:
            raise AssertionError("changing only the future changed a causal prefix")
        prefix_checks[key] = {"checkpoint": checkpoint, "prefix_endpoints": int(np.sum(prefix)),
                              "future_inputs_changed": True, "same_preupdate_features_anchor_scale_and_raw_y": True}
        matrices[key]["altered_prefix_features"] = altered["features"][prefix].copy()
    timings["all_shared_feature_replay_and_prefix_checks_seconds"] = time.perf_counter() - tick
    fits, native_scores, predictions, float_predictions, numerical = {}, {}, {}, {}, {}
    for name, endpoint in ends.items():
        predictions[name] = {"persistence": np.repeat(rows[endpoint, 4, None], 2, axis=1),
                             "previous_day": np.column_stack([rows[endpoint + h - 24, 4] for h in (1, 6)]),
                             "previous_week": np.column_stack([rows[endpoint + h - 168, 4] for h in (1, 6)]),
                             "fit_mean": np.tile(mean, (len(endpoint), 1))}
        float_predictions[name] = {}
    tick = time.perf_counter()
    progress["fit_started"] = True
    for S, N, P in product(range(2), repeat=3):
        key, arm = f"s{S}_n{N}", f"s{S}_n{N}_p{P}"
        fit = matrices[key]["fit"]
        center = fit["raw_y"] if P else fit["anchor"]
        progress["fitting_arm"] = arm
        progress["completed_fits"] = list(fits)
        weights, condition_numbers = weighted_ridge(fit["features"], center, fit["scale"], target_fit, variance)
        translated = weights.copy()
        translated[:, stats["traffic_pos"]] += 4
        fits[arm] = {"weights": weights.tolist(), "weights_q24": np.rint(weights * Q).astype(np.int64).tolist(),
                     "gram_condition_numbers": condition_numbers, "max_abs_coefficient": float(np.max(np.abs(weights))),
                     "residual_to_absolute_box_legal_if_no_input_clip": bool(np.all(np.abs(translated) <= 8)) if P else None}
    timings["all_eight_weighted_fits_seconds"] = time.perf_counter() - tick
    progress["completed_fits"] = list(fits)
    progress.pop("fitting_arm", None)
    save(out / "fit.json", {"statistics": stats, "fit_target_variance": variance, "fit_target_min": low,
                            "fit_target_max": high, "fit_target_mean": mean, "models": fits})
    tick = time.perf_counter()
    for S, N, P in product(range(2), repeat=3):
        key, arm = f"s{S}_n{N}", f"s{S}_n{N}_p{P}"
        weights = np.array(fits[arm]["weights"])
        native_scores[arm], numerical[arm] = {}, {}
        for part in bounds:
            data = matrices[key][part]
            center = data["raw_y"] if P else data["anchor"]
            scores, floating, checks = native_forward(reader, weights, data["features"])
            raw, float_raw, inverse = restore_units(scores, floating, center, data["scale"])
            allowed = data["scale"][:, None] * (checks["one_quantization_bound"] + 1e-12)
            allowed = allowed + inverse["max_host_float64_inverse_roundoff"] + 64 * np.finfo(float).eps * (np.abs(raw) + np.abs(float_raw) + 1)
            if np.any(np.abs(raw - float_raw) > allowed):
                raise AssertionError("source-unit inverse exceeds its mapped numerical bound")
            native_scores[arm][part] = scores
            numerical[arm][part] = {**checks, **inverse,
                "mapped_bound_with_host_roundoff_pass": True,
                "max_source_unit_one_quantization_bound": float(np.max(data["scale"]) * checks["one_quantization_bound"]),
                "raw_current_bypass_clipped_count": int(np.sum(np.abs(data["raw_y"] - data["anchor"]) > 4 * data["scale"])),
                "raw_current_bypass_discarded_amplitude_max": float(np.max(np.abs(data["raw_y"] - data["anchor"] -
                    4 * data["scale"] * data["features"][:, stats["traffic_pos"]])))}
            if part == "selection":
                altered_scores, _, altered_checks = native_forward(reader, weights, matrices[key]["altered_prefix_features"])
                if not np.array_equal(altered_scores, scores[:len(altered_scores)]):
                    raise AssertionError("future mutation changed the frozen model's native prefix")
                prefix_checks[key][f"p{P}_native_prefix"] = {**altered_checks, "same_frozen_model_scores": True}
            for C in range(2):
                label = condition((S, N, P, C))
                predictions[part][label] = np.clip(raw, low, high) if C else raw
                float_predictions[part][label] = np.clip(float_raw, low, high) if C else float_raw
    timings["all_native_oracles_and_inverse_checks_seconds"] = time.perf_counter() - tick
    selection_truth = np.column_stack([rows[ends["selection"] + h, 4] for h in (1, 6)])
    selection_scores = {name: measures(pred, selection_truth, variance)
                        for name, pred in predictions["selection"].items()}
    candidate_names = [condition(bits) for bits in FACTORS]
    candidate = min(candidate_names, key=lambda key: selection_scores[key]["normalized_mse"])
    baseline = min(BASELINES, key=lambda key: selection_scores[key]["normalized_mse"])
    adopted = min([*BASELINES, *candidate_names], key=lambda key: selection_scores[key]["normalized_mse"])
    selection = {"candidate": candidate, "baseline": baseline, "adopted": adopted, "scores": selection_scores,
                 "tie_order": [*BASELINES, *candidate_names]}
    progress["selection_scored"] = True
    save(out / "selection.json", selection)
    recovery, costs = {}, {}
    tick = time.perf_counter()
    for S, N in product(range(2), repeat=2):
        key = f"s{S}_n{N}"
        data = matrices[key]["selection"]
        arms = [f"{key}_p{P}" for P in range(2)]
        recovery[key] = verify_recovery(out / f"recovery_{key}", rows, clock, bounds["selection"], ends["selection"],
            checkpoint, data["snapshot"], [np.array(fits[a]["weights"]) for a in arms], reader,
            np.rint(data["features"] * Q).astype(np.int64), native_scores[arms[0]]["selection"], native_scores[arms[1]]["selection"])
        for P, arm in enumerate(arms):
            weights = np.array(fits[arm]["weights"])
            costs[arm] = {"forward": forward_benchmark(reader, weights, data["features"]),
                          "complete_stream": streaming_benchmark(rows, clock, bounds["selection"], ends["selection"],
                              S, N, P, stats, weights, reader, low, high, native_scores[arm]["selection"],
                              predictions["selection"][condition((S, N, P, 0))])}
    timings["all_recovery_and_cost_checks_seconds"] = time.perf_counter() - tick
    tick = time.perf_counter()
    costs["selected_baseline"] = baseline_streaming_benchmark(rows, clock, bounds["selection"], ends["selection"],
        baseline, mean, predictions["selection"][baseline])
    timings["selected_baseline_cost_checks_seconds"] = time.perf_counter() - tick
    save(out / "checks.json", {"inputs": input_checks, "prefix": prefix_checks, "recovery": recovery, "numeric": numerical})
    save(out / "costs.json", costs)
    tick = time.perf_counter()
    payload = {f"{part}__{name}": pred for part, group in predictions.items() for name, pred in group.items()}
    payload.update({f"float__{part}__{name}": pred for part, group in float_predictions.items() for name, pred in group.items()})
    save_npz(out / "predictions.npz", **payload)
    protected = ["fit.json", "selection.json", "indices.npz", "predictions.npz", "checks.json", "costs.json"]
    freeze = {name: artifact_digest(out / name) for name in protected}
    save(out / "predictions_frozen.json", freeze)
    timings["prediction_artifact_write_and_hash_seconds"] = time.perf_counter() - tick
    marker_started = time.perf_counter()
    with (out / "FINAL_SCORE_ONCE.json").open("x") as marker:
        json.dump({"frozen_files": freeze, "started_utc": datetime.now(timezone.utc).isoformat()}, marker, sort_keys=True)
    _ARTIFACT_IO_SECONDS += time.perf_counter() - marker_started
    progress["final_scoring_started"] = True
    truth = np.column_stack([rows[ends["final"] + h, 4] for h in (1, 6)])
    progress["final_target_array_constructed"] = True
    tick = time.perf_counter()
    report = final_report(predictions["final"], truth, variance, low, high, clock[ends["final"]], candidate, baseline)
    report["float64_same_models"] = {name: measures(pred, truth, variance) for name, pred in float_predictions["final"].items()}
    report["actual_adoption"] = {"name": adopted, "scores": report["scores"][adopted],
        "delta_nmse_against_selected_baseline": report["scores"][adopted]["normalized_mse"] - report["scores"][baseline]["normalized_mse"],
        "learned_candidate_adopted": adopted not in BASELINES,
        "observed_nmse_reduction_from_new_head": 0.0 if adopted in BASELINES else
            report["scores"][baseline]["normalized_mse"] - report["scores"][adopted]["normalized_mse"]}
    progress["final_scored"] = True
    timings["final_scoring_seconds"] = time.perf_counter() - tick
    save(out / "final.json", report)
    final_digest = artifact_digest(out / "final.json")
    timings["parent_result_write_compress_hash_seconds_before_run_summary"] = _ARTIFACT_IO_SECONDS
    save(out / "run.json", {**progress, "outcome": "completed", "selection": {k: selection[k] for k in ("candidate", "baseline", "adopted")},
                            "counts": {name: len(value) for name, value in ends.items()}, "timings": timings,
                            "native_calls_parent": reader.calls, "total_seconds": time.perf_counter() - started,
                            "frozen_files": freeze, "final_sha256": final_digest,
                            "io_timing_scope": "non-recovery parent result writes/compression/hashes before this summary; raw download in download time; recovery staging and parent/child I/O in combined recovery/cost time"})
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for argument in ("source-manifest", "expected-manifest-sha256", "release-commit", "native", "build-receipt", "archive", "output"):
        parser.add_argument("--" + argument, required=True)
    parser.add_argument("--synthetic-fixture", action="store_true")
    sys.exit(run(parser.parse_args()))
