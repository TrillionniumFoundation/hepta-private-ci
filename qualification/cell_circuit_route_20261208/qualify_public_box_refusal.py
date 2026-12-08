#!/usr/bin/env python3
"""Post-fit exact box-extremum witnesses, not sampled semantic examples."""

import argparse
import hashlib
import json
from pathlib import Path
import time

from native_inference_port import NativeInferencePort, Q, write_new
from router_math import numerical_head, profile


def main():
    parser = argparse.ArgumentParser()
    for name in ("payload", "binary", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--payload-sha256", required=True)
    args = parser.parse_args()
    raw = args.payload.read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.payload_sha256:
        raise ValueError("frozen heads changed")
    payload = json.loads(raw)
    args.output.mkdir(parents=True, exist_ok=False)
    results = []
    started = time.perf_counter_ns()
    for name, record in payload["heads"].items():
        head = record["head"]
        width = head["input_width"]
        bounds = [abs(b) + sum(abs(w) for w in head["weights_q24"][i*width:(i+1)*width])
                  for i, b in enumerate(head["bias_q24"])]
        row = max(range(len(bounds)), key=lambda i: bounds[i])
        sign = 1 if head["bias_q24"][row] >= 0 else -1
        weights = head["weights_q24"][row*width:(row+1)*width]
        features = [sign * Q * ((w > 0) - (w < 0)) for w in weights]
        accumulator = head["bias_q24"][row] * Q + sum(w*x for w,x in zip(weights, features))
        if abs(accumulator) != Q*bounds[row] or bounds[row] <= 8*Q:
            raise ValueError("no out-of-range witness for this frozen head")
        witness = {"head": name, "head_digest": head["expected_head_digest"], "row": row,
                   "exact_maximum_abs_output_q24": bounds[row], "all_row_bounds_q24": bounds,
                   "features_q24": features, "signed_accumulator": str(accumulator),
                   "real_encoder_output_claimed": False, "new_semantic_example": False}
        write_new(args.output / (name + ".WITNESS.json"), witness)
        router = numerical_head("cell:public-box-refusal-router-"+name, payload["encoder_digest"], 1,
                                [0]*(3*width), [0, 0, Q//2])
        value = profile(payload["encoder_digest"], router, [(name, head)], "first_maximum")
        port = NativeInferencePort(args.binary, payload["binary_sha256"], value, args.output/name, tuple("ABCD"))
        try:
            port.evaluate(features, "public-box-refusal:"+name)
        except RuntimeError:
            call = args.output/name/"call-000000"
            actual = json.loads((call/"CALL_RESULT.json").read_bytes())
            if (actual["status"] != "failed" or len(actual["processes"]) != 2
                    or actual["processes"][0]["exit"] != 0
                    or actual["processes"][1]["exit"] in (None, 0)
                    or (call/"resume.stderr").read_bytes() != b"Error: Head(OutputRangeViolation)\n"):
                raise ValueError("actual refusal was not the predicted native output-range error")
            results.append({k:v for k,v in witness.items() if k!='features_q24'} |
                           {"actual_output_range_refusal": True, "processes": actual["processes"]})
        else:
            raise ValueError("native accepted the out-of-range witness")
    result = {"status": "passed", "actual_native_refusals": len(results),
              "actual_processes": sum(len(v["processes"]) for v in results), "results": results,
              "wall_ns": time.perf_counter_ns()-started, "payload_sha256": args.payload_sha256,
              "binary_sha256": payload["binary_sha256"], "real_encoder_reachability_proved": False,
              "refits": 0, "new_encoder_forwards": 0, "new_semantic_samples": 0,
              "production_authority_claimed": False}
    write_new(args.output/"QUALIFICATION.json", result)
    print(json.dumps({k:v for k,v in result.items() if k!='results'}), flush=True)


if __name__ == "__main__":
    main()
