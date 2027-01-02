"""Fixed saved-only IDEAL witness transfer; source-only until Root admission.
No LP/KKT/model import, no candidate, no feature recomputation, no RNG.
The old stationarity identity is inherited from the fixed saved CHECK, not rerun.
No module-level Fraction construction. A separately reviewed owner must persist output.
"""
import hashlib
import json
import math
import os
import stat
import time
from fractions import Fraction

IDENTITIES = {
    "check": (487837, "edad7019c68a1220762173e4009a4e1a4f3ebdc1155da218c0c2152a1302d3b0"),
    "truth": (189963, "d1a8c70a8602d5ca262b63b427494da912d712a6489dda40513ee9072948de66"),
    "projection": (13510, "32110159b4bc18ac64a62bdb2743a39aaea71ba6b12b2c1ad76ba73af68508c5"),
}
SUPPORT = (1, 2, 3, 8, 11, 27, 34, 157, 173, 190, 215, 233, 400)
PAIRS = ((157, 24220046, 24220047), (215, 24220104, 24220105))
DOMAIN_SHA = "3b075bc9b6d7465d97627c7b191fadef89410ae53649c31b41890a38df74c22e"

def need(ok, code):
    if not ok:
        raise ValueError(code)

class Arithmetic:
    def __init__(self, deadline):
        need(type(deadline) is float and math.isfinite(deadline), "FINITE_OWNER_DEADLINE")
        self.deadline = deadline
        self.counts = {}

    def mark(self, key, count=1):
        self.counts[key] = self.counts.get(key, 0) + count

    def due(self):
        if time.monotonic() >= self.deadline:
            raise TimeoutError("SAVED_TRANSFER_DEADLINE")

    def bound(self, value, initial=False):
        self.due()
        need(type(value) is Fraction, "EXACT_FRACTION")
        cap = 32768 if initial else 131072
        need(abs(value.numerator).bit_length() <= cap and value.denominator.bit_length() <= cap,
             "RATIONAL_BIT_LIMIT")
        return value

    def decode(self, obj):
        self.due()
        need(type(obj) is dict and set(obj) == {"numerator", "denominator"}, "RATIONAL_SCHEMA")
        n, d = obj["numerator"], obj["denominator"]
        need(type(n) is str and type(d) is str and 0 < len(n) <= 10000 and 0 < len(d) <= 10000,
             "DECIMAL_LENGTH")
        an = n[1:] if n.startswith("-") else n
        need(an and an.isascii() and an.isdecimal() and d.isascii() and d.isdecimal(),
             "DECIMAL_ASCII")
        ni, di = int(n), int(d)
        need(di > 0 and str(ni) == n and str(di) == d, "CANONICAL_INTEGER_STRINGS")
        need(abs(ni).bit_length() <= 32768 and di.bit_length() <= 32768, "INPUT_BIT_LIMIT")
        value = self.bound(Fraction(ni, di), True)
        need(str(value.numerator) == n and str(value.denominator) == d, "REDUCED_RATIONAL")
        self.mark("rational_cells_decoded")
        return value

    def add(self, a, b):
        self.mark("instrumented_additions")
        return self.bound(a + b)

    def sub(self, a, b):
        self.mark("instrumented_subtractions")
        return self.bound(a - b)

    def mul(self, a, b):
        self.mark("instrumented_products")
        return self.bound(a * b)

    def div(self, a, b):
        need(b > 0, "POSITIVE_COST_DIVISOR")
        self.mark("instrumented_divisions")
        return self.bound(a / b)

def _no_float(token):
    raise ValueError("NO_JSON_FLOAT")

def _object(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "DUPLICATE_JSON_KEY")
        out[key] = value
    return out

