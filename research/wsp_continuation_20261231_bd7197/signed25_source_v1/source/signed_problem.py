"""Construct the one predeclared signed12 / absolute-cost / IDEAL-truth LP.

Arithmetic is counted by the caller-supplied exact Arithmetic object.
This module does not solve, round, score, fit, or evaluate a new label.
"""
from fractions import Fraction

def need(ok, code):
    if not ok:
        raise ValueError(code)

def build(data, ar):
    need(type(data) is dict and data.get("schema") == "hepta.train30.signed12.saved-inputs.v1",
         "SAVED_INPUT_CONTRACT")
    original, qrows, truth = data["domain_rows"], data["joint_rows"], data["truth_rows"]
    need(len(original) == 379 and len(qrows) == 384 and len(truth) == 30, "FIXED_INPUT_COUNTS")
    a0, costs, old_cost = data["a0"], data["costs"], data["old_cost"]
    retained, removed = data["retained_original_indices"], data["removed_original_indices"]
    need(len(a0) == len(costs) == 12 and len(retained) == 332 and len(removed) == 22,
         "FIXED_DOMAIN_COUNTS")
    for row in original:
        ar.q(row["constant"], True)
        for x in row["coefficients"]:
            ar.q(x, True)
    for x in a0 + costs:
        ar.q(x, True)
    ar.q(old_cost, True)
    zero, one = Fraction(), Fraction(1)
    gamma = Fraction(99, 2**53-99)
    original_slacks = tuple(ar.add(r["constant"], ar.dot(r["coefficients"], a0)) for r in original)
    need(all(x >= 0 for x in original_slacks), "ORIGINAL379_CURRENT_ANCHOR_FEASIBLE")
    ar.mark("original_anchor_slacks_checked", 379)

    guard_parts = {}
    for oi in range(13,367):
        row = original[oi]
        origin = row["origin"]
        q = qrows[origin["original_index"]]
        d = tuple(ar.add(q[2*h], -q[2*h+1]) for h in range(12))
        mass = tuple(ar.add(q[2*h], q[2*h+1]) for h in range(12))
        signed_d = tuple(ar.mul(Fraction(origin["sign"]), v) for v in d)
        risk = tuple(ar.mul(gamma, v) for v in mass)
        expected = tuple(ar.add(x, -y) for x,y in zip(signed_d,risk))
        need(expected == row["coefficients"] and all(x >= 0 for x in risk),
             "ORIGINAL354_GUARD_Q_RECONSTRUCTION")
        guard_parts[oi] = (signed_d, risk)
        ar.mark("original_guard_coefficient_identities_checked", 12)
    for item in truth:
        q = qrows[item["original_index"]]
        d = tuple(ar.add(q[2*h], -q[2*h+1]) for h in range(12))
        need(item["linear"] == d, "ORIGINAL_TRUTH_JOINT_ALIGNMENT")
        ar.mark("original_truth_joint_coefficients_checked", 12)

    rows = []
    original_map = []
    def append(name, constant, aa, tt, dd, origin, old_index):
        need(len(aa) == len(tt) == 12, "BLOCK_DIMENSIONS")
        coefficients = tuple(aa) + tuple(tt) + (dd,)
        ar.q(constant, True)
        for x in coefficients:
            ar.q(x, True)
        rows.append({"name":name, "constant":constant, "coefficients":coefficients, "origin":origin})
        original_map.append(old_index)
        ar.mark("signed25_rows_constructed")

    zeros = (zero,) * 12
    for h in range(12):
        unit = tuple(one if j == h else zero for j in range(12))
        append("abs_epigraph_plus_"+str(h), zero, tuple(-x for x in unit), unit, zero,
               {"kind":"ABS_EPIGRAPH","coordinate":h,"sense":"t_minus_a"}, None)
        append("abs_epigraph_minus_"+str(h), zero, unit, unit, zero,
               {"kind":"ABS_EPIGRAPH","coordinate":h,"sense":"t_plus_a"}, None)
    append("absolute_original_parent_budget", ar.add(Fraction(4), -old_cost),
           zeros, tuple(-x for x in costs), zero,
           {"kind":"ORIGINAL_PARENT_ABSOLUTE_L1_BUDGET","budget":4,
            "original_domain_index":12}, 12)
    for oi in retained:
        r = original[oi]
        signed_d, risk = guard_parts[oi]
        append(r["name"], r["constant"], signed_d, tuple(-x for x in risk), zero,
               {"kind":"SIGNED_ABSOLUTE_ORIGINAL_PROTECTION",
                "original_domain_index":oi, "original_origin":dict(r["origin"])}, oi)
    maximum = data["maximum_absolute_a"]
    for h in range(12):
        unit = tuple(-one if j == h else zero for j in range(12))
        append("absolute_halfword_max_"+str(h), maximum, zeros, unit, zero,
               {"kind":"ABSOLUTE_FINITE_F32_HALFWORD_HULL","coordinate":h,
                "original_domain_index":367+h}, 367+h)
    for k,item in enumerate(truth):
        y = Fraction(item["label"])
        append("truth_"+str(item["row_id"]), ar.mul(y,item["bias"]),
               tuple(ar.mul(y,v) for v in item["linear"]), zeros, -one,
               {"kind":"UNPROTECTED_TRAIN_TRUTH","model":"IDEAL",
                "row_id":item["row_id"],"original_index":item["original_index"],
                "label":item["label"],"original_decision_index":379+k}, 379+k)
    need(len(rows) == 399 and len(original_map) == 399, "SIGNED25_399_ROWS")
    need(tuple(original_map[25:357]) == retained and tuple(original_map[369:]) == tuple(range(379,409)),
         "FIXED_ROW_ORDER")
    margins = tuple(ar.add(r["constant"], ar.dot(r["coefficients"][:12], a0)) for r in rows[369:])
    delta0 = ar.add(min(margins), -one)
    anchor = tuple(a0) + tuple(abs(x) for x in a0) + (delta0,)
    slack = tuple(ar.add(r["constant"],ar.dot(r["coefficients"],anchor)) for r in rows)
    need(len(anchor) == 25 and all(x >= 0 for x in slack), "LIFTED_NONVERTEX_ANCHOR_FEASIBLE")
    need(all(x >= 1 for x in slack[369:]), "ONE_UNIT_INITIAL_TRUTH_SLACK")
    ar.mark("signed_anchor_slacks_checked", 399)
    ar.mark("problem_constructions_returned")
    return {
        "schema":"hepta.train30.signed12.absolute-cost-problem.v1",
        "rows":tuple(rows), "anchor":anchor, "original_index_map":tuple(original_map),
        "original379_anchor_slacks":original_slacks, "anchor_slacks":slack,
        "retained_original_indices":retained, "removed_original_indices":removed,
        "fixed_old48_words":data["old48_words"], "costs":costs, "old_cost":old_cost,
        "maximum_absolute_a":maximum, "constant_gamma99":gamma,
        "counts":dict(ar.counts), "actual_backend_qualified":False,
        "raw_feature_encoder_filter_or_score_called":False, "F32_materialized":False,
        "new_labels_or_targets_added":False, "full_trajectory_NDU_evaluated":False,
    }
