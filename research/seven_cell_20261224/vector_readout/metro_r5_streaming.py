"""R5 causal replay and complete, uncached A/B/weekly-baseline cost paths."""
from collections import deque
from hashlib import sha256
import json
import statistics
import time

import numpy as np

from adapter import Q
from metro_r5_state import new_state


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def replay(rows, clock, bounds, endpoints, arm, stats, checkpoint=None):
    started = time.perf_counter()
    stream, wanted = new_state(arm, stats), set(map(int, endpoints))
    fields = {name: [] for name in ("features", "anchor", "scale", "raw_y")}
    clips = {name: np.zeros(len(stats["keep"]), dtype=np.int64)
             for name in ("history_low", "history_high", "current_low", "current_high")}
    lag_low, lag_high, snapshot = np.zeros(2, dtype=np.int64), np.zeros(2, dtype=np.int64), None
    for t in range(*bounds):
        out = stream.step(rows[t], int(clock[t]), emit=t in wanted)
        if t in wanted:
            if out["features"] is None:
                raise AssertionError("qualified R5 endpoint lacks common warmup")
            for name in fields:
                fields[name].append(out[name])
            for key, source in (("history_low", "clip_low"), ("history_high", "clip_high"),
                                ("current_low", "current_clip_low"), ("current_high", "current_clip_high")):
                clips[key] += np.array(out[source], dtype=np.int64)
            if arm == "B":
                lag_low += out["retrieval_clip_low"]
                lag_high += out["retrieval_clip_high"]
        if t == checkpoint:
            snapshot = stream.snapshot()
    if len(fields["features"]) != len(endpoints):
        raise AssertionError("R5 replay changed endpoint count")
    return {**{name: np.asarray(value, dtype=np.float64) for name, value in fields.items()},
            "snapshot": snapshot, "final_snapshot": stream.snapshot(),
            "diagnostics": {"arm": arm, "raw_rows": bounds[1] - bounds[0], "endpoints": len(endpoints),
                "feature_dimension": 6 * len(stats["keep"]),
                **{key: value.tolist() for key, value in clips.items()},
                "retrieval_low_per_head": lag_low.tolist() if arm == "B" else None,
                "retrieval_high_per_head": lag_high.tolist() if arm == "B" else None,
                "feature_replay_seconds": time.perf_counter() - started,
                "checkpoint_snapshot_bytes": None if snapshot is None else len(encoded(snapshot)),
                "final_snapshot_bytes": len(encoded(stream.snapshot()))}}


def stream_model(rows, clock, bounds, endpoints, arm, stats, weights, reader, backend):
    started_all = time.perf_counter_ns()
    stream, wanted = new_state(arm, stats), set(map(int, endpoints))
    initial = sha256(encoded(stream.snapshot())).hexdigest()
    wl = np.rint(weights * Q).astype(np.int64).tolist()
    wf = np.asarray(wl, dtype=np.float64) / Q
    scores, predictions = [], []
    mem_ns, abi_ns, restore_ns = 0, 0, 0
    before = reader.calls

    def predict(out):
        nonlocal abi_ns, restore_ns
        started = time.perf_counter_ns()
        inputs = np.rint(out["features"] * Q).astype(np.int64).tolist()
        if backend == "native_batch":
            score = reader.scores(wl, [inputs])[0]
            normalized = np.asarray(score) / Q
        elif backend == "native_scalar":
            score = [reader.scores([head], [inputs])[0][0] for head in wl]
            normalized = np.asarray(score) / Q
        elif backend == "numpy_float64":
            score = (np.asarray(inputs, dtype=np.float64) / Q) @ wf[:, :-1].T + wf[:, -1]
            normalized = score
        else:
            raise ValueError("unknown R5 streaming backend")
        abi_ns += time.perf_counter_ns() - started
        started = time.perf_counter_ns()
        raw = out["anchor"] + out["scale"] * normalized
        restore_ns += time.perf_counter_ns() - started
        return score, raw

    initialization_ns = time.perf_counter_ns() - started_all
    for t in range(*bounds):
        previous_callback = abi_ns + restore_ns
        started = time.perf_counter_ns()
        out = stream.step(rows[t], int(clock[t]), emit=t in wanted, on_emit=predict)
        mem_ns += time.perf_counter_ns() - started - (abi_ns + restore_ns - previous_callback)
        if t in wanted:
            score, raw = out["prediction"]
            scores.append(score)
            predictions.append(raw)
    started = time.perf_counter_ns()
    score_array = np.asarray(scores, dtype=np.float64 if backend == "numpy_float64" else np.int64)
    raw_array = np.asarray(predictions, dtype=np.float64)
    final = encoded(stream.snapshot())
    final_digest = sha256(final).hexdigest()
    output_ns = time.perf_counter_ns() - started
    total = time.perf_counter_ns() - started_all
    return score_array, raw_array, {"backend": backend, "endpoints": len(endpoints),
        "raw_rows_including_non_endpoints": bounds[1] - bounds[0],
        "initial_snapshot_sha256": initial, "final_snapshot_sha256": final_digest,
        "final_snapshot_bytes": len(final), "initialization_ns": initialization_ns,
        "mem_feature_retrieval_state_ns": mem_ns, "quantize_marshal_forward_decode_ns": abi_ns,
        "physical_restore_ns": restore_ns, "output_array_and_final_snapshot_ns": output_ns,
        "loop_bookkeeping_ns": total - initialization_ns - mem_ns - abi_ns - restore_ns - output_ns,
        "complete_stream_ns": total, "native_calls": reader.calls - before}


