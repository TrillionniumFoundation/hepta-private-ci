"""Independent signed25 row construction, physical feasibility, and full KKT.

No import from the LP proposer or signed_problem builder. The strict byte decoder
is shared and identified separately; this is not a second independent NPY reader.
"""
from fractions import Fraction
import time

WRONG_IDS = (24220006,24220007,24220046,24220047,24220064,24220065,
             24220076,24220077,24220090,24220091,24220104,24220105,
             24220112,24220113,24220120,24220121,
             24420020,24420021,24420042,24420043,24420104,24420105)

def need(ok, code):
    if not ok:
        raise ValueError(code)

class Check:
    def __init__(self, deadline, guard):
        need(type(deadline) is float and callable(guard), "CHECK_CONTROL")
        self.deadline, self.guard, self.counts = deadline, guard, {}

    def mark(self, key, count=1):
        self.counts[key] = self.counts.get(key, 0) + count

    def due(self):
        self.guard()
        if time.monotonic() >= self.deadline:
            raise TimeoutError("SIGNED_INDEPENDENT_CHECK_DEADLINE")

    def q(self, x, initial=False):
        self.due()
        need(type(x) is Fraction, "CHECK_EXACT_RATIONAL")
        bits = 32768 if initial else 131072
        need(abs(x.numerator).bit_length() <= bits and x.denominator.bit_length() <= bits,
             "CHECK_RATIONAL_BIT_LIMIT")
        return x

    def plus(self, a, b):
        self.mark("checked_additions")
        return self.q(a+b)

    def times(self, a, b):
        self.mark("checked_multiplications")
        return self.q(a*b)

    def total(self, terms):
        out = Fraction()
        for x in terms:
            out = self.plus(out, x)
        return out

    def dot(self, left, right):
        need(len(left) == len(right), "CHECK_DOT_DIMENSION")
        self.mark("checked_dot_products")
        return self.total(self.times(x,y) for x,y in zip(left,right))

