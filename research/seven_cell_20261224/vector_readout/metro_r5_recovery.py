"""Fresh-process R5 restoration with independent source/image/process pins."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

from adapter import Q
from metro_r5_state import SeasonalFeatureStream
from metro_r5_streaming import encoded
from pinned_image import load_pinned_readout


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def restore_child(args):
    from freeze_metro_r5 import verify_manifest
    verify_manifest(Path(__file__).resolve().parent, args.source_manifest, args.expected_manifest_sha256)
    request_bytes = Path(args.request).read_bytes()
    if sha256(request_bytes).hexdigest() != args.request_sha256:
        raise ValueError("R5 recovery request identity changed")
    request = json.loads(request_bytes)
    continuation_bytes = Path(request["continuation_npz"]).read_bytes()
    if sha256(continuation_bytes).hexdigest() != request["continuation_sha256"]:
        raise ValueError("R5 continuation bytes changed")
    state = SeasonalFeatureStream.restore(request["snapshot"])
    started = time.perf_counter()
    reader = load_pinned_readout(args.native, selected_image_sha256=args.image_sha256,
                                selected_process_image_sha256=args.process_image_sha256,
                                export="readout_signed")
    bootstrap_seconds = time.perf_counter() - started
    weights = request["weights_q24"]
    records = {name: [] for name in ("features", "features_q24", "anchor", "scale", "scores", "raw", "ticks")}

    def predict(out):
        features_q24 = np.rint(out["features"] * Q).astype(np.int64)
        score = reader.scores(weights, [features_q24.tolist()])[0]
        raw = out["anchor"] + out["scale"] * (np.asarray(score) / Q)
        return features_q24, score, raw

    with np.load(io.BytesIO(continuation_bytes), allow_pickle=False) as data:
        for row, tick, emit in zip(data["rows"], data["clock"], data["emit"], strict=True):
            out = state.step(row, int(tick), emit=bool(emit), on_emit=predict)
            if emit:
                xq, score, raw = out["prediction"]
                values = {"features": out["features"], "features_q24": xq,
                          "anchor": out["anchor"], "scale": out["scale"],
                          "scores": score, "raw": raw, "ticks": int(tick)}
                for key, value in values.items():
                    records[key].append(value)
    arrays = {name: np.asarray(value, dtype=np.int64 if name in ("features_q24", "scores", "ticks") else np.float64)
              for name, value in records.items()}
    arrays["final_snapshot"] = np.frombuffer(encoded(state.snapshot()), dtype=np.uint8)
    with Path(args.output).open("xb") as output:
        np.savez_compressed(output, **arrays)
    print(json.dumps({"fresh_python_process": True, "arm": state.arm, "endpoints": len(records["ticks"]),
                      "native_calls": reader.calls, "image_bootstrap_seconds": bootstrap_seconds,
                      "image_observation": reader.image_observation, "output_sha256": digest(args.output)}, sort_keys=True))


def verify_recovery(directory, rows, clock, bounds, endpoints, checkpoint, data, weights,
                    expected_scores, expected_raw, bootstrap):
    started_all = time.perf_counter()
    directory.mkdir(exist_ok=False)
    future_ends = endpoints[endpoints > checkpoint]
    selected = set(map(int, future_ends))
    continuation = directory / "continuation.npz"
    np.savez_compressed(continuation, rows=rows[checkpoint + 1:bounds[1]],
                        clock=clock[checkpoint + 1:bounds[1]],
                        emit=np.asarray([t in selected for t in range(checkpoint + 1, bounds[1])], dtype=np.bool_))
    request = directory / "request.json"
    request.write_bytes(encoded({"snapshot": data["snapshot"],
        "continuation_npz": str(continuation.resolve()), "continuation_sha256": digest(continuation),
        "weights_q24": np.rint(weights * Q).astype(np.int64).tolist()}))
    output = directory / "restored.npz"
    argv = [sys.executable, "-B", str(Path(__file__).resolve()), "--request", str(request),
            "--request-sha256", digest(request), "--output", str(output)]
    for key in ("native", "image_sha256", "process_image_sha256", "source_manifest", "expected_manifest_sha256"):
        argv += ["--" + key.replace("_", "-"), str(bootstrap[key])]
    started_child = time.perf_counter()
    child = subprocess.run(argv, capture_output=True, text=True, timeout=120, check=False)
    child_seconds = time.perf_counter() - started_child
    (directory / "stdout.txt").write_text(child.stdout)
    (directory / "stderr.txt").write_text(child.stderr)
    if child.returncode:
        raise RuntimeError(f"R5 fresh-process recovery failed: {child.returncode}")
    tail = endpoints > checkpoint
    expected = {"features": data["features"][tail],
                "features_q24": np.rint(data["features"][tail] * Q).astype(np.int64),
                "anchor": data["anchor"][tail], "scale": data["scale"][tail],
                "scores": expected_scores[tail], "raw": expected_raw[tail], "ticks": clock[future_ends],
                "final_snapshot": np.frombuffer(encoded(data["final_snapshot"]), dtype=np.uint8)}
    with np.load(output, allow_pickle=False) as restored:
        if set(restored.files) != set(expected):
            raise AssertionError("R5 recovery output fields changed")
        for name, value in expected.items():
            actual = restored[name]
            if actual.dtype != value.dtype or actual.shape != value.shape or actual.tobytes() != value.tobytes():
                raise AssertionError(f"R5 recovery is not bitwise identical: {name}")
    return {"checkpoint_endpoint": int(checkpoint), "snapshot_bytes": len(encoded(data["snapshot"])),
            "resumed_endpoints": len(future_ends), "all_float_integer_and_final_state_bytes_equal": True,
            "child_exit_code": child.returncode, "child_process_seconds": child_seconds,
            "complete_recovery_seconds": time.perf_counter() - started_all,
            "request_sha256": digest(request), "child": json.loads(child.stdout),
            "scope": "includes parent staging, fresh child bootstrap, I/O, reload and byte comparisons"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("request", "request-sha256", "native", "image-sha256", "process-image-sha256",
                 "source-manifest", "expected-manifest-sha256", "output"):
        parser.add_argument("--" + name, required=True)
    restore_child(parser.parse_args())
