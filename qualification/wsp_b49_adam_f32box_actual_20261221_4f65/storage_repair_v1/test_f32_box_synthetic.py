"""Exact synthetic checks only; never reads model weights, labels, or theta64."""
import hashlib
import json
from pathlib import Path
import sys
import time
from fractions import Fraction as F

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
start_cpu, start_wall = time.process_time(), time.monotonic()
helper_raw = (ROOT / "f32_box_projection.py").read_bytes()
ns = {"__name__": "_synthetic_f32_box"}
exec(compile(helper_raw, "f32_box_projection.py", "exec"), ns)
exact_raw = (ROOT.parent / "frozen_v2/source/exact_numeric.py").read_bytes()
assert hashlib.sha256(exact_raw).hexdigest() == "ca39b9bc013a0e3b219627843b01eb56527c04e7905f45ba4c7e2897f69554cd"
oracle = {"__name__": "_independent_existing_rn32"}
exec(compile(exact_raw, "exact_numeric.py", "exec"), oracle)
parents = [0, 0x80000000, 1, 0x80000001, 0x007FFFFF, 0x00800000,
           0x3F000000, 0x3F7FFFFF, 0x3F800000, 0xBF800000, 0x4B800000, 0xCB800000]
count, neighbor_count = 0, 0
for parent_word in parents:
    parent = ns["exact_value"](parent_word)
    assert parent == oracle["ieee_word_fraction"](parent_word, 8, 23, 127)
    for eta in (F(0), F(1, 1 << 150), F(1, 2)):
        for scale in (-2, -1, 0, 1, 2):
            query = parent + scale * eta
            result = ns["project_coordinate"](parent_word, eta, query)
            raw, value = oracle["rn32"](query)
            assert result["rn32_word"] == int.from_bytes(raw, "little")
            assert ns["exact_value"](result["rn32_word"]) == value
            assert parent - eta <= result["lower"] <= parent <= result["upper"] <= parent + eta
            assert abs(result["stored"] - parent) <= eta
            chosen_key = ns["key_from_word"](result["stored_word"])
            for key in range(max(ns["MIN_KEY"], chosen_key - 8), min(ns["MAX_KEY"], chosen_key + 8) + 1):
                point = ns["exact_value"](ns["word_from_key"](key))
                if parent - eta <= point <= parent + eta:
                    assert abs(query - result["stored"]) <= abs(query - point)
                    neighbor_count += 1
            count += 1

minimum = F(1, 1 << 149)
assert ns["rn32_word"](minimum / 2) == 0
assert ns["rn32_word"](-minimum / 2) == 0x80000000
assert ns["rn32_word"](3 * minimum / 2) == 2
assert ns["rn32_word"](-3 * minimum / 2) == 0x80000002
assert ns["rn32_word"](ns["MAX_VALUE"]) == 0x7F7FFFFF
assert ns["rn32_word"](ns["MIN_VALUE"]) == 0xFF7FFFFF
for parent_word in (0x7F7FFFFF, 0xFF7FFFFF):
    parent = ns["exact_value"](parent_word)
    r = ns["project_coordinate"](parent_word, ns["MAX_VALUE"], parent)
    assert r["stored_word"] == parent_word

p = F(3, 1 << 25)
p_word = int.from_bytes(oracle["rn32"](p)[0], "little")
failure = ns["project_coordinate"](p_word, F(1, 2), p + F(1, 2))
assert ns["exact_value"](failure["rn32_word"]) - p == F(1, 2) + F(1, 1 << 25)
assert failure["stored"] - p == F(1, 2) - F(1, 1 << 25)
assert failure["clipped"]
result = {"schema": "hepta.f32-box-synthetic-review.v1", "passed": True,
          "helper_sha256": hashlib.sha256(helper_raw).hexdigest(),
          "oracle_sha256": hashlib.sha256(exact_raw).hexdigest(),
          "systematic_projection_cases": count,
          "exact_local_neighborhood_comparisons": neighbor_count,
          "subnormal_signed_zero_midpoint_checks": 4,
          "extreme_finite_roundtrip_and_interval_cases": 4,
          "known_half_eta_counterexample_passed": True,
          "model_inputs_read": False, "actual_theta64_read": False,
          "model_head_calls": 0, "gradients": 0, "checkpoint_candidates_created": 0,
          "cpu_seconds": time.process_time() - start_cpu,
          "wall_seconds": time.monotonic() - start_wall}
with (ROOT / "SYNTHETIC_REVIEW.json").open("x") as f:
    json.dump(result, f, indent=2); f.write("\n")
print(json.dumps(result, sort_keys=True))