def verify_problem(data, problem, check):
    need(data.get("schema") == "hepta.train30.signed12.saved-inputs.v1"
         and problem.get("schema") == "hepta.train30.signed12.absolute-cost-problem.v1",
         "INDEPENDENT_CONTRACT_SCHEMAS")
    old = data["domain_rows"]
    costs, old_cost, a0 = data["costs"], data["old_cost"], data["a0"]
    need(type(old) is tuple and len(old) == 379 and len(a0) == len(costs) == 12,
         "ORIGINAL_DOMAIN_SIZE")
    for x in a0 + costs + (old_cost,):
        check.q(x, True)
    need(all(x >= 0 for x in a0) and all(x > 0 for x in costs) and 0 <= old_cost <= 4,
         "POSITIVE_ABSOLUTE_COST_AND_ORIGINAL_ANCHOR")
    z, u = Fraction(), Fraction(1)
    for h in range(12):
        need(old[h] == {"name":"a_nonnegative_"+str(h), "constant":z,
                       "coefficients":tuple(Fraction(int(j == h)) for j in range(12)),
                       "origin":{"kind":"NONNEGATIVE_PRIMARY_TYPE","coordinate":h}},
             "CHECK_ORIGINAL_NONNEGATIVE_ROWS")
    budget = check.plus(Fraction(4), -old_cost)
    need(old[12] == {"name":"original_parent_budget", "constant":budget,
                    "coefficients":tuple(-x for x in costs),
                    "origin":{"kind":"ORIGINAL_PARENT_L1_BUDGET","budget":4}},
         "CHECK_ORIGINAL_PARENT_BUDGET")
    maximum = Fraction((2**24-1)*2**105)
    for h in range(12):
        need(old[367+h] == {"name":"finite_halfword_max_"+str(h), "constant":maximum,
                            "coefficients":tuple(Fraction(-int(j == h)) for j in range(12)),
                            "origin":{"kind":"FINITE_F32_HALFWORD_HULL","coordinate":h}},
             "CHECK_ORIGINAL_HALFWORD_HULL")

    qrows = data["joint_rows"]
    need(type(qrows) is tuple and len(qrows) == 384
         and all(type(r) is tuple and len(r) == 24 for r in qrows), "JOINT_DIMENSIONS")
    roles, ids, original_indices = {}, set(), set()
    gamma = Fraction(99,2**53-99)
    parts = {}
    for oi in range(13,367):
        r = old[oi]; origin = r["origin"]
        need(type(origin) is dict and set(origin) == {"kind","row_id","original_index","role","sign"},
             "CHECK_PROTECTION_ORIGIN_KEYS")
        rid, index, sign, role = (origin["row_id"],origin["original_index"],origin["sign"],origin["role"])
        need(origin["kind"] == "ORIGINAL_PROTECTED_TRAIN_ROW"
             and type(rid) is int and rid not in ids
             and type(index) is int and 0 <= index < 384 and index not in original_indices
             and type(sign) is int and sign in (-1,1)
             and role in ("selected_static_truth","correct_static_old_sign","dynamic_old_sign")
             and r["name"] == "protected_"+str(rid), "CHECK_PROTECTION_METADATA")
        ids.add(rid); original_indices.add(index); roles[role] = roles.get(role,0)+1
        check.q(r["constant"], True)
        need(type(r["coefficients"]) is tuple and len(r["coefficients"]) == 12,
             "CHECK_ORIGINAL_COEFFICIENT_DIMENSION")
        q = qrows[index]
        sd, risk = [], []
        for h in range(12):
            plus, minus = q[2*h], q[2*h+1]
            check.q(plus,True);check.q(minus,True)
            need(plus >= 0 and minus >= 0, "NONNEGATIVE_SAVED_Q")
            directional = check.times(Fraction(sign),check.plus(plus,-minus))
            error = check.times(gamma,check.plus(plus,minus))
            need(check.plus(directional,-error) == r["coefficients"][h],
                 "INDEPENDENT_ORIGINAL_Q_GUARD_IDENTITY")
            sd.append(directional);risk.append(error)
            check.mark("original_guard_coefficient_identities_checked")
        parts[oi] = (tuple(sd),tuple(risk))
    need(roles == {"selected_static_truth":8,"correct_static_old_sign":90,"dynamic_old_sign":256},
         "CHECK_ORIGINAL_ROLE_COUNTS")
    removed = tuple(i for i in range(13,367) if old[i]["origin"]["row_id"] in WRONG_IDS)
    retained = tuple(i for i in range(13,367) if i not in set(removed))
    need(len(set(WRONG_IDS)) == len(removed) == 22 and len(retained) == 332
         and {old[i]["origin"]["row_id"] for i in removed} == set(WRONG_IDS)
         and all(old[i]["origin"]["role"] == "dynamic_old_sign" for i in removed),
         "ONLY_PREDECLARED_WRONG22_REMOVED")
    original_slacks = tuple(check.plus(r["constant"],check.dot(r["coefficients"],a0)) for r in old)
    need(all(x >= 0 for x in original_slacks), "CHECK_ORIGINAL379_ANCHOR")
    check.mark("original_anchor_slacks_checked",379)

    expected, mapping = [], []
    def row(name, constant, coefficients, origin, source_index):
        need(type(coefficients) is tuple and len(coefficients) == 25, "CHECK_EXPECTED25")
        check.q(constant,True)
        for value in coefficients:check.q(value,True)
        expected.append({"name":name,"constant":constant,"coefficients":coefficients,"origin":origin})
        mapping.append(source_index)

    for h in range(12):
        unit = tuple(Fraction(int(j == h)) for j in range(12))
        row("abs_epigraph_plus_"+str(h),z,tuple(-x for x in unit)+unit+(z,),
            {"kind":"ABS_EPIGRAPH","coordinate":h,"sense":"t_minus_a"},None)
        row("abs_epigraph_minus_"+str(h),z,unit+unit+(z,),
            {"kind":"ABS_EPIGRAPH","coordinate":h,"sense":"t_plus_a"},None)
    row("absolute_original_parent_budget",budget,(z,)*12+tuple(-v for v in costs)+(z,),
        {"kind":"ORIGINAL_PARENT_ABSOLUTE_L1_BUDGET","budget":4,"original_domain_index":12},12)
    for oi in retained:
        r = old[oi]; signed_d,risk = parts[oi]
        row(r["name"],r["constant"],signed_d+tuple(-v for v in risk)+(z,),
            {"kind":"SIGNED_ABSOLUTE_ORIGINAL_PROTECTION","original_domain_index":oi,
             "original_origin":dict(r["origin"])},oi)
    for h in range(12):
        row("absolute_halfword_max_"+str(h),maximum,
            (z,)*12+tuple(Fraction(-int(j == h)) for j in range(12))+(z,),
            {"kind":"ABSOLUTE_FINITE_F32_HALFWORD_HULL","coordinate":h,
             "original_domain_index":367+h},367+h)
    truth = data["truth_rows"]
    need(type(truth) is tuple and len(truth) == 30, "CHECK_FIXED30")
    truth_indices = set()
    for k,item in enumerate(truth):
        index,y = item["original_index"],item["label"]
        need(type(index) is int and 0 <= index < 384 and index not in truth_indices
             and type(y) is int and y in (-1,1) and item["row_id"] == 24020000+index,
             "CHECK_TRUTH_ID_LABEL")
        truth_indices.add(index)
        q = qrows[index]
        d = tuple(check.plus(q[2*h],-q[2*h+1]) for h in range(12))
        need(item["linear"] == d, "CHECK_TRUTH_JOINT_ALIGNMENT")
        check.mark("truth_joint_coefficients_checked",12)
        row("truth_"+str(item["row_id"]),check.times(Fraction(y),item["bias"]),
            tuple(check.times(Fraction(y),v) for v in d)+(z,)*12+(-u,),
            {"kind":"UNPROTECTED_TRAIN_TRUTH","model":"IDEAL","row_id":item["row_id"],
             "original_index":index,"label":y,"original_decision_index":379+k},379+k)
    need(original_indices.isdisjoint(truth_indices)
         and original_indices | truth_indices == set(range(384)), "CHECK_354_PLUS30_PARTITION")
    rows = problem["rows"]
    need(type(rows) is tuple and len(rows) == 399 and rows == tuple(expected),
         "ALL399_INDEPENDENT_ROW_EQUALITY")
    need(problem["original_index_map"] == tuple(mapping)
         and problem["retained_original_indices"] == retained
         and problem["removed_original_indices"] == removed, "INDEPENDENT_INDEX_MAPPING")
    words = data["old48_words"]
    need(type(words) is tuple and len(words) == 48
         and all(type(w) is int and 0 <= w < 2**32 for w in words)
         and problem["fixed_old48_words"] == words, "OLD48_WORD_DESCRIPTOR_BINDING")
    need(problem["costs"] == costs and problem["old_cost"] == old_cost
         and problem["maximum_absolute_a"] == maximum
         and problem["constant_gamma99"] == gamma, "INDEPENDENT_PHYSICAL_METADATA")
    margins = tuple(check.plus(r["constant"],check.dot(r["coefficients"][:12],a0))
                    for r in expected[369:])
    anchor = a0+tuple(abs(x) for x in a0)+(check.plus(min(margins),-u),)
    anchor_slacks = tuple(check.plus(r["constant"],check.dot(r["coefficients"],anchor)) for r in rows)
    need(problem["anchor"] == anchor and all(x >= 0 for x in anchor_slacks)
         and problem["anchor_slacks"] == anchor_slacks
         and problem["original379_anchor_slacks"] == original_slacks, "INDEPENDENT_FEASIBLE_ANCHOR")
    check.mark("independent_rows_constructed_and_compared",399)
    check.mark("signed_anchor_slacks_checked",399)
    check.mark("independent_problem_checks_returned")
    return {"parts":parts,"retained":retained,"removed":removed,"rows":rows,
            "anchor":anchor,"costs":costs,"old_cost":old_cost,"maximum":maximum,
            "original_rows":old}

