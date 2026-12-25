"""Independent exact verification of six retained positive-cycle certificates.

Reads original complete HNPLAN01 bytes; does not import or execute the producer.
No optimization, search for new cycles, neural calculation, DP, or parameter edit.
"""
from fractions import Fraction
from pathlib import Path
import argparse
import hashlib
import json
import math
import os
import struct
import sys


def require(condition, text):
    if not condition:
        raise ValueError(text)


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def load_bound(path, expected):
    data = Path(path).read_bytes()
    require(identity(data) == expected, "complete input identity: " + path)
    return data


def rational(record):
    require(set(record) == {"numerator_hex", "denominator_hex"}, "rational schema")
    n, d = int(record["numerator_hex"], 16), int(record["denominator_hex"], 16)
    require(d > 0 and math.gcd(n, d) == 1, "canonical positive denominator")
    require(format(n, "x") == record["numerator_hex"] and
            format(d, "x") == record["denominator_hex"], "canonical hexadecimal")
    return Fraction(n, d)


def record(x):
    return {"numerator_hex": format(x.numerator, "x"),
            "denominator_hex": format(x.denominator, "x")}


def ieee64(word):
    # Decode binary64 as an exact dyadic without float conversion.
    sign, exponent, mantissa = word >> 63, (word >> 52) & 2047, word & ((1 << 52) - 1)
    require(exponent != 2047, "nonfinite wire value")
    coefficient = mantissa if exponent == 0 else (1 << 52) + mantissa
    power = -1074 if exponent == 0 else exponent - 1075
    if sign:
        coefficient = -coefficient
    return (Fraction(coefficient << power) if power >= 0
            else Fraction(coefficient, 1 << -power))


def parse_wire(world, data):
    require(data[:8] == b"HNPLAN01", "native planner magic")
    dimension, count = struct.unpack_from("<II", data, 8)
    require(dimension == 147 and 0 < count <= 2048, "planner dimension/count")
    width = (dimension + 1) * 8
    require(len(data) == 16 + count * width, "complete planner extent")
    rows = []
    for index in range(count):
        raw = data[16 + index * width:16 + (index + 1) * width]
        words = struct.unpack("<148Q", raw)
        require(all((w >> 52) & 2047 != 2047 for w in words), "all row words finite")
        # Native wire.rs places RHS first, followed by the 147 coefficients.
        coefficient = tuple(ieee64(words[1 + j]) for j in (48, 97, 146))
        positive = [j + 1 for j, a in enumerate(coefficient) if a == 1]
        negative = [j + 1 for j, a in enumerate(coefficient) if a == -1]
        require(all(a in (-1, 0, 1) for a in coefficient), "bias incidence coefficients")
        require(len(positive) <= 1 and len(negative) <= 1 and any(coefficient),
                "one nonzero difference constraint")
        a, b = positive[0] if positive else 0, negative[0] if negative else 0
        require(a != b, "distinct difference nodes")
        rows.append({"coefficient": coefficient, "rhs": ieee64(words[0]), "a": a, "b": b,
                     "source": {"world": world, "row": index,
                                "row_sha256": hashlib.sha256(raw).hexdigest()}})
    return rows


def verify_case(case, rows, name, clearance):
    require(case["name"] == name and rational(case["clearance"]) == clearance,
            "fixed case and clearance order")
    require(case["original_rows"] == len(rows), "case complete original rows")
    require(case["status"] == "EXACT_BIAS_FAMILY_INFEASIBLE" and
            case["global_Q147_infeasibility_claimed"] is False and
            case["new_checkpoint_created"] is False, "restricted conclusion scope")
    require(case["family"] == "only original three Q output biases; all other original parameters fixed",
            "original family")
    pair_keys = sorted({(row["a"], row["b"]) for row in rows})
    edges = case["collapsed_edges"]
    require(len(edges) == len(pair_keys), "complete collapsed family")
    verified = []
    max_source_checks = 0
    for edge, key in zip(edges, pair_keys):
        require((edge["a"], edge["b"]) == key, "native difference edge order")
        matching = [row for row in rows if (row["a"], row["b"]) == key]
        maximum = max(row["rhs"] for row in matching)
        maxima = [row for row in matching if row["rhs"] == maximum]
        coefficient = maxima[0]["coefficient"]
        require(all(row["coefficient"] == coefficient for row in matching), "same bias projection")
        require([rational(v) for v in edge["coefficients"]] == list(coefficient),
                "saved coefficient vector matches original bytes")
        require(rational(edge["rhs"]) == maximum + clearance, "max RHS plus fixed clearance")
        require(edge["max_sources"] == [row["source"] for row in maxima],
                "every maximizing original row and its complete byte hash")
        max_source_checks += len(maxima)
        verified.append((coefficient, maximum + clearance, maxima[0]["source"]))
    cert = case["farkas_positive_cycle"]
    indices, nodes = cert["edge_indices"], cert["potential_nodes"]
    require(2 <= len(indices) <= 4 and len(set(indices)) == len(indices), "saved cycle extent")
    require(len(nodes) == len(indices) == len(cert["multipliers"]) and
            len(set(nodes)) == len(nodes) and all(type(n) is int and 0 <= n < 4 for n in nodes),
            "cycle nodes")
    coefficients = [Fraction(0) for _ in range(3)]
    rhs = Fraction(0)
    sources = []
    multipliers = [rational(v) for v in cert["multipliers"]]
    require(all(v >= 0 for v in multipliers) and any(v > 0 for v in multipliers),
            "nonnegative nonzero certificate direction")
    for k, (index, multiplier) in enumerate(zip(indices, multipliers)):
        require(type(index) is int and 0 <= index < len(edges), "saved edge index")
        require((edges[index]["a"], edges[index]["b"]) ==
                (nodes[(k + 1) % len(nodes)], nodes[k]), "actual cycle incidence")
        c, b, source = verified[index]
        coefficients = [s + multiplier * x for s, x in zip(coefficients, c)]
        rhs += multiplier * b
        sources.append(source)
    require(coefficients == [0, 0, 0], "exact zero weighted bias coefficients")
    require([rational(x) for x in cert["coefficient_sum"]] == coefficients,
            "saved coefficient sum")
    require(rhs > 0 and rational(cert["strict_positive_rhs_sum"]) == rhs,
            "strict positive exact weighted RHS")
    return {"name": name, "clearance": record(clearance), "original_rows": len(rows),
            "collapsed_edges_checked": len(edges), "max_source_rows_checked": max_source_checks,
            "selected_original_rows": sources, "multipliers": cert["multipliers"],
            "coefficient_sum": [record(x) for x in coefficients], "rhs_sum": record(rhs),
            "rhs_sum_float_descriptive_only": float(rhs), "verified": True}


