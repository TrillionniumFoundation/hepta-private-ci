"""Cross-language comparison against retained outputs of the actual Rust probe."""

import argparse
import hashlib
import json
from pathlib import Path
import time
import numpy as np

import initial_encoder_math as enc
import qvi_batch as q


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_pair(request, native):
    mode = {"reset_deposit": "ResetDeposit", "full_simplex": "FullSimplex"}[request["law"]]
    if native["law"] != mode or native["authority"] != "deny_all":
        raise AssertionError("native profile mismatch")
    for field in ("model_parameters", "encoder_parameters", "features", "inputs"):
        if not np.array_equal(request[field], native[field]):
            raise AssertionError(f"native input identity changed: {field}")
    p = np.asarray(request["model_parameters"], dtype=np.float64)
    adapter = np.asarray(request["encoder_parameters"], dtype=np.float64)
    x = np.asarray(request["features"], dtype=np.float64)[None, :]
    inputs = np.asarray(request["inputs"], dtype=np.float64)[:, None, :]
    initial = enc.initial_map(p, x, adapter, mode)
    trace = q.rollout(p[:76], inputs, len(inputs), state=initial)
    fields = []

    def compare(name, actual, expected):
        actual, expected = np.asarray(actual), np.asarray(expected)
        if (actual.shape != expected.shape or not np.isfinite(actual).all()
                or not np.isfinite(expected).all()):
            raise AssertionError(f"invalid native comparison shape: {name}")
        error = float(np.max(np.abs(actual-expected)))
        scaled = float(np.max(np.abs(actual-expected)/(1+np.abs(actual)+np.abs(expected))))
        fields.append({"field": name, "scalars": actual.size,
                       "maximum_absolute_error": error, "maximum_scaled_error": scaled})
        if scaled > 2e-11:
            raise AssertionError(fields[-1])

    for name, values in zip(("boundary", "active", "age", "escape"), initial.arrays()):
        compare("initial."+name, values[0], native["initial"][name])
    if len(native["trace"]) != len(trace.steps):
        raise AssertionError("native trace length differs")
    for index, (step, saved) in enumerate(zip(trace.steps, native["trace"])):
        for name, values in zip(("boundary", "active", "age", "escape"), step.state.arrays()):
            compare(f"step{index+1}."+name, values[0], saved["state"][name])
        for name in ("observations", "drive", "target", "velocity", "events"):
            compare(f"step{index+1}."+name, getattr(step, name)[0], saved[name])
    features = trace.features(len(inputs))[0]
    compare("features", features, native["output"]["features"])
    compare("logits", features @ p[76:156].reshape(8, 10)+p[156:], native["output"]["logits"])
    compare("event_count", sum(s.events[0] for s in trace.steps), native["output"]["event_count"])
    flat = np.asarray(request["initial_cotangent"], dtype=np.float64)
    cotangent = q.State(flat[:8][None, :], flat[8:328].reshape(1, 8, 40),
                       flat[328:392].reshape(1, 8, 8), flat[392:][None, :])
    gp, gx, ga = enc.initial_vjp(p, x, adapter, cotangent, mode)
    for name, values in (("model_parameters", gp), ("input_features", gx[0]),
                         ("encoder_parameters", ga)):
        compare("initial_pullback."+name, values, native["initial_pullback"][name])
    return {"mode": mode, "fields": fields, "compared_scalars": sum(f["scalars"] for f in fields),
            "maximum_scaled_error": max(f["maximum_scaled_error"] for f in fields),
            "maximum_absolute_error": max(f["maximum_absolute_error"] for f in fields)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--native-outputs", type=Path, required=True)
    parser.add_argument("--native-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    requests = [json.loads(line) for line in args.inputs.read_text().splitlines()]
    native = [json.loads(line) for line in args.native_outputs.read_text().splitlines()]
    if len(requests) != 8 or len(native) != 8:
        raise ValueError("expected the eight fixed native qualification cases")
    start = time.perf_counter()
    result = {"schema": "hepta.initial-state.native-math-parity.v1",
              "input_sha256": digest(args.inputs), "native_output_sha256": digest(args.native_outputs),
              "native_manifest_sha256": digest(args.native_manifest),
              "source_sha256": {Path(p).name: digest(p) for p in
                                (__file__, enc.__file__, q.__file__)},
              "cases": [check_pair(r, n) for r, n in zip(requests, native)]}
    result["wall_seconds"] = time.perf_counter()-start
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"cases": len(result["cases"]), "compared_scalars":
                      sum(c["compared_scalars"] for c in result["cases"]),
                      "maximum_scaled_error": max(c["maximum_scaled_error"] for c in result["cases"]),
                      "wall_seconds": result["wall_seconds"]}, allow_nan=False))


if __name__ == "__main__":
    main()
