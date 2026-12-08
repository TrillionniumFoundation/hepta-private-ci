#!/usr/bin/env python3
"""Run original and edited heads on the same exposed native inputs."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

from native_inference_port import Q, strict_action, write_new
from router_math import numerical_head, profile


def main():
    parser = argparse.ArgumentParser()
    for name in ("payload", "selected", "binary", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    root = args.output
    root.mkdir(parents=True, exist_ok=False)
    payload = json.loads(args.payload.read_text())
    if hashlib.sha256(args.binary.read_bytes()).hexdigest() != payload["binary_sha256"]:
        raise ValueError("native binary changed")
    rows = []
    for name in ("NATIVE_COMMON_VALID_ROWS.json", "NATIVE_RETENTION_ROWS.json"):
        raw = (args.selected / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != payload["data_sha256"][name]:
            raise ValueError("native inputs differ from geometry inputs")
        rows += json.loads(raw)["rows"]
    if [r["observation_digest"] for r in rows] != payload["observation_order"]:
        raise ValueError("actual case ordering differs")
    processes, outputs = [], {}
    for name, record in payload["heads"].items():
        head = record["head"]
        router = numerical_head("cell:editability-qualification-router-" + name, payload["encoder_digest"], 1,
                                [0] * (3 * 3072), [0, 0, Q // 2])
        value = profile(payload["encoder_digest"], router, [(name, head)], "first_maximum")
        value["cases"] = [{"request_id": "geometry:" + name + ":" + str(i), "features_q24": row["features_q24"]}
                          for i, row in enumerate(rows)]
        source = root / (name + ".profile.json")
        write_new(source, value)
        for phase in ("prepare", "resume"):
            command = [str(args.binary), phase, str(source), str(root / name)]
            before = os.times()
            start = time.perf_counter_ns()
            with (root / (name + "." + phase + ".stdout")).open("xb") as stdout, (root / (name + "." + phase + ".stderr")).open("xb") as stderr:
                result = subprocess.run(command, stdout=stdout, stderr=stderr, timeout=120)
            after = os.times()
            processes.append({"name": name, "phase": phase, "command": command, "exit": result.returncode,
                              "wall_ns": time.perf_counter_ns() - start,
                              "child_cpu_seconds": after.children_user + after.children_system - before.children_user - before.children_system})
            write_new(root / (name + "." + phase + ".process.json"), processes[-1])
            if result.returncode:
                raise RuntimeError("actual native failure retained: " + name + " " + phase)
        actual = [json.loads(s) for s in (root / name / "resume.jsonl").read_text().splitlines()]
        if len(actual) != len(rows):
            raise ValueError("actual completion count differs")
        for index, (got, expected) in enumerate(zip(actual, record["expected"])):
            if (got["case"] != index or not got["recovered_exact_decision"] or got["child_evaluations"] != 1
                    or got["child_head_digest"] != head["expected_head_digest"]
                    or got["child_cell_id"] != head["cell_id"]
                    or got["child_logits_q24"] != expected["logits_q24"] or got["child_abstain"] != expected["abstain"]):
                raise ValueError("actual native output differs from independent integer calculation")
        outputs[name] = actual
        print(json.dumps({"head": name, "actual_native_rows": len(actual), "all_integer_outputs_equal": True}), flush=True)
    comparisons = []
    for name, record in payload["heads"].items():
        if "parent" not in record:
            continue
        old, new = outputs[record["parent"]], outputs[name]
        preserved = sum(strict_action(a["child_logits_q24"], a["child_abstain"], tuple("ABCD"))
                        == strict_action(b["child_logits_q24"], b["child_abstain"], tuple("ABCD"))
                        for a, b in zip(old[111:], new[111:]))
        comparisons.append({"head": name, "protected_actions_preserved": preserved, "protected_rows": 8,
                            "maximum_protected_logit_difference": max(abs(x-y) for a,b in zip(old[111:], new[111:])
                                for x,y in zip(a["child_logits_q24"],b["child_logits_q24"]))})
    value = {"status": "passed", "actual_head_rows": sum(len(v) for v in outputs.values()),
             "actual_processes": len(processes), "processes": processes, "comparisons": comparisons,
             "new_semantic_samples": 0, "new_encoder_forwards": 0, "production_authority_claimed": False,
             "binary_sha256": payload["binary_sha256"], "payload_sha256": hashlib.sha256(args.payload.read_bytes()).hexdigest()}
    write_new(root / "QUALIFICATION.json", value)
    print(json.dumps({k:v for k,v in value.items() if k != "processes"}), flush=True)


if __name__ == "__main__":
    main()
