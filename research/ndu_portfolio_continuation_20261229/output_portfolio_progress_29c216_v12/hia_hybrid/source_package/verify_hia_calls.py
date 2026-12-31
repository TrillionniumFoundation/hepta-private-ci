"""Saved HIA-call/interval joins. No native calls, float arithmetic or square roots."""
import hashlib
import json
import re
from fractions import Fraction
from exact_saved import Rejected, need, word as dyadic

OBJECT_SHA = "fc1b9c5c7ed3e869e75bcf19eed79d802301de9cd226b9bc214e215f55609e7e"
PARENT_SHA = "26fd922f3b45704b6f47775bdc19848e044693814478b3c61199e54e05808627"
CALL_CAP = 40000
BYTE_CAP = 10 << 20
SIGN = 1 << 63
INF = 0x7ff0000000000000
QNAN = 0x7ff8000000000000
SITES = {47, 48, 51, 52, 58, 65, 69, 70, 74, 75, 163, 164, 165, 173}


def exact_int(x, maximum, label):
    need(type(x) is int and 0 <= x <= maximum, label)
    return x


def bits(s):
    need(type(s) is str and re.fullmatch(r"[0-9a-f]{16}", s) is not None, "CALL_WORD")
    return int(s, 16)


def successor(u, direction):
    magnitude = u & (SIGN - 1)
    if magnitude > INF:
        return QNAN
    if magnitude == 0:
        return 1 if direction == 1 else SIGN | 1
    if direction == 1:
        if u == INF:
            return u
        return u - 1 if u & SIGN else u + 1
    if u == SIGN | INF:
        return u
    return u + 1 if u & SIGN else u - 1


def unique(items):
    out = {}
    for k, v in items:
        need(k not in out, "CALL_DUPLICATE_KEY")
        out[k] = v
    return out


def forbidden(_):
    raise Rejected("CALL_NONINTEGER_JSON")


