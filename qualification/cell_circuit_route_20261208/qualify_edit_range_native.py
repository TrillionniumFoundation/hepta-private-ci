#!/usr/bin/env python3
"""Qualify frozen exposed-state predictions through real native processes."""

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
        raise ValueError("range diagnostic input changed")
    payload = json.loads(raw)
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter_ns()
    # This frozen diagnostic predicted no refusals. A native failure therefore
    # fails the qualification and is retained, never reclassified or retried.
    if any(e["expected_native_refusal"] for record in payload["heads"].values() for e in record["expected"]):
        raise ValueError("this qualification is bound to the recorded zero-refusal prediction")
    completed = []
    for name, record in payload["heads"].items():
        router = numerical_head("cell:range-diagnostic-router-" + name, payload["encoder_digest"], 1,
                                [0] * (3 * 3072), [0, 0, Q // 2])
        value = profile(payload["encoder_digest"], router, [(name, record["head"])], "first_maximum")
        port = NativeInferencePort(args.binary, payload["binary_sha256"], value, args.output / name, tuple("ABCD"))
        for i, (row, expected) in enumerate(zip(payload["rows"], record["expected"])):
            result = port.evaluate(row["features_q24"], "range:" + name + ":" + str(i))
            if (result["logits_q24"] != expected["all_outputs_q24"][:4]
                    or result["native"]["child_abstain"] != expected["abstain"]
                    or result["action"] != expected["action"]
                    or result["native"]["child_evaluations"] != 1):
                raise ValueError("actual native result differs from independent integer prediction")
            completed.append({"head": name, "observation_digest": row["observation_digest"],
                              "action": result["action"], "wall_ns": result["wall_ns"],
                              "processes": result["processes"]})
        print(json.dumps({"head": name, "actual_native_calls": len(record["expected"]),
                          "all_integer_outputs_equal": True}), flush=True)
    result = {"status": "passed", "actual_native_calls": len(completed),
              "actual_processes": sum(len(v["processes"]) for v in completed),
              "binary_sha256": payload["binary_sha256"], "payload_sha256": args.payload_sha256,
              "wall_ns": time.perf_counter_ns() - started, "calls": completed,
              "native_failures": 0, "new_encoder_forwards": 0, "new_semantic_samples": 0,
              "refits": 0, "final_data_used": False, "production_authority_claimed": False}
    write_new(args.output / "QUALIFICATION.json", result)
    print(json.dumps({k:v for k,v in result.items() if k != "calls"}), flush=True)


if __name__ == "__main__":
    main()