def main():
    require(sys.flags.optimize == 0, "optimized assertions unsupported")
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    raw_protocol = Path(args.protocol).read_bytes()
    protocol = json.loads(raw_protocol)
    require(protocol["status"] == "FROZEN_ROOT_AUTHORIZED", "frozen independent protocol")
    require(identity(Path(__file__).read_bytes()) == protocol["checker"], "checker identity")
    retained = {p: load_bound(p, pin) for p, pin in protocol["inputs"].items()}
    original = json.loads(retained[protocol["retained_result_path"]])
    old_protocol = json.loads(retained[protocol["original_protocol_path"]])
    require(original["inputs"] == old_protocol["inputs"] == protocol["original_input_pins"],
            "original input identity chain")
    require(original["source"] == identity(retained[protocol["original_source_path"]]) and
            original["protocol"] == identity(retained[protocol["original_protocol_path"]]),
            "actual producer source/protocol identity")
    require(original["successful_cost_gate_passed"] is False and
            original["status"] == "COMPLETE_CASES_RESOURCE_GATE_FAILED", "original failure retained")
    require(original["work"]["active_subsets_examined"] == 0, "saved zero active-set claim")
    model = json.loads(retained[protocol["model_path"]])["network"]
    require(len(model["w2"]) == 4 and len(model["b2"]) == 4 and
            all(len(row) == 48 for row in model["w2"]), "original four affine49 layout")
    rows = {world: parse_wire(world, retained[path]) for world, path in protocol["world_wires"].items()}
    require([len(rows[x]) for x in ("IID_000", "IID_001")] == [256, 168], "fixed two extents")
    require(len(original["cases"]) == 6, "all six retained cases")
    cases = []
    for name, worlds in (("IID_000", ["IID_000"]), ("IID_001", ["IID_001"]),
                         ("BOTH_ORIGINAL_GOALS", ["IID_000", "IID_001"])):
        group = [row for world in worlds for row in rows[world]]
        for clearance in (Fraction(0), Fraction(1, 1 << 30)):
            cases.append(verify_case(original["cases"][len(cases)], group, name, clearance))
    for path, expected in protocol["inputs"].items():
        load_bound(path, expected)
    result = {"schema": "hepta.three-bias.independent-cycle-peer.v1", "status": "PASS",
              "protocol": identity(raw_protocol), "source": protocol["checker"],
              "original_result": protocol["inputs"][protocol["retained_result_path"]],
              "original_executor_status": original["status"],
              "original_executor_promoted_to_pass": False, "original_first_attempt_cost_unknown": True,
              "cases": cases, "work": {"complete_original_rows_decoded": 424,
                  "retained_cases_verified": 6, "new_cycles_searched": 0, "new_optimization": 0,
                  "new_neural_RN_DP": 0, "new_checkpoints": 0},
              "scope": "Exact infeasibility of retained compiled INNER rows restricted to three original Q biases; not all safe policies, all Q147 edits, or an execution-quality acceptance."}
    data = (json.dumps(result, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode()
    with Path(args.output).open("xb") as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    require(Path(args.output).read_bytes() == data, "complete result readback")
    print(json.dumps({"status": result["status"], "result": identity(data), "work": result["work"]}), flush=True)


if __name__ == "__main__":
    main()
