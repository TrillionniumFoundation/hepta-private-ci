"""Exact full-Q147 geometry of three fixed, already certified positive cycles.

No cycle selection/search, optimization, neural forward, policy DP or new model.
"""
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys


def check(condition, message):
    if not condition:
        raise ValueError(message)


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def read_fraction(x):
    n, d = int(x["numerator_hex"], 16), int(x["denominator_hex"], 16)
    check(d > 0 and math.gcd(n, d) == 1, "canonical rational")
    return F(n, d)


def enc(x):
    return {"numerator_hex": format(x.numerator, "x"), "denominator_hex": format(x.denominator, "x")}


def dyadic(word):
    e, m = (word >> 52) & 2047, word & ((1 << 52) - 1)
    check(e != 2047, "finite binary64")
    n, power = (m, -1074) if e == 0 else ((1 << 52) | m, e - 1075)
    if word >> 63:
        n = -n
    return F(n << power) if power >= 0 else F(n, 1 << -power)


def main():
    check(sys.flags.optimize == 0, "unoptimized execution")
    parser = argparse.ArgumentParser(); parser.add_argument("--protocol", required=True)
    parser.add_argument("--output", required=True); args = parser.parse_args()
    raw_protocol = Path(args.protocol).read_bytes(); protocol = json.loads(raw_protocol)
    check(protocol["status"] == "FROZEN_ROOT_AUTHORIZED", "frozen method")
    check(pin(Path(__file__).read_bytes()) == protocol["checker"], "fixed source")
    inputs = {}
    for name, expected in protocol["inputs"].items():
        data = Path(name).read_bytes(); check(pin(data) == expected, "complete input " + name)
        inputs[name] = data
    peer = json.loads(inputs[protocol["verified_cycle_result"]])
    check(peer["status"] == "PASS" and peer["original_executor_promoted_to_pass"] is False,
          "fixed independent cycle receipt")
    model = json.loads(inputs[protocol["model_path"]])["network"]
    check(len(model["w2"]) == len(model["b2"]) == 4 and all(len(r) == 48 for r in model["w2"]),
          "original four affine49 layout")
    q0 = [F.from_float(float(x)) for k in range(3) for x in model["w2"][k] + [model["b2"][k]]]
    radius_squared = sum((x*x for x in q0), F(0)) / 4
    check(radius_squared > 0, "positive original Q147 radius")
    cases = []
    for case_index, name in ((0, "IID_000"), (2, "IID_001"), (4, "BOTH_ORIGINAL_GOALS")):
        old = peer["cases"][case_index]
        check(old["name"] == name and read_fraction(old["clearance"]) == 0 and old["verified"] is True,
              "fixed zero-clearance case")
        multipliers = [read_fraction(x) for x in old["multipliers"]]
        check(all(x >= 0 for x in multipliers) and any(x > 0 for x in multipliers), "nonnegative direction")
        check(len(multipliers) == len(old["selected_original_rows"]) == 2, "fixed two source rows")
        full = [F(0) for _ in range(147)]; c = F(0)
        for source, weight in zip(old["selected_original_rows"], multipliers):
            wire = inputs[protocol["world_wires"][source["world"]]]
            check(wire[:8] == b"HNPLAN01", "native packet")
            d, n = struct.unpack_from("<II", wire, 8)
            check(d == 147 and 0 < n <= 2048 and len(wire) == 16 + n*1184, "complete wire extent")
            row = source["row"]; check(type(row) is int and 0 <= row < n, "saved original row index")
            data = wire[16 + row*1184:16 + (row+1)*1184]
            check(hashlib.sha256(data).hexdigest() == source["row_sha256"], "source row bytes")
            values = [dyadic(w) for w in struct.unpack("<148Q", data)]
            c += weight * values[0]
            full = [a + weight*b for a, b in zip(full, values[1:])]
        check(c == read_fraction(old["rhs_sum"]) and c > 0, "original positive RHS exact")
        check(all(full[j] == 0 for j in (48, 97, 146)), "complete cancellation of three bias coefficients")
        g2 = sum((x*x for x in full), F(0))
        item = {"name": name, "source_rows": old["selected_original_rows"],
                "source_multipliers": old["multipliers"], "positive_rhs": enc(c),
                "complete_147_coefficient_sum": [enc(x) for x in full], "squared_row_norm": enc(g2),
                "nonzero_hidden_coefficients_by_head": [sum(x != 0 for x in full[k*49:k*49+48]) for k in range(3)],
                "bias_coefficient_sum": [enc(full[j]) for j in (48, 97, 146)],
                "root_NDU_or_actual_policy_conclusion": False}
        if g2 == 0:
            item.update(conclusion="FULL_COMPILED_INNER_SYSTEM_INFEASIBLE", lower_bound_squared=None,
                        original_radius_ratio=None, exact_ray_dual=None)
        else:
            bound = c*c/g2
            t = c/g2
            lambdas = [t*x for x in multipliers]
            dual = 2*t*c - t*t*g2
            check(dual == bound and all(x >= 0 for x in lambdas), "exact nonnegative ray dual identity")
            item.update(conclusion="NECESSARY_FULL_Q147_NORM_LOWER_BOUND_ONLY",
                        lower_bound_squared=enc(bound), original_radius_ratio=enc(bound/radius_squared),
                        lower_bound_squared_float_descriptive=float(bound),
                        original_radius_ratio_float_descriptive=float(bound/radius_squared),
                        original_ball_excluded_by_this_pair=bound > radius_squared,
                        exact_ray_dual={"scale":enc(t), "original_row_multipliers":[enc(x) for x in lambdas],
                                        "squared_norm_dual_value":enc(dual)})
        cases.append(item)
    for path, expected in protocol["inputs"].items():
        check(pin(Path(path).read_bytes()) == expected, "unchanged complete inputs")
    result={"schema":"hepta.three-bias.full-row-geometry.v1", "status":"PASS", "source":protocol["checker"],
            "protocol":pin(raw_protocol), "original_radius_squared":enc(radius_squared), "cases":cases,
            "original_executor_status":"COMPLETE_CASES_RESOURCE_GATE_FAILED",
            "original_executor_promoted_to_pass":False,
            "work":{"fixed_cases":3,"original_rows_used":6,"row_coefficients_exactly_decoded":882,
                    "new_search_optimizer_NN_RN_DP":0,"new_checkpoint":0},
            "scope":"Necessary norm for satisfying these already compiled INNER rows. Small bound never proves full feasibility. A bias cancellation with nonzero hidden coefficients localizes a state-dependent contrast requirement, not a successful edit."}
    raw=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
    with Path(args.output).open("xb") as out:out.write(raw);out.flush();os.fsync(out.fileno())
    check(Path(args.output).read_bytes()==raw,"complete result readback")
    print(json.dumps({"status":"PASS","result":pin(raw),"work":result["work"]}),flush=True)


if __name__ == "__main__":
    main()
