"""Causal feature replay, complete streaming costs, and fresh-process recovery."""
import argparse
from collections import deque
from hashlib import sha256
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time

import numpy as np

from adapter import Q
from metro_state import FeatureStream
from signed_adapter import SignedReadout


def state(S, N, stats):
    return FeatureStream(S, N, stats["keep"], stats["m0"], stats["s0"])


def encoded(snapshot):
    return json.dumps(snapshot, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def replay(rows, clock, bounds, endpoints, S, N, stats, checkpoint=None):
    stream = state(S, N, stats)
    wanted = set(map(int, endpoints))
    features, anchor, scale, raw_y = [], [], [], []
    width = len(stats["keep"])
    history_low, history_high = np.zeros(width, dtype=np.int64), np.zeros(width, dtype=np.int64)
    current_low, current_high = history_low.copy(), history_high.copy()
    snapshot = None
    started = time.perf_counter()
    for t in range(*bounds):
        observed = stream.step(rows[t], int(clock[t]), emit=t in wanted)
        if t in wanted:
            if observed["features"] is None:
                raise AssertionError("a qualified endpoint has not warmed its state")
            features.append(observed["features"])
            anchor.append(observed["anchor"])
            scale.append(observed["scale"])
            raw_y.append(observed["raw_y"])
            current_low += np.array(observed["current_clip_low"], dtype=np.int64)
            current_high += np.array(observed["current_clip_high"], dtype=np.int64)
            history_low += np.array(observed["clip_low"], dtype=np.int64)
            history_high += np.array(observed["clip_high"], dtype=np.int64)
        if t == checkpoint:
            snapshot = stream.snapshot()
    if len(features) != len(endpoints):
        raise AssertionError("causal replay endpoint count changed")
    return {"features": np.array(features), "anchor": np.array(anchor),
            "scale": np.array(scale), "raw_y": np.array(raw_y), "snapshot": snapshot,
            "diagnostics": {"raw_rows": bounds[1] - bounds[0], "endpoints": len(endpoints),
                            "history_clip_low_per_channel": history_low.tolist(),
                            "history_clip_high_per_channel": history_high.tolist(),
                            "current_clip_low_at_endpoints": current_low.tolist(),
                            "current_clip_high_at_endpoints": current_high.tolist(),
                            "feature_replay_seconds": time.perf_counter() - started,
                            "final_snapshot_bytes": len(encoded(stream.snapshot())),
                            "checkpoint_snapshot_bytes": None if snapshot is None else len(encoded(snapshot))}}


def stream_model(rows, clock, bounds, endpoints, S, N, P, stats, weights, reader, low, high,
                 backend="native_batch"):
    started_all = time.perf_counter_ns()
    stream = state(S, N, stats)
    initial = encoded(stream.snapshot())
    wanted = set(map(int, endpoints))
    wl = np.rint(weights * Q).astype(np.int64).tolist()
    wf = np.array(wl, dtype=np.float64) / Q
    predictions, integer_scores = [], []
    abi_ns, restore_ns, mem_ns = 0, 0, 0
    before = reader.calls

    def predict(observed):
        nonlocal abi_ns, restore_ns
        started = time.perf_counter_ns()
        inputs = np.rint(observed["features"] * Q).astype(np.int64).tolist()
        if backend == "native_batch":
            score = reader.scores(wl, [inputs])[0]
            normalized = np.array(score) / Q
        elif backend == "native_scalar":
            score = [reader.scores([head], [inputs])[0][0] for head in wl]
            normalized = np.array(score) / Q
        elif backend == "numpy_float64":
            score = (np.array(inputs, dtype=np.float64) / Q) @ wf[:, :-1].T + wf[:, -1]
            normalized = score
        else:
            raise ValueError("unknown complete-stream forward backend")
        abi_ns += time.perf_counter_ns() - started
        started = time.perf_counter_ns()
        center = observed["raw_y"] if P else observed["anchor"]
        raw = center + observed["scale"] * normalized
        clipped = np.clip(raw, low, high)
        restore_ns += time.perf_counter_ns() - started
        return score, raw, clipped

    initialization_ns = time.perf_counter_ns() - started_all
    for t in range(*bounds):
        callback_before = abi_ns + restore_ns
        started = time.perf_counter_ns()
        observed = stream.step(rows[t], int(clock[t]), emit=t in wanted, on_emit=predict)
        mem_ns += time.perf_counter_ns() - started - (abi_ns + restore_ns - callback_before)
        if t in wanted:
            score, raw, clipped = observed["prediction"]
            integer_scores.append(score)
            predictions.append([raw, clipped])
    total = time.perf_counter_ns() - started_all
    score_dtype = np.float64 if backend == "numpy_float64" else np.int64
    return np.array(integer_scores, dtype=score_dtype), np.array(predictions), {
        "forward_backend": backend,
        "raw_rows_including_non_endpoints": bounds[1] - bounds[0], "endpoints": len(endpoints),
        "initial_snapshot_sha256": sha256(initial).hexdigest(), "initial_snapshot_bytes": len(initial),
        "mem_feature_state_ns": mem_ns, "quantize_marshal_forward_decode_ns": abi_ns,
        "physical_restore_and_paired_clip_ns": restore_ns, "complete_stream_ns": total,
        "initialization_ns": initialization_ns,
        "loop_bookkeeping_ns": total - mem_ns - abi_ns - restore_ns - initialization_ns,
        "native_calls": reader.calls - before, "final_snapshot_bytes": len(encoded(stream.snapshot()))}


def streaming_benchmark(rows, clock, bounds, endpoints, S, N, P, stats, weights, reader, low, high,
                        expected_scores, expected_raw):
    args = (rows, clock, bounds, endpoints, S, N, P, stats, weights, reader, low, high)
    paths = {}
    fields = ("mem_feature_state_ns", "quantize_marshal_forward_decode_ns", "physical_restore_and_paired_clip_ns",
              "complete_stream_ns", "initialization_ns", "loop_bookkeeping_ns")
    for backend in ("native_batch", "native_scalar", "numpy_float64"):
        scores, predictions, check = stream_model(*args, backend=backend)
        if backend == "numpy_float64":
            # The float path keeps exact quantized inputs/weights but omits the
            # final Q24 rounding. It is not expected to be bitwise equal.
            error = float(np.max(np.abs(scores - expected_scores / Q)))
            if error > .5 / Q + 1e-12:
                raise AssertionError("complete float stream disagrees with the quantized native reference")
            check["float_vs_native_max_normalized_score_error"] = error
        elif not np.array_equal(scores, expected_scores) or not np.array_equal(predictions[:, 0], expected_raw):
            raise AssertionError("complete streaming output differs from the frozen batch prediction")
        _, _, warmup = stream_model(*args, backend=backend)
        samples = [stream_model(*args, backend=backend)[2] for _ in range(5)]
        if any(s["initial_snapshot_sha256"] != check["initial_snapshot_sha256"] for s in samples):
            raise AssertionError("streaming timing did not restart from the same initial snapshot")
        paths[backend] = {"correctness": check, "warmup": warmup, "samples": samples,
                          "median_ns": {key: statistics.median(s[key] for s in samples) for key in fields}}
    if len({value["correctness"]["initial_snapshot_sha256"] for value in paths.values()}) != 1:
        raise AssertionError("complete streaming backends used different initial snapshots")
    return {"scope": "entire selection segment including warmup and all non-prediction hours",
            "paths": paths,
            "matrix_cache_shared": False, "raw_rows": bounds[1] - bounds[0]}


def restore_child(request_path, native_path, image_sha, output_path):
    request = json.loads(Path(request_path).read_text())
    source = Path(request["continuation_npz"])
    if sha256(source.read_bytes()).hexdigest() != request["continuation_sha256"]:
        raise ValueError("continuation identity mismatch")
    data = np.load(source, allow_pickle=False)
    stream = FeatureStream.restore(request["snapshot"])
    reader = SignedReadout(native_path, expected_sha256=image_sha)
    weights = request["weights_q24"]
    features, scores0, scores1, ticks = [], [], [], []
    for row, tick, emit in zip(data["rows"], data["clock"], data["emit"]):
        def compute(observed):
            xq = np.rint(observed["features"] * Q).astype(np.int64).tolist()
            return xq, reader.scores(weights[0], [xq])[0], reader.scores(weights[1], [xq])[0]
        observed = stream.step(row, int(tick), emit=bool(emit), on_emit=compute)
        if emit:
            f, s0, s1 = observed["prediction"]
            features.append(f)
            scores0.append(s0)
            scores1.append(s1)
            ticks.append(tick)
    np.savez_compressed(output_path, features_q24=np.array(features, dtype=np.int64),
                        scores0=np.array(scores0, dtype=np.int64), scores1=np.array(scores1, dtype=np.int64),
                        ticks=np.array(ticks, dtype=np.int64))
    print(json.dumps({"native_calls": reader.calls, "endpoints": len(ticks),
                      "fresh_python_process": True, "output_sha256": sha256(Path(output_path).read_bytes()).hexdigest()}))


def verify_recovery(directory, rows, clock, bounds, endpoints, checkpoint, snapshot, weights, reader,
                    features_q24, scores0, scores1):
    directory.mkdir(exist_ok=False)
    continuation = directory / "continuation.npz"
    future_ends = endpoints[endpoints > checkpoint]
    selected = set(map(int, future_ends))
    np.savez_compressed(continuation, rows=rows[checkpoint + 1:bounds[1]], clock=clock[checkpoint + 1:bounds[1]],
                        emit=np.array([t in selected for t in range(checkpoint + 1, bounds[1])]))
    request = directory / "request.json"
    request.write_text(json.dumps({"snapshot": snapshot, "continuation_npz": str(continuation.resolve()),
                                   "continuation_sha256": sha256(continuation.read_bytes()).hexdigest(),
                                   "weights_q24": [np.rint(w * Q).astype(np.int64).tolist() for w in weights]},
                                  sort_keys=True, allow_nan=False))
    output = directory / "restored.npz"
    started = time.perf_counter()
    child = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--restore-request", str(request),
                            "--native", str(reader.path), "--image-sha256", reader.image_sha256, "--output", str(output)],
                           capture_output=True, text=True, timeout=120, check=False)
    (directory / "stdout.txt").write_text(child.stdout)
    (directory / "stderr.txt").write_text(child.stderr)
    if child.returncode:
        raise RuntimeError(f"fresh-process recovery failed: {child.returncode}")
    restored = np.load(output, allow_pickle=False)
    tail = endpoints > checkpoint
    expected = {"features_q24": features_q24[tail], "scores0": scores0[tail], "scores1": scores1[tail],
                "ticks": clock[future_ends]}
    if any(not np.array_equal(restored[k], v) for k, v in expected.items()):
        raise AssertionError("fresh-process recovery differs from the uninterrupted selection trajectory")
    return {"checkpoint_endpoint": int(checkpoint), "resumed_endpoints": len(future_ends),
            "same_quantized_features_and_native_scores": True, "child_exit_code": child.returncode,
            "child_seconds": time.perf_counter() - started, "child": json.loads(child.stdout),
            "request_sha256": sha256(request.read_bytes()).hexdigest(),
            "snapshot_bytes": len(encoded(snapshot)),
            "native_scores_include_both_prediction_centers": True}