def check_result(checked_problem, proposal, check):
    need(type(proposal) is dict and proposal.get("status") in
         ("OPTIMUM_PROPOSED","INCOMPLETE_CYCLE","INCOMPLETE_ITERATION_LIMIT"),
         "ONLY_BOUNDED_SIGNED25_RETURN")
    rows = checked_problem["rows"]
    point = proposal.get("point")
    need(type(point) is tuple and len(point) == 25 and len(rows) == 399, "EXACT25_POINT_399_ROWS")
    for x in point:check.q(x)
    slack = tuple(check.plus(r["constant"],check.dot(r["coefficients"],point)) for r in rows)
    need(all(x >= 0 for x in slack), "ALL399_LP_SLACKS")
    need(point[-1] >= checked_problem["anchor"][-1], "OBJECTIVE_NOT_BELOW_FIXED_START")
    check.mark("primal_slacks_checked",399)
    a, t, delta = point[:12], point[12:24], point[24]
    absolute = tuple(abs(x) for x in a)
    need(all(t[h] >= absolute[h] and absolute[h] <= checked_problem["maximum"] for h in range(12)),
         "ABSOLUTE_EPIGRAPH_AND_BOTH_SIDED_HULL")
    cost = check.plus(checked_problem["old_cost"],check.dot(checked_problem["costs"],absolute))
    need(cost <= 4, "TRUE_ORIGINAL_PARENT_ABSOLUTE_COST")
    physical_guards = []
    for oi in checked_problem["retained"]:
        signed_d,risk = checked_problem["parts"][oi]
        r = checked_problem["original_rows"][oi]
        value = check.plus(check.plus(r["constant"],check.dot(signed_d,a)),
                           -check.dot(risk,absolute))
        need(value >= 0, "TRUE_SIGNED_RETAINED_GUARD")
        physical_guards.append(value)
        check.mark("physical_absolute_guards_checked")
    original_affine = tuple(check.plus(r["constant"],check.dot(r["coefficients"],a))
                            for r in checked_problem["original_rows"])
    check.mark("original_affine_extension_diagnostic_rows",379)
    out = {
        "schema":"hepta.train30.signed12.independent-lp-check.v1",
        "status":proposal["status"], "point":point, "all_399_slacks":slack,
        "physical_a":a, "physical_abs_lift":absolute, "absolute_parent_cost":cost,
        "retained_original_indices":checked_problem["retained"],
        "true_signed_retained_guard_slacks":tuple(physical_guards),
        "original379_affine_extensions_diagnostic_only":original_affine,
        "original379_affine_values_are_not_the_signed_physical_contract":True,
        "primal_lower_bound":delta, "dual_upper_bound":None,
        "optimality_verified":False, "positive_dual_support":(),
        "actual_backend_qualified":False, "actual_binary64_classification_claim":None,
        "continuous_point_is_F32_field":False, "F32_materialized":False,
        "support_is_IIS_or_individually_necessary":False,
        "maximum_correct_subset_solved":False, "full_trajectory_NDU_evaluated":False,
    }
    if proposal["status"] != "OPTIMUM_PROPOSED":
        need(proposal.get("dual") == (), "NO_UNVERIFIED_DUAL_IN_INCOMPLETE_RETURN")
        return dict(out, counts=dict(check.counts))
    sparse = proposal.get("dual")
    need(type(sparse) is tuple and len(sparse) <= 25, "SPARSE_DUAL_AT_MOST25")
    multipliers = [Fraction() for _ in rows]
    seen = set()
    for pair in sparse:
        need(type(pair) is tuple and len(pair) == 2, "DUAL_PAIR")
        index, value = pair
        need(type(index) is int and 0 <= index < 399 and index not in seen,
             "DUAL_INDEX_EXACT_INT_UNIQUE")
        seen.add(index);check.q(value)
        need(value >= 0, "NONNEGATIVE_DUAL")
        multipliers[index] = value
    complementarity = tuple(check.times(v,s) for v,s in zip(multipliers,slack))
    need(all(x == 0 for x in complementarity), "ALL399_COMPLEMENTARITY")
    check.mark("complementarity_rows_checked",399)
    stationarity = tuple(check.plus(Fraction(int(j == 24)),
        check.total(check.times(multipliers[i],r["coefficients"][j])
                    for i,r in enumerate(rows))) for j in range(25))
    need(all(x == 0 for x in stationarity), "ALL25_STATIONARITY_COMPONENTS")
    check.mark("stationarity_components_checked",25)
    need(check.total(multipliers[369:]) == 1, "TRUTH_DUAL_NORMALIZATION")
    upper = check.total(check.times(v,r["constant"]) for v,r in zip(multipliers,rows))
    need(upper == delta, "EXACT_SIGNED25_PRIMAL_DUAL_EQUALITY")
    support = tuple({"index":i,"name":rows[i]["name"],"origin":rows[i]["origin"],"multiplier":v}
                    for i,v in enumerate(multipliers) if v > 0)
    check.mark("complete_KKT_checks_returned")
    return dict(out,status="EXACT_SIGNED25_OPTIMUM_VERIFIED",optimality_verified=True,
                dual_upper_bound=upper,positive_dual_support=support,
                stationarity=stationarity,counts=dict(check.counts))

def interpret(checked):
    need(type(checked) is dict and checked.get("schema") ==
         "hepta.train30.signed12.independent-lp-check.v1", "CHECKED_RESULT_REQUIRED")
    low, high = checked["primal_lower_bound"], checked["dual_upper_bound"]
    exact = checked["optimality_verified"]
    return {
        "rational_true_signed_domain_positive_margin_witness":low > 0,
        "all_thirty_IDEAL_correct_closure_excluded":exact and high < 0,
        "all_thirty_strictly_positive_IDEAL_margin_excluded":exact and high <= 0,
        "zero_optimum_requires_label_specific_zero_score_convention":exact and high == 0,
        "negative_label_accepts_zero_score":True,
        "positive_label_rejects_zero_score":True,
        "actual_binary64_exclusion":None, "actual_backend_qualified":False,
        "F32_realization_evaluated":False, "fresh_generalization_claimed":False,
        "economic_NDU_or_full_trajectory_value_claimed":False,
        "incomplete_run_is_not_infeasibility":not exact,
    }