def read_verified(path, kind, ar):
    """Exact original bytes only; caller supplies three already saved local paths."""
    ar.due()
    expected_bytes, expected_sha = IDENTITIES[kind]
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size == expected_bytes, "ORIGINAL_FILE_SHAPE")
        chunks, remaining = [], expected_bytes + 1
        while remaining:
            ar.due()
            part = os.read(fd, min(65536, remaining))
            if not part:
                break
            chunks.append(part)
            remaining -= len(part)
        after = os.fstat(fd)
    finally:
        os.close(fd)
    raw = b"".join(chunks)
    before_id = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
    after_id = (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
    need(before_id == after_id and len(raw) == expected_bytes, "ORIGINAL_CHANGED_DURING_READ")
    need(hashlib.sha256(raw).hexdigest() == expected_sha, "ORIGINAL_SHA256")
    ar.mark("original_files_verified")
    ar.mark("original_bytes_read", len(raw))
    return json.loads(raw, parse_float=_no_float, parse_constant=_no_float, object_pairs_hook=_object)

def encode(value):
    if type(value) is Fraction:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if type(value) is tuple or type(value) is list:
        return [encode(v) for v in value]
    if type(value) is dict:
        return {k: encode(v) for k, v in value.items()}
    return value

def analyze_verified(paths, deadline):
    """One bounded transfer evaluation. This is not an execution/owner entry."""
    need(type(paths) is dict and set(paths) == set(IDENTITIES), "EXACT_THREE_INPUTS")
    ar = Arithmetic(deadline)
    checked = read_verified(paths["check"], "check", ar)
    truth = read_verified(paths["truth"], "truth", ar)
    projected = read_verified(paths["projection"], "projection", ar)
    need(checked["status"] == "EXACT_LP_OPTIMUM_VERIFIED" and checked["optimality_verified"] is True,
         "SAVED_EXACT_KKT_REQUIRED")
    need(checked["actual_backend_qualified"] is False, "ORIGINAL_BACKEND_SCOPE")
    need(len(checked["all_slacks"]) == 409 and len(checked["point"]) == 13, "SAVED_FULL_ROW_COUNT")
    support = checked["positive_dual_support"]
    need(tuple(s["index"] for s in support) == SUPPORT and
         all(type(s["index"]) is int for s in support), "EXACT_SAVED_SUPPORT")
    weights = {}
    for s in support:
        weight = ar.decode(s["multiplier"])
        need(weight > 0, "STRICTLY_POSITIVE_SAVED_SUPPORT")
        weights[s["index"]] = weight
        saved_slack = checked["all_slacks"][s["index"]]
        need(saved_slack == {"numerator": "0", "denominator": "1"}, "SAVED_COMPLEMENTARITY_ZERO")
    need(weights[400] == 1 and support[-1]["name"] == "truth_24020109" and
         support[-1]["origin"]["original_index"] == 109 and support[-1]["origin"]["label"] == -1,
         "SINGLE_UNIT_TRUTH_WITNESS")
    upper = ar.decode(checked["dual_upper_bound"])
    need(upper < 0 and checked["dual_upper_bound"] == checked["primal_lower_bound"] ==
         checked["point"][-1], "SAVED_NEGATIVE_OPTIMAL_BOUND")
    need(projected["source"]["sha256"] == DOMAIN_SHA and projected["source"]["bytes"] == 771029,
         "SAVED_DOMAIN_PROJECTION_ID")
    old_cost = ar.decode(projected["old_cost"])
    costs = tuple(ar.decode(x) for x in projected["cost"])
    need(len(costs) == 12 and all(c > 0 for c in costs) and old_cost >= 0, "POSITIVE_SAVED_COSTS")
    zero = Fraction(0)
    budget = ar.sub(Fraction(4), old_cost)
    need(budget >= 0, "NONNEGATIVE_REMAINING_PARENT_BUDGET")

    def support_upper(constant, vector):
        need(len(vector) == 12, "EXACT_TWELVE_VECTOR")
        ratios = tuple(ar.div(v, w) for v, w in zip(vector, costs))
        return ar.add(constant, ar.mul(budget, max((zero,) + ratios)))

    need(type(truth) is list and len(truth) == 30, "SAVED_THIRTY_TRUTHS")
    selected = {}
    for index, rid, label in ((108, 24020108, 1), (109, 24020109, -1)):
        found = [r for r in truth if r["original_index"] == index]
        need(len(found) == 1 and found[0]["row_id"] == rid and found[0]["label"] == label,
             "FROZEN_MIRROR_TRUTH_ID")
        row = found[0]
        bias = ar.mul(Fraction(label), ar.decode(row["bias"]))
        vector = tuple(ar.mul(Fraction(label), ar.decode(v)) for v in row["linear"])
        need(len(vector) == 12, "TRUTH_VECTOR_SHAPE")
        selected[index] = (bias, vector)
    delta_c = ar.sub(selected[108][0], selected[109][0])
    delta_v = tuple(ar.sub(x, y) for x, y in zip(selected[108][1], selected[109][1]))
    truth_excess = support_upper(delta_c, delta_v)
    mirror_upper = ar.add(upper, truth_excess)

    rows = projected["rows"]
    need(len(rows) == 4 and {r["origin"]["row_id"] for r in rows} ==
         {24220046, 24220047, 24220104, 24220105}, "FOUR_FROZEN_GUARDS")
    by_id = {r["origin"]["row_id"]: r for r in rows}
    transfer_terms = []
    relaxed_upper = upper
    for support_index, removed_id, retained_id in PAIRS:
        removed, retained = by_id[removed_id], by_id[retained_id]
        for rid, row in ((removed_id, removed), (retained_id, retained)):
            need(row["name"] == "protected_" + str(rid) and
                 row["origin"]["role"] == "dynamic_old_sign", "FROZEN_GUARD_NAME_ROLE")
        dc = ar.sub(ar.decode(retained["constant"]), ar.decode(removed["constant"]))
        dv = tuple(ar.sub(ar.decode(x), ar.decode(y))
                   for x, y in zip(retained["coefficients"], removed["coefficients"]))
        need(len(removed["coefficients"]) == len(retained["coefficients"]) == 12, "GUARD_VECTOR")
        rho = max(zero, support_upper(dc, dv))
        term = ar.mul(weights[support_index], rho)
        relaxed_upper = ar.add(relaxed_upper, term)
        transfer_terms.append({"removed_row_id": removed_id, "retained_mirror_row_id": retained_id,
             "support_index": support_index, "rho": rho, "weighted_rho": term,
             "constant_difference": dc, "coefficient_differences": dv})
    relaxed_mirror_upper = ar.add(relaxed_upper, truth_excess)
    ar.due()
    result = {
        "schema": "hepta.train30.saved-witness-near-mirror-transfer.v1",
        "input_identities": {k: {"bytes": v[0], "sha256": v[1]} for k, v in IDENTITIES.items()},
        "inherited_IDEAL_KKT_identity": True, "old_KKT_recomputed": False,
        "old_cost": old_cost, "remaining_budget": budget, "costs": costs,
        "original_row109_upper": upper, "truth108_minus109_budget_support": truth_excess,
        "truth108_original_domain_upper": mirror_upper,
        "truth108_excluded_in_saved_IDEAL_domain": mirror_upper < 0,
        "mirror_guard_transfer_terms": transfer_terms,
        "only_two_support_guards_deleted_row109_upper": relaxed_upper,
        "only_two_support_guards_deleted_row108_upper": relaxed_mirror_upper,
        "only_two_deleted_row109_still_excluded": relaxed_upper < 0,
        "only_two_deleted_row108_still_excluded": relaxed_mirror_upper < 0,
        "nonnegative_upper_means": "THIS_BOUND_DOES_NOT_DECIDE_REACHABILITY",
        "actual_backend_qualified": False, "actual_binary64_exclusion": None,
        "F32_candidate_generated": False, "new_LP_calls": 0, "new_KKT_calls": 0,
        "new_model_consumer_calls": 0, "new_labels": 0,
        "counts": dict(ar.counts),
        "count_scope": "Explicit decoder/arithmetic calls; Fraction internal gcd/comparison work is not an exhaustive operation count.",
    }
    return encode(result)
