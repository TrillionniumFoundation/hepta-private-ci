#!/usr/bin/env python3
"""Fit the frozen router, exercise native candidates, and seal the selection."""

import argparse
import hashlib
import json
from pathlib import Path
import time

from export_router_data import ENCODER, digest
from native_inference_port import NativeInferencePort, Q, write_new
from router_math import native_outputs, numerical_head, profile, ridge, select_route

BINARY_SHA256 = "5ad21489c010418602f72e5d310eb648495e1ef641cb8675d1f0b88c22885a27"
PROTOCOL_SHA256 = "a0fdb8b7531502f83e2083adde8bde76f75b7dbf0e6cf75e733e6c3247e65d08"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter_ns()
    root = args.output
    root.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).parent
    code = {name: hashlib.sha256((source / name).read_bytes()).hexdigest() for name in
            ["fit_router.py", "router_math.py", "export_router_data.py", "native_inference_port.py",
             "qualify_identity.py", "ROUTER_FIT_PROTOCOL_v1.md"]}
    if code["ROUTER_FIT_PROTOCOL_v1.md"] != PROTOCOL_SHA256:
        raise ValueError("predeclared fitting protocol changed")
    raw = args.data.read_bytes()
    data = json.loads(raw)
    write_new(root / "INTENT.json", {"data_sha256": hashlib.sha256(raw).hexdigest(), "source_sha256": code,
              "binary_sha256": BINARY_SHA256, "lambda_grid": [.01, .1, 1.],
              "rule_order": ["first_maximum", "strict_margin_1"], "final_seeds_drawn": False})
    if data["encoder_digest"] != ENCODER or data["expert_order"] != ["A", "B"] or data["future_seeds_drawn"]:
        raise ValueError("development identity differs")
    heads = {}
    for name in ("A", "B", "pooled", "BP"):
        original = dict(data["heads"][name])
        if digest({k: v for k, v in original.items() if k != "content_digest"}) != original["content_digest"]:
            raise ValueError("head content digest differs")
        heads[name] = numerical_head("cell:external-semantic-shared-" + name, ENCODER, 4,
                                     original["weights_q24"], original["bias_q24"])
    profiles = root / "profiles"
    profiles.mkdir()
    for name, child in heads.items():
        router = numerical_head("cell:external-single-router-" + name, ENCODER, 1,
                                [0] * (3 * 3072), [0, 0, Q // 2])
        write_new(profiles / (name + ".json"), profile(ENCODER, router, [(name, child)], "first_maximum"))
    fits, candidates = [], []
    for regularization in (.01, .1, 1.):
        key = str(regularization).replace(".", "p")
        weights, bias, receipt = ridge(data["splits"]["router_fit"], regularization)
        fits.append(receipt)
        write_new(root / ("FIT_" + key + ".json"), receipt)
        router = numerical_head("cell:external-episode-router-" + key, ENCODER, 2, weights, bias)
        for rule in ("first_maximum", "strict_margin_1"):
            name = "lambda-" + key + "-" + rule
            frozen = profile(ENCODER, router, [(s, heads[s]) for s in ("A", "B")], rule)
            write_new(profiles / (name + ".json"), frozen)
            port = NativeInferencePort(args.binary, BINARY_SHA256, frozen, root / name, tuple("ABCD"))
            candidate = {"name": name, "lambda": regularization, "rule": rule, "eligible": True,
                         "fit": receipt, "profile_file": "profiles/" + name + ".json", "episodes": []}
            for split in ("router_fit", "router_select"):
                for index, row in enumerate(data["splits"][split]):
                    record = {"split": split, "episode": row["episode"],
                              "observation_digest": row["observation_digest"]}
                    try:
                        # Execute before interpreting copied development outcomes.
                        actual = port.evaluate(row["features_q24"], "route:" + key + ":" + rule + ":" + split + ":" + str(index))
                        logits, abstain = native_outputs(router, row["features_q24"])
                        expected = select_route(logits, abstain, rule)
                        if actual["selected_index"] != expected:
                            raise AssertionError("actual native route differs from independent integer calculation")
                        if expected is not None:
                            child = heads[("A", "B")[expected]]
                            child_logits, child_abstain = native_outputs(child, row["features_q24"])
                            if actual["logits_q24"] != child_logits or actual["native"]["child_abstain"] != child_abstain:
                                raise AssertionError("actual child differs from independent integer calculation")
                        record.update(selected_index=expected, router_logits_q24=logits,
                                      success=False if expected is None else row["success"][expected],
                                      selected_tool_calls=0 if expected is None else row["calls"][expected],
                                      actual_native_wall_ns=actual["wall_ns"],
                                      numerical_child_action=actual["action"], native_call_sequence=actual["sequence"])
                    except Exception as error:
                        candidate["eligible"] = False
                        record.update(error_type=type(error).__name__, error=str(error), success=False,
                                      selected_tool_calls=None)
                    candidate["episodes"].append(record)
            selected_rows = [r for r in candidate["episodes"] if r["split"] == "router_select"]
            candidate["selection_success"] = sum(r["success"] for r in selected_rows)
            candidate["selection_tool_calls"] = sum(r["selected_tool_calls"] or 0 for r in selected_rows)
            candidate["selection_is_replay_of_already_observed_whole_episodes"] = True
            candidates.append(candidate)
            write_new(root / ("CANDIDATE_" + name + ".json"), candidate)
            print(json.dumps({k: candidate[k] for k in ("name", "eligible", "selection_success", "selection_tool_calls")}), flush=True)
    eligible = [(i, c) for i, c in enumerate(candidates) if c["eligible"]]
    if not eligible:
        write_new(root / "FAILURE.json", {"reason": "all predeclared candidates failed native qualification", "candidates": candidates})
        raise RuntimeError("no deployable frozen router")
    _, selected = min(eligible, key=lambda pair: (-pair[1]["selection_success"], pair[1]["selection_tool_calls"], pair[0]))
    value = {"schema": "hepta.frozen-episode-entry-router-selection.v1", "selected": selected,
             "candidates": [{k: c[k] for k in ("name", "eligible", "selection_success", "selection_tool_calls")} for c in candidates],
             "profiles": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(profiles.iterdir())},
             "expert_original_content_digests": {k: h["content_digest"] for k, h in data["heads"].items()},
             "exact_numerical_heads": heads, "encoder_digest": ENCODER, "generation": 1,
             "binary_sha256": BINARY_SHA256, "new_semantic_samples": 0, "final_seeds_drawn": False,
             "production_authority_claimed": False, "whole_wall_ns": time.perf_counter_ns() - started}
    write_new(root / "SELECTED_ROUTER.json", value)
    print(json.dumps({"selected": selected["name"], "selection_success": selected["selection_success"],
                      "selection_tool_calls": selected["selection_tool_calls"], "future_seeds_drawn": False}))


if __name__ == "__main__":
    main()