def verify_calls(raw, math_rows, plan):
    need(type(raw) is bytes and 1 <= len(raw) <= BYTE_CAP and raw.endswith(b"\n"),
         "CALL_STREAM_BYTES")
    lines = raw.splitlines()
    need(3 <= len(lines) <= CALL_CAP + 2, "CALL_STREAM_RECORDS")
    parsed = []
    for line in lines:
        need(0 < len(line) <= 512, "CALL_LINE_BYTES")
        row = json.loads(line, object_pairs_hook=unique, parse_float=forbidden,
                         parse_constant=forbidden)
        need(type(row) is dict, "CALL_OBJECT")
        parsed.append(row)
    need(parsed[0] == {"kind": "begin", "schema": "hepta.hia-next64.hybrid.calls.v1",
                      "object_sha256": OBJECT_SHA, "parent_c_sha256": PARENT_SHA},
         "CALL_SOURCE_HEADER")
    end = parsed[-1]
    need(set(end) == {"kind", "calls", "native_nodes", "reserved_bytes"}
         and end["kind"] == "complete", "CALL_COMPLETE")
    count = exact_int(end["calls"], CALL_CAP, "CALL_COUNT")
    exact_int(end["native_nodes"], 200000, "CALL_NATIVE_NODES")
    exact_int(end["reserved_bytes"], BYTE_CAP, "CALL_RESERVATION_TYPE")
    need(count == len(parsed) - 2 and end["reserved_bytes"] == 768 + 256 * count,
         "CALL_COMPLETE_COUNTS")
    need(math_rows[-1]["kind"] == "complete"
         and end["native_nodes"] == math_rows[-1]["nodes"], "CALL_MATH_EOF_JOIN")
    cases = plan["cases"]
    order = {c["id"]: i for i, c in enumerate(cases)}
    need(len(order) == len(cases) == 44, "CALL_FIXED_CASES")
    order[""] = -1
    pending = {}
    previous = (-1, 0)
    per_case = {c["id"]: 0 for c in cases}
    for ordinal, row in enumerate(parsed[1:-1], 1):
        need(set(row) == {"kind", "n", "case", "node", "site", "direction", "input", "output"}
             and row["kind"] == "next64", "CALL_FIELDS")
        need(exact_int(row["n"], CALL_CAP, "CALL_ORDINAL") == ordinal, "CALL_ORDER")
        case = row["case"]
        need(type(case) is str and case in order, "CALL_CASE")
        node = exact_int(row["node"], 10000, "CALL_NODE")
        site = exact_int(row["site"], 223, "CALL_SITE_TYPE")
        direction = exact_int(row["direction"], 1, "CALL_DIRECTION")
        need(site in SITES, "CALL_SOURCE_SITE")
        need(bits(row["output"]) == successor(bits(row["input"]), direction),
             "HIA_NEIGHBOR_WORD")
        rank = order[case], node
        need(rank >= previous, "CALL_GRAPH_ORDER")
        previous = rank
        key = case, node, site, direction
        need(key not in pending, "CALL_UNIQUE_SITE")
        pending[key] = row
        if case:
            per_case[case] += 1

    def take(case, node, site, direction, output=None, clamp=False):
        key = case, node, site, direction
        need(key in pending, "CALL_MISSING_SITE")
        row = pending.pop(key)
        if output is not None:
            if clamp:
                need(dyadic(output) == max(Fraction(0), dyadic(row["output"])),
                     "CALL_CLAMPED_RETURN_JOIN")
            else:
                need(output == row["output"], "CALL_RETURN_JOIN")
        return row

    env = take("", 0, 173, 1, "0000000000000001")
    need(env["n"] == 1 and env["input"] == "0000000000000000", "CALL_ENVIRONMENT")
    by_case = {c["id"]: [] for c in cases}
    for row in math_rows[1:-1]:
        need(row["case"] in by_case, "CALL_MATH_CASE")
        by_case[row["case"]].append(row)
    joined_nodes = 0
    rejected_guard_checks = 0
    for case in cases:
        name = case["id"]
        rows = by_case[name]
        if case["expected"] not in ("ACCEPT", "FULL_SUPPORT_UNPROVEN"):
            need(per_case[name] == 0, "CALL_EARLY_REJECTION")
            continue
        guards = [take(name, 0, site, direction)
                  for site, direction in ((163, 1), (164, 1), (165, 0))]
        need([r["n"] for r in guards] == list(range(guards[0]["n"], guards[0]["n"] + 3)),
             "CALL_GUARD_ORDER")
        if case["expected"] == "FULL_SUPPORT_UNPROVEN":
            w, p, m = (dyadic(r["output"]) for r in guards)
            need(w >= dyadic(case["upper"]) - dyadic(case["lower"])
                 and p >= dyadic(case["beta"]) * w and m <= 1 - p and m <= 0,
                 "CALL_CONSERVATIVE_SUPPORT_REJECTION")
            rejected_guard_checks += 1
            continue
        guard = next(r for r in rows if r["kind"] == "guard")
        for key, call in zip(("width_upper", "product_upper", "margin_lower"), guards, strict=True):
            need(guard[key] == call["output"], "CALL_GUARD_RETURN_JOIN")
        nodes = {r["id"]: r for r in rows if r["kind"] == "node"}
        for node, row in nodes.items():
            op = row["op"]
            if op in ("literal", "intersect"):
                continue
            if op in ("add", "sub", "mul", "div"):
                low_site, high_site = {"add": (47, 48), "sub": (51, 52),
                                       "mul": (58, 58), "div": (65, 65)}[op]
                take(name, node, low_site, 0, row["lo"])
                take(name, node, high_site, 1, row["hi"])
            elif op == "square":
                operand = nodes[row["a"]]
                crosses_zero = dyadic(operand["lo"]) <= 0 <= dyadic(operand["hi"])
                if crosses_zero:
                    need(dyadic(row["lo"]) == 0, "CALL_EXACT_SQUARE_ZERO")
                else:
                    take(name, node, 69, 0, row["lo"], clamp=True)
                take(name, node, 70, 1, row["hi"])
            elif op == "sqrt":
                take(name, node, 74, 0, row["lo"], clamp=True)
                take(name, node, 75, 1, row["hi"])
            else:
                raise Rejected("CALL_UNKNOWN_MATH_OP")
            joined_nodes += 1
    need(not pending, "CALL_EXTRA_OR_UNJOINED")
    return {"schema": "hepta.hia-next64.hybrid-call-review.v1", "passed": True,
            "call_trace_bytes": len(raw), "call_trace_sha256": hashlib.sha256(raw).hexdigest(),
            "native_neighbor_calls": count, "joined_arithmetic_nodes": joined_nodes,
            "all_parent_cases": len(cases), "per_case_calls": per_case,
            "environment_calls": 1, "rejected_support_guard_checks": rejected_guard_checks,
            "object_sha256": OBJECT_SHA, "parent_c_sha256": PARENT_SHA,
            "new_roots": 0, "reader_native_calls": 0, "full_Gplus_HIA": False,
            "scope": "Exact neighbor words and every use of their outputs; C/libm arithmetic remains host."}