def streaming_benchmark(rows, clock, bounds, endpoints, arm, stats, weights, reader, expected_scores, expected_raw):
    paths = {}
    for backend in ("native_batch", "native_scalar", "numpy_float64"):
        args = (rows, clock, bounds, endpoints, arm, stats, weights, reader, backend)
        scores, raw, check = stream_model(*args)
        if backend == "numpy_float64":
            error = float(np.max(np.abs(scores - expected_scores / Q)))
            if error > .5 / Q + 1e-12:
                raise AssertionError("R5 full NumPy stream differs from quantized native reference")
            check["float_vs_native_max_normalized_error"] = error
        elif not np.array_equal(scores, expected_scores) or not np.array_equal(raw, expected_raw):
            raise AssertionError("R5 streaming prediction differs from frozen matrix prediction")
        _, _, warmup = stream_model(*args)
        samples = [stream_model(*args)[2] for _ in range(5)]
        for sample in [warmup, *samples]:
            if any(sample[key] != check[key] for key in ("initial_snapshot_sha256", "final_snapshot_sha256")):
                raise AssertionError("R5 timed stream changed its state trajectory")
        timing_keys = [key for key in check if key.endswith("_ns")]
        paths[backend] = {"correctness": check, "warmup": warmup, "samples": samples,
                          "median_ns": {key: statistics.median(x[key] for x in samples) for key in timing_keys}}
    for key in ("initial_snapshot_sha256", "final_snapshot_sha256"):
        if len({path["correctness"][key] for path in paths.values()}) != 1:
            raise AssertionError("R5 complete backends used different state trajectories")
    return {"paths": paths, "matrix_cache_shared": False,
            "scope": "all selection hours; initialization, outputs and final state observation included"}


def weekly_benchmark(rows, clock, bounds, endpoints, expected):
    def measure():
        started = time.perf_counter_ns()
        history, wanted, previous, count, result = deque(maxlen=168), set(map(int, endpoints)), None, 0, []
        for t in range(*bounds):
            tick = int(clock[t])
            if previous is not None and tick - previous != 3600:
                history.clear()
                count = 0
            history.append(float(rows[t, 4]))
            previous, count = tick, count + 1
            if t in wanted:
                if count < 168:
                    raise AssertionError("weekly baseline lacks common warmup")
                result.append([history[0], history[5]])
        output = np.asarray(result, dtype=np.float64)
        final = encoded({"schema": "hepta.metro-r5.weekly-state.v1", "history": list(history),
                         "last_clock": previous, "count": count})
        final_digest = sha256(final).hexdigest()
        elapsed = time.perf_counter_ns() - started
        return output, {"complete_stream_ns": elapsed, "final_snapshot_bytes": len(final),
                        "final_snapshot_sha256": final_digest, "native_calls": 0}

    actual, check = measure()
    if not np.array_equal(actual, expected):
        raise AssertionError("R5 weekly stream differs from frozen baseline predictions")
    _, warmup = measure()
    samples = [measure()[1] for _ in range(5)]
    if any(x["final_snapshot_sha256"] != check["final_snapshot_sha256"] for x in [warmup, *samples]):
        raise AssertionError("R5 weekly timed state changed")
    return {"name": "previous_week", "correctness": check, "warmup": warmup, "samples": samples,
            "median_complete_stream_ns": statistics.median(x["complete_stream_ns"] for x in samples),
            "raw_traffic_reads": bounds[1] - bounds[0], "weather_reads": 0,
            "scope": "all selection hours; initialization, output array and final state observation included"}
