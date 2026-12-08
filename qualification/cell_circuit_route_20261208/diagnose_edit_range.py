#!/usr/bin/env python3
"""Read-only finite-state range checks for previously frozen edited heads."""

import argparse
import hashlib
import json
from pathlib import Path
import time

from native_inference_port import Q, strict_action, write_new

ROUTER_INPUT_SHA = "f2747bda8f716d4ad374aa83b16dbbefb97dfc6efb93cfc391a3faa6399b77c1"


def read(path):
    data = path.read_bytes()
    return json.loads(data), hashlib.sha256(data).hexdigest()


def predict(head, features):
    width = head["input_width"]
    if len(features) != width or any(type(v) is not int or abs(v) > Q for v in features):
        raise ValueError("unexpected Q24 feature")
    output = []
    for i, bias in enumerate(head["bias_q24"]):
        accumulator = bias * Q + sum(w * x for w, x in zip(
            head["weights_q24"][i * width:(i + 1) * width], features))
        output.append(accumulator // Q if accumulator >= 0 else -((-accumulator) // Q))
    outside = [i for i, value in enumerate(output) if abs(value) > 8 * Q]
    u = output[-1] > head["abstain_threshold_q24"]
    return {"all_outputs_q24": output, "out_of_range_indices": outside,
            "expected_native_refusal": bool(outside), "abstain": u,
            "action": None if outside else strict_action(output[:4], u, tuple("ABCD"))}


def main():
    parser = argparse.ArgumentParser()
    for name in ("router_input", "geometry", "margin", "output"):
        parser.add_argument("--" + name.replace("_", "-"), type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter_ns()
    router, router_sha = read(args.router_input)
    geometry, geometry_sha = read(args.geometry / "NATIVE_QUALIFICATION_INPUT.json")
    margin, margin_sha = read(args.margin / "NATIVE_QUALIFICATION_INPUT.json")
    if router_sha != ROUTER_INPUT_SHA or geometry["encoder_digest"] != router["encoder_digest"]:
        raise ValueError("frozen router input or encoder changed")
    if geometry["encoder_digest"] != margin["encoder_digest"] or geometry["observation_order"] != margin["observation_order"]:
        raise ValueError("editing panels or encoders differ")
    rows = []
    for split in ("router_fit", "router_select"):
        for row in router["splits"][split]:
            rows.append({"split": split, "observation_digest": row["observation_digest"],
                         "features_q24": row["features_q24"]})
    ids = [row["observation_digest"] for row in rows]
    if len(ids) != 16 or len(set(ids)) != 16 or set(ids) & set(geometry["observation_order"]):
        raise ValueError("diagnostic input is not 16 separate exposed entry states")
    heads = dict(geometry["heads"])
    for name, record in margin["heads"].items():
        if name in heads and heads[name] != record:
            raise ValueError("frozen original parent differs")
        heads[name] = record
    if len(heads) != 6:
        raise ValueError("expected exactly six already frozen heads")
    protocol = Path(__file__).with_name("EDIT_RANGE_DIAGNOSTIC_PROTOCOL_v1.md")
    intent = {"schema": "hepta.exposed-edited-head-range.v1", "router_input_sha256": router_sha,
              "geometry_native_input_sha256": geometry_sha, "margin_native_input_sha256": margin_sha,
              "protocol_sha256": hashlib.sha256(protocol.read_bytes()).hexdigest(),
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "actual_native_execution": False, "new_semantic_samples": 0, "new_encoder_forwards": 0,
              "refits": 0, "final_data_used": False, "diagnostic_states": len(rows)}
    write_new(args.output / "INTENT.json", intent)
    evaluated, summaries = {}, []
    for name, record in heads.items():
        evaluated[name] = [predict(record["head"], row["features_q24"]) for row in rows]
    for name, record in heads.items():
        values = evaluated[name]
        summary = {"head": name, "expected_head_digest": record["head"]["expected_head_digest"],
                   "range_refusals": sum(v["expected_native_refusal"] for v in values),
                   "valid_actions": sum(v["action"] is not None for v in values),
                   "maximum_abs_output_q24": max(abs(x) for v in values for x in v["all_outputs_q24"])}
        if "parent" in record:
            parent = evaluated[record["parent"]]
            joint = [(a, b) for a, b in zip(parent, values) if not a["expected_native_refusal"] and not b["expected_native_refusal"]]
            summary.update(jointly_in_range_states=len(joint),
                           action_changes_on_jointly_in_range=sum(a["action"] != b["action"] for a, b in joint))
        summaries.append(summary)
    payload = {**intent, "encoder_digest": geometry["encoder_digest"], "binary_sha256": geometry["binary_sha256"],
               "rows": rows, "heads": {name: {"head": record["head"], "expected": evaluated[name]}
                                         for name, record in heads.items()}}
    write_new(args.output / "NATIVE_QUALIFICATION_INPUT.json", payload)
    result = {**intent, "summaries": summaries, "wall_ns": time.perf_counter_ns() - started}
    write_new(args.output / "RESULT.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