def baseline_streaming_benchmark(rows, clock, bounds, endpoints, name, fit_mean, expected):
    capacity = {"persistence": 1, "previous_day": 24, "previous_week": 168, "fit_mean": 0}[name]

    def measure():
        started = time.perf_counter_ns()
        wanted = set(map(int, endpoints))
        history = deque(maxlen=capacity)
        previous, count, predictions = None, 0, []
        for t in range(*bounds):
            stamp = int(clock[t])
            if previous is not None and stamp - previous != 3600:
                history.clear()
                count = 0
            if capacity:
                history.append(float(rows[t, 4]))
            previous, count = stamp, count + 1
            if t in wanted:
                if count < 168:
                    raise AssertionError("common endpoint unexpectedly lacks continuous warmup")
                if name == "persistence":
                    prediction = [history[-1], history[-1]]
                elif name == "fit_mean":
                    prediction = fit_mean.tolist()
                else:
                    lag = 24 if name == "previous_day" else 168
                    prediction = [history[-(lag - h + 1)] for h in (1, 6)]
                predictions.append(prediction)
        elapsed = time.perf_counter_ns() - started
        snapshot = {"last_clock": previous, "count": count, "history": list(history),
                    "baseline": name, "fit_mean": fit_mean.tolist() if name == "fit_mean" else None}
        return np.array(predictions), {"complete_stream_ns": elapsed, "history_capacity_rows": capacity,
                                      "state_snapshot_bytes": len(encoded(snapshot)), "native_calls": 0}

    actual, correctness = measure()
    if not np.array_equal(actual, expected):
        raise AssertionError("selected baseline streaming trajectory differs from its frozen predictions")
    _, warmup = measure()
    samples = [measure()[1] for _ in range(5)]
    return {"name": name, "scope": "selected baseline, same complete selection clock and common endpoints",
            "raw_hours": bounds[1] - bounds[0], "raw_traffic_reads": 0 if not capacity else bounds[1] - bounds[0],
            "weather_reads": 0, "correctness": correctness, "warmup": warmup, "samples": samples,
            "median_complete_stream_ns": statistics.median(s["complete_stream_ns"] for s in samples)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--restore-request", required=True)
    parser.add_argument("--native", required=True)
    parser.add_argument("--image-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    restore_child(args.restore_request, args.native, args.image_sha256, args.output)
