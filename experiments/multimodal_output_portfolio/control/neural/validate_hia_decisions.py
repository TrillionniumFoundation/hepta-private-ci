"""Replay observed learned-critic decisions through the frozen HIA native image.

This checks dispatch and accounting semantics of recorded decisions. It does not
prove that the learned critic is optimal, replay the neural generator, measure a
speedup, or establish a native neural training implementation.
"""

import argparse
import ctypes
from hashlib import sha256
import json
import math
from pathlib import Path


NATIVE_SHA = "da0d699f7f4bd631939c30377a4fcdcdda09a09d9d6b7aaa594d618e5feb771a"
SCALE = 2**32


def validate(library, decisions):
    library, decisions = Path(library), Path(decisions)
    if sha256(library.read_bytes()).hexdigest() != NATIVE_SHA:
        raise ValueError("native library is not the frozen HIA image")
    raw = decisions.read_bytes()
    payload = json.loads(raw)
    if isinstance(payload, dict):
        if payload.get("protocol") != "causal-continuation-v1" or payload.get("complete") is not True:
            raise ValueError("structured input must be a complete causal-continuation-v1 result")
        rows = [row for run in payload["runs"]
                for row in run["evaluation"]["test"]["causal_two_stage"]["decision_receipts"]]
    else:
        rows = payload
    if not isinstance(rows, list) or not rows:
        raise ValueError("decisions must be a nonempty JSON list")
    native = ctypes.CDLL(str(library.resolve())).select_action
    native.argtypes = [ctypes.c_uint64] * 6 + [ctypes.c_int64] * 5
    native.restype = ctypes.c_int64
    action_changes = 0
    maximum_score_regret = 0.0
    groups = {}
    for index, row in enumerate(rows):
        left = row["remaining_after_critic"]
        costs, scores = row["action_macs"], row["scores"]
        if type(left) is not int or not 0 <= left < 2**64:
            raise ValueError(f"invalid remaining budget at decision {index}")
        if len(costs) != 4 or any(type(c) is not int or not 0 < c < 2**64 for c in costs):
            raise ValueError(f"invalid costs at decision {index}")
        if len(scores) != 5 or not all(math.isfinite(x) for x in scores):
            raise ValueError(f"nonfinite or malformed scores at decision {index}")
        quantized = [round(value * SCALE) for value in scores]
        if any(not -(2**63) <= value < 2**63 for value in quantized):
            raise ValueError(f"Q32 score outside signed native ABI at decision {index}")
        legal = [-1] + [m for m in range(4) if costs[m] <= left]
        expected_float = max(legal, key=lambda a: scores[a + 1])
        if row["selected_action"] != expected_float:
            raise AssertionError(f"recorded choice is not the legal float argmax at {index}")
        expected_quantized = max(legal, key=lambda a: quantized[a + 1])
        # Initial output heads have already run; each refine includes its head.
        # The critic call is already charged by remaining_after_critic.
        selected = int(native(left, 0, *costs, *quantized))
        if selected not in legal or selected != expected_quantized:
            raise AssertionError(f"native legal/quantized argmax mismatch at {index}")
        regret = scores[expected_float + 1] - scores[selected + 1]
        if regret > 1 / SCALE:
            raise AssertionError(f"predicted-score rounding bound exceeded at {index}")
        maximum_score_regret = max(maximum_score_regret, regret)
        action_changes += int(selected != row["selected_action"])
        key = f"{row['seed']}:{row['mode']}:{row['split']}"
        groups[key] = groups.get(key, 0) + 1
    return {
        "schema": "hepta.neural.hia-decision-replay.v1",
        "source_trace_or_result_sha256": sha256(raw).hexdigest(),
        "native_sha256": NATIVE_SHA,
        "decisions_checked": len(rows),
        "groups": groups,
        "quantized_action_mismatches": 0,
        "floating_action_changes": action_changes,
        "maximum_predicted_score_regret": maximum_score_regret,
        "one_decision_predicted_score_rounding_bound": 1 / SCALE,
        "reserved_emit": 0,
        "budget_semantics": "Initial heads already paid; each refinement includes decoding; critic paid before dispatch.",
        "scope": "Replay of recorded critic scores through real native code, not a replacement-policy rollout or quality/latency guarantee.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--decisions", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = validate(args.library, args.decisions)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, allow_nan=False))
