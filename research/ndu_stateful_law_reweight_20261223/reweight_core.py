"""Exact saved-path reweighting; no model, codec, targets, or optimizer imports."""
from fractions import Fraction as F
import hashlib
import json
import math
import struct

STAGES = ("before", "after")
FAMILIES = ("m16", "continuous_floor", "m256")
MODES = ("text", "image", "audio", "video")
PROFILE = "stateful-f64-count16-actual-two-step-v1"
PRICES = (F(1, 8), F(1, 32), (F(1, 64), F(1, 32), F(1, 32), F(1, 16)), F(1, 256))


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def parse(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            need(k not in out, "Duplicate JSON key")
            out[k] = v
        return out
    def bad(value):
        raise ValueError("Nonfinite JSON number: " + value)
    def floating(value):
        result = float(value)
        need(math.isfinite(result), "Finite JSON float")
        return result
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad, parse_float=floating)


def rat(value):
    need(type(value) is list and len(value) == 2, "Rational pair")
    need(all(type(x) is str and len(x) <= 128 for x in value), "Bounded decimal pair")
    n, d = map(int, value)
    need(str(n) == value[0] and str(d) == value[1] and d > 0, "Canonical rational integers")
    result = F(n, d)
    need(result.numerator == n and result.denominator == d, "Reduced rational pair")
    return result


def pair(value):
    need(type(value) is F and max(value.numerator.bit_length(), value.denominator.bit_length()) <= 8192,
         "Bounded final rational serialization")
    return [str(value.numerator), str(value.denominator)]


def exact(value):
    if type(value) is F:
        return pair(value)
    if isinstance(value, (list, tuple)):
        return [exact(x) for x in value]
    if isinstance(value, dict):
        return {k: exact(v) for k, v in value.items()}
    return value


def f64(value):
    need(type(value) is float and math.isfinite(value), "Finite binary64 result")
    return {"value": value, "hex_le": struct.pack("<d", value).hex(),
            "represented_exact": pair(F.from_float(value))}


def word_hex(value, code, count):
    need(type(value) is str and len(value) == count * struct.calcsize(code) * 2,
         "Complete fixed-size floating words")
    raw = bytes.fromhex(value)
    need(raw.hex() == value, "Canonical lowercase floating hex")
    values = struct.unpack("<" + str(count) + code, raw)
    need(all(math.isfinite(x) for x in values), "Finite stored floating words")
    return raw, values


