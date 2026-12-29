"""Explicit wire-rounding qualification; preserves the frozen v1 verifier.

The first v1 run rejected six native JSON echoes differing from Python's
decimal parser by one ULP in driven input samples. Compare the QVI operator
at the native echoed f64 inputs, while retaining and bounding that transport
diagnostic. The mathematical tolerance is unchanged. No input/model is tuned.
"""

import argparse
import hashlib
import json
from pathlib import Path
import time
import numpy as np

import initial_encoder_math as enc
import qvi_batch as q
import verify_native_initial_adapter as original


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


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
        raise ValueError("expected the original eight native cases")
    start = time.perf_counter()
    results, transport = [], []
    for index, (request, received) in enumerate(zip(requests, native)):
        sent, echo = np.asarray(request["inputs"]), np.asarray(received["inputs"])
        if sent.shape != echo.shape or not np.isfinite(sent).all() or not np.isfinite(echo).all():
            raise ValueError("invalid wire inputs")
        distance = np.abs(sent-echo)
        spacing = np.maximum(np.abs(np.spacing(sent)), np.abs(np.spacing(echo)))
        ulps = distance / np.maximum(spacing, np.nextafter(0., 1.))
        if np.max(ulps) > 1:
            raise AssertionError("native input transport differs by more than one ULP")
        transport.append({"case": index, "changed_words": int(np.count_nonzero(sent != echo)),
                          "maximum_absolute_error": float(distance.max()),
                          "maximum_ulps": float(ulps.max())})
        adapted = dict(request)
        adapted["inputs"] = received["inputs"]
        results.append(original.check_pair(adapted, received))
    result = {"schema": "hepta.initial-state.native-math-parity.v2",
              "input_sha256": sha(args.inputs), "native_output_sha256": sha(args.native_outputs),
              "native_manifest_sha256": sha(args.native_manifest),
              "source_sha256": {Path(p).name: sha(p) for p in
                                (__file__, original.__file__, enc.__file__, q.__file__)},
              "input_decimal_transport": transport, "cases": results,
              "scope": "operator evaluated at native-echoed held-input f64; original model/encoder/features still exact-checked",
              "cotangent_transport": "native does not echo the cotangent; no bitwise cotangent-transport claim",
              "wall_seconds": time.perf_counter()-start}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"cases": len(results), "compared_scalars": sum(r["compared_scalars"] for r in results),
                      "maximum_scaled_error": max(r["maximum_scaled_error"] for r in results),
                      "maximum_absolute_error": max(r["maximum_absolute_error"] for r in results),
                      "input_changed_words": sum(r["changed_words"] for r in transport),
                      "wall_seconds": result["wall_seconds"]}, allow_nan=False))


if __name__ == "__main__":
    main()