def lr(probabilities, total, floor):
    residual = total - 5 * floor
    need(residual > 0 and sum(probabilities, F(0)) == 1, "Fixed floor and unit probabilities")
    quotas = [residual * p for p in probabilities]
    allocations = [q.numerator // q.denominator for q in quotas]
    left = residual - sum(allocations)
    order = sorted(range(5), key=lambda i: (-(quotas[i] - allocations[i]), i))
    need(0 <= left < 5, "Largest-remainder allocation bound")
    remainders = tuple(quotas[i] - allocations[i] for i in range(5))
    for i in order[:left]:
        allocations[i] += 1
    counts = tuple(x + floor for x in allocations)
    need(sum(counts) == total and min(counts) >= floor, "Exact fixed-floor count law")
    return counts, {"residual_total": residual, "quotas": quotas,
                    "remainders": remainders, "tie_order": order, "awarded": order[:left]}


def node_laws(node, stage):
    raw, values = word_hex(node["policy_f32_le_hex"], "f", 5)
    need(all(0 < x <= 1 for x in values), "Positive finite represented F32 policy")
    words = tuple(F.from_float(x) for x in values)
    total = sum(words, F(0))
    p = tuple(x / total for x in words)
    need(tuple(rat(x) for x in node["normalized_represented_probabilities"]) == p,
         "Exact normalization of five original F32 words")
    n16, detail16 = lr(p, 16, 1)
    need(type(node["integer_counts"]) is list and
         all(type(x) is int for x in node["integer_counts"]) and
         tuple(node["integer_counts"]) == n16, "Original M16 largest-remainder counts")
    need(n16 == ((4, 3, 3, 3, 3) if stage == "before" else (3, 3, 3, 3, 4)),
         "Observed fixed before/after count pattern must actually hold at every node")
    center = tuple(F(1, 16) + F(11, 16) * x for x in p)
    n256, detail256 = lr(p, 256, 16)
    laws = {"m16": tuple(F(x, 16) for x in n16), "continuous_floor": center,
            "m256": tuple(F(x, 256) for x in n256)}
    need(all(sum(v, F(0)) == 1 and min(v) >= F(1, 16) for v in laws.values()),
         "All three fixed families preserve the 1/16 action floor")
    report = {"index": node["index"], "public_key_sha256": node["state"]["public_key_sha256"],
              "policy_words_sha256": sha(raw), "policy_f32_le_hex": raw.hex(),
              "represented_sum": total, "normalized_p": p, "laws": laws,
              "m16_counts": n16, "m256_counts": n256,
              "m16_rounding": detail16, "m256_rounding": detail256,
              "m16_minus_center": tuple(laws["m16"][i] - center[i] for i in range(5)),
              "m256_minus_center": tuple(laws["m256"][i] - center[i] for i in range(5))}
    return laws, report


def fee(path, depth):
    initial, transition, emissions, stop = PRICES
    if depth == 0:
        need(path == (4,), "Root STOP path")
        actions = ()
    elif depth == 1:
        need(len(path) == 3 and path[0] in range(4) and path[1] in (-1, 1) and path[2] == 4,
             "Child STOP path")
        actions = path[:1]
    else:
        need(depth == 2 and len(path) == 4 and path[0] in range(4) and path[2] in range(4)
             and path[1] in (-1, 1) and path[3] in (-1, 1), "Full refinement path")
        actions = path[::2]
    result = initial + sum((emissions[a] for a in actions), F(0))
    result += transition if depth >= 1 else 0
    result += stop if depth < 2 else 0
    need(F.from_float(float(result)) == result, "These fixed whole-path fees are exactly binary64")
    return result


def flow(edges, node_probabilities):
    need(len(edges) == 81 and len(node_probabilities) == 9, "Complete fixed topology")
    occupancy = [F(0)] * 9
    occupancy[0] = F(1)
    leaves = [F(0)] * 73
    ledger = []
    for node in range(9):
        law = node_probabilities[node]
        need(len(law) == 5 and min(law) >= F(1, 16) and sum(law, F(0)) == 1, "Admitted law")
        outgoing = [e for e in edges if e["source_node"] == node]
        need(len(outgoing) == 9, "Five actions with two non-STOP kernel atoms")
        conditional = F(0)
        for e in outgoing:
            q = law[e["action"]] / e["kernel_denominator"]
            amount = occupancy[node] * q
            conditional += q
            child, terminal = e["child_node"], e["terminal_leaf"]
            if child is None:
                leaves[terminal] += amount
            else:
                need(node < child < 9 and terminal is None, "Forward-only finite topology")
                occupancy[child] += amount
            ledger.append({"source_node": node, "action": e["action"],
                           "kernel_index": e["kernel_index"], "child_node": child,
                           "terminal_leaf": terminal, "conditional_probability": q,
                           "joint_edge_probability": amount})
        need(conditional == 1, "Every node conditional mass one")
    need(sum(leaves, F(0)) == 1 and min(leaves) > 0, "Complete positive terminal mass")
    return tuple(leaves), tuple(occupancy), ledger


def expectation(tree, probabilities):
    rows = tree["rows"]
    need(len(rows) == len(probabilities) == 73, "All original scored leaves")
    names = ("joint_quality", "fee", "net_reward", "all_payloads_valid_probability",
             "text_valid_nonempty_probability", "explicit_STOP_probability", "refinement_depth")
    result = {name: F(0) for name in names}
    result["modal_quality"] = [F(0)] * 4
    result["depth_probabilities"] = [F(0)] * 3
    for q, row in zip(probabilities, rows):
        for name in names:
            result[name] += q * row[name]
        for m in range(4):
            result["modal_quality"][m] += q * row["modal_quality"][m]
        result["depth_probabilities"][row["depth"]] += q
    need(sum(result["depth_probabilities"], F(0)) == 1, "Depth partition")
    return result


def ce(rewards, probabilities):
    need(len(rewards) == len(probabilities) and sum(probabilities, F(0)) == 1,
         "Exact normalized finite law for CE")
    need(all(F(-1) <= r <= 1 for r in rewards) and all(p > 0 for p in probabilities),
         "Fixed bounded rewards and strictly positive support")
    exponents = [-float(r) for r in rewards]
    center = max(exponents)
    terms = [float(p) * math.exp(x - center) for p, x in zip(probabilities, exponents)]
    total = math.fsum(terms)
    need(math.isfinite(total) and total > 0, "Stable finite positive partition")
    return -(center + math.log(total))


def average(values):
    first = values[0]
    if isinstance(first, dict):
        need(all(set(x) == set(first) for x in values), "Same expectation fields")
        return {k: average([x[k] for x in values]) for k in first}
    if isinstance(first, (tuple, list)):
        need(all(len(x) == len(first) for x in values), "Same metric shape")
        return [average([x[i] for x in values]) for i in range(len(first))]
    need(all(type(x) is F for x in values), "Exact fixed-cohort mean")
    return sum(values, F(0)) / len(values)


def shapley(cells):
    """Use exact rationals, including represented binary64 CE words."""
    a, b, c, d = (cells[x] for x in ("before_before", "before_after", "after_before", "after_after"))
    if isinstance(a, dict):
        need(all(set(v) == set(a) for v in (b, c, d)), "Four identical metric schemas")
        return {k: shapley({n: cells[n][k] for n in cells}) for k in a}
    if isinstance(a, (tuple, list)):
        return [shapley({n: cells[n][i] for n in cells}) for i in range(len(a))]
    need(all(type(x) is F for x in (a, b, c, d)), "Exact or represented-exact metric scalars")
    law = ((b - a) + (d - c)) / 2
    payload = ((c - a) + (d - b)) / 2
    need(law + payload == d - a, "Exact symmetric Shapley efficiency")
    return {"after_minus_before": d - a, "law": law, "payload_and_feedback": payload,
            "law_first": b - a, "law_second": d - c,
            "payload_first": c - a, "payload_second": d - b, "interaction": d - c - b + a}
