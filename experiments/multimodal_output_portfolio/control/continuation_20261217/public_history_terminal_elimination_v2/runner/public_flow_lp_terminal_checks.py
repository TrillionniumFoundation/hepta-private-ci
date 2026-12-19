"""Frozen analytic checks for the bounded public-flow LP; ROOT alone executes."""
import json
from fractions import Fraction as F
import public_history_floor as original
import bounded_rational_lp as lp
import public_history_flow_terminal_v2 as flow
import public_floor_lp_terminal_v2 as driver


def pair(value):
    original.need(type(value) is list and len(value) == 2 and
                  all(type(x) is str and len(x) <= 1235 for x in value), "reported pair")
    n, d = map(int, value)
    original.need(d > 0, "reported denominator")
    result = F(n, d)
    original.need(original.pair(result) == value and
                  max(abs(n).bit_length(), d.bit_length()) <= 4096, "canonical bounded pair")
    return result


def encoded(value):
    return original.canonical(value) + b"\n"


def taylor(u, budget):
    """Lagrange remainder sign: degree33 lower, degree32 upper, u=0,1,2."""
    original.need(type(u) is int and u in (0, 1, 2), "fixed analytic exponent")
    term = total = F(1)
    even = None
    for k in range(1, 34):
        budget.tick(3)
        term = term * (-u) / k
        total += term
        if k == 32:
            even = total
    return total, even


def analytic_partition(terms, budget):
    lower = upper = F(0)
    for u, weight in terms:
        lo, hi = taylor(u, budget)
        w = pair(weight)
        budget.tick(4)
        lower += w * lo
        upper += w * hi
    return lower, upper


def prepared(raw, budget):
    parsed = original.compile_input(raw, budget)
    work = {"exp_terms": 0, "exp_squares": 0, "log_terms": 0}
    return flow.build(raw, parsed, lp.Ops(budget), work)


def validate_report(result, view, budget, check):
    """Read back public rational records and independently recompute every constraint."""
    matrix, ops = view["matrix"], lp.Ops(budget)
    check("input and matrix binding", result["input_sha256"] == view["raw_sha256"] and
          result["flow"]["matrix_sha256"] == view["matrix_sha256"] and
          result["flow"]["binding"] == view["data"]["binding"] and
          result["floor_scope"] == view["data"]["floor_scope"])
    check("no provenance/NN/authority claim", not result["input_provenance_verified"] and
          not result["deployment_authority"] and not result["shared_NN_optimum_claimed"] and
          not result["original_B_gate_changed"] and not result["approximate_pruning"])
    record = result["lp"]
    check("completed expected small LP", record is not None and record["status"] in
          ("optimal_lower_problem", "infeasible_exact"))
    if record["farkas"] is not None:
        proof = record["farkas"]
        value = lp.verify_dual(matrix, tuple(map(pair, proof["v"])),
                               tuple(map(pair, proof["lambda"])), ops, farkas=True)
        check("independent Farkas readback", value == pair(proof["value"]) and value > 0)
        full = flow.lift_and_verify_dual(view, {"v": tuple(map(pair, proof["v"])),
            "lambda": tuple(map(pair, proof["lambda"])), "value": value}, ops, farkas=True)
        check("full original Farkas readback", lp.rational_json(full) == result["full_farkas"])
        check("infeasible has no upper/policy", result["discrete_feasibility"] == "infeasible" and
              result["selected"] is None and result["partition_bound"] is None)
        return
    p = record["primal"]
    vector = tuple(map(pair, p["vector"]))
    bounds = lp.verify_primal(matrix, vector, ops)
    checked_flow = flow.verify_flow(view, vector, ops)
    proof = record["dual"]
    value = lp.verify_dual(matrix, tuple(map(pair, proof["v"])),
                           tuple(map(pair, proof["lambda"])), ops)
    full = flow.lift_and_verify_dual(view, {"v": tuple(map(pair, proof["v"])),
        "lambda": tuple(map(pair, proof["lambda"])), "value": value}, ops)
    check("full original dual readback", lp.rational_json(full) == result["full_dual"])
    check("original sparse primal-dual equality", value == bounds[0] ==
          pair(proof["value"]) and tuple(map(pair, p["objective"])) == bounds)
    check("latent versus public moments", checked_flow["moments"] ==
          tuple(map(pair, result["continuous"]["moments"])))
    rounded = flow.hamilton(view, checked_flow["policy"], ops)
    check("Hamilton deterministic readback", lp.rational_json(rounded["counts"]) ==
          result["hamilton"]["counts"])
    checked = flow.check_counts(view, rounded["counts"], ops)
    check("Hamilton floor status from latent law", checked["feasible"] ==
          result["hamilton"]["floor_feasible"])
    if result["selected"] is not None:
        selected = flow.check_counts(view, result["selected"]["counts"], ops)
        lo, hi = map(pair, result["partition_bound"])
        check("independent integer upper", selected["feasible"] and hi == selected["moments"][5] and
              lo == max(F(1, 16), value) and 0 < lo <= hi <= 1)
        check("same selected moments", selected["moments"] ==
              tuple(map(pair, result["selected"]["moments"])))


def old_case(index, case, expected, budget, check, capture):
    raw = original.canonical(case["input"])
    result = driver.solve(raw, budget)
    capture.update(index=index, name=case["name"], flow_lp=result)
    if result["status"] == "unknown_resource":
        raise original.Exhausted("analytic LP did not complete within budget")
    check("LP analytic case name", case["name"] == expected["name"])
    view = prepared(raw, budget)
    validate_report(result, view, budget, check)
    # Independent existing enumerator, unchanged; not the LP or a greedy oracle.
    enumerated = original.solve(raw, budget)
    capture["original_count_oracle"] = enumerated
    if enumerated["status"] == "unknown_resource":
        raise original.Exhausted("independent enumeration resource limit")
    check("old exact table counts", enumerated["enumeration_complete"] and
          enumerated["policies_checked"] == expected["policies"] and
          enumerated["feasible_checked"] == expected["feasible"])
    check("original group count", len(view["groups"]) == expected["groups"])
    if expected["feasible"]:
        check("both domains feasible", result["discrete_feasibility"] == "feasible" and
              enumerated["feasibility"] == "feasible")
        lo, hi = map(pair, result["partition_bound"])
        ref_lo, ref_hi = analytic_partition(expected["partition"], budget)
        check("independent analytic partition and narrow interval",
              ref_lo <= lo <= hi <= ref_hi and hi - lo <= F(1, 1 << 80))
        old_lo, old_hi = map(pair, enumerated["optimal_partition"])
        check("LP/count interval agreement", max(lo, old_lo) <= min(hi, old_hi))
        check("same-law expected qualities", result["selected"]["moments"][:4] == expected["quality"])
        check("retained failure mass", result["selected"]["moments"][6] == expected["failure"])
        if "counts" in expected:
            check("analytic unique integer optimizer", result["selected"]["counts"] == expected["counts"])
    else:
        check("independent infeasibility agrees", result["discrete_feasibility"] == "infeasible" and
              enumerated["status"] == "infeasible_exact")
    return capture


def strict_case(extra, budget, check, capture):
    raw = original.canonical(extra["input"])
    expected = extra["expected"]
    result = driver.solve(raw, budget, seed_policies=[expected["predeclared_seed"]])
    capture.update(name=extra["name"], flow_lp=result)
    if result["status"] == "unknown_resource":
        raise original.Exhausted("strict-gap LP resource limit")
    view = prepared(raw, budget)
    validate_report(result, view, budget, check)
    check("continuous text probability 49/100",
          result["continuous"]["policy"][0][0] == ["49", "100"])
    check("Hamilton positive but floor fails", result["hamilton"]["counts"] ==
          [[8, 0, 0, 0, 8]] and result["hamilton"]["floor_feasible"] is False)
    check("only predeclared legal integer witness used", result["selected"]["counts"] ==
          [[7, 0, 0, 0, 9]] and result["selected"]["origin"] == "predeclared_seed_0" and
          result["selected"]["moments"][0] == ["9", "16"])
    oracle = original.solve(raw, budget)
    capture["original_count_oracle"] = oracle
    if oracle["status"] == "unknown_resource":
        raise original.Exhausted("strict-gap independent enumeration resource limit")
    check("independent complete integer search", oracle["policies_checked"] == 15 and
          oracle["feasible_checked"] == 7 and oracle["enumeration_complete"] and
          [row["counts"] for row in oracle["selected_public_policy"]] == [[7, 0, 0, 0, 9]])
    lo, hi = map(pair, result["partition_bound"])
    selected_lo = pair(result["selected"]["moments"][4])
    continuous_hi = pair(result["continuous"]["moments"][5])
    check("strict relaxation gap remains", selected_lo > continuous_hi and hi > lo)
    e1, e2 = taylor(1, budget), taylor(2, budget)
    gap_lo, gap_hi = F(21, 400) * (e1[0] - e2[1]), F(21, 400) * (e1[1] - e2[0])
    check("independent strict gap enclosure", gap_lo > 0 and
          gap_lo <= hi - lo <= gap_hi)
    # A manually derived dual, independent of simplex basis/tableau.
    c_text = view["collapsed"][("61", (0, "78"))][4]
    c_stop = view["collapsed"][("61", (4, "78"))][4]
    v = (c_text,) * len(view["matrix"].equal)
    lam = (F(0), F(0), c_stop - c_text, F(0), F(0), F(0))
    dual = lp.verify_dual(view["matrix"], v, lam, lp.Ops(budget))
    check("independent closed-form dual", dual == F(49, 100) * c_text + F(51, 100) * c_stop)
    lifted = flow.lift_and_verify_dual(view, {"v": v, "lambda": lam, "value": dual}, lp.Ops(budget))
    check("strict-gap hand dual lifts to five original columns",
          lifted["value"] == dual and lifted["full_original_columns_checked"] == 5)
    capture.update(gap_analytic_bounds=[original.pair(gap_lo), original.pair(gap_hi)],
                   hand_dual_lower=original.pair(dual))
    return capture


def generic_cases(budget, check, capture):
    """Independent tiny LPs with manually known optima/signs, including redundant rows."""
    ops = lp.Ops(budget)
    cases = [
        ("positive_inequality", lp.Matrix(1, (), ((((0, F(1)),), F(2)),), (F(1),), (F(1),)),
         F(2), (F(2),)),
        ("negative_rhs", lp.Matrix(1, ((((0, F(-1)),), F(-1)),), (), (F(1),), (F(1),)),
         F(1), (F(1),)),
        ("redundant_zero_rhs", lp.Matrix(2,
         ((((0, F(1)), (1, F(1))), F(1)), (((0, F(2)), (1, F(2))), F(2))),
         ((((0, F(1)),), F(0)),), (F(1), F(0)), (F(1), F(0))),
         F(0), (F(0), F(1))),
    ]
    for name, matrix, gold, vector in cases:
        record = lp.solve(matrix, ops)
        capture.append({"name": name, "result": lp.rational_json(record)})
        if record["status"] == "unknown_resource":
            raise original.Exhausted("generic analytic LP resource limit")
        check(name + ": expected exact optimum", record["status"] == "optimal_lower_problem" and
              record["primal"]["vector"] == vector and record["dual"]["value"] == gold)
        check(name + ": independently recomputed primal",
              lp.verify_primal(matrix, vector, ops)[0] == gold)
        dual = record["dual"]
        check(name + ": independently recomputed dual",
              lp.verify_dual(matrix, dual["v"], dual["lambda"], ops) == gold)
    impossible = lp.Matrix(1, ((((0, F(1)),), F(0)),),
                           ((((0, F(1)),), F(1)),), (F(1),), (F(1),))
    manual = lp.verify_dual(impossible, (F(-1),), (F(1),), ops, farkas=True)
    record = lp.solve(impossible, ops)
    capture.append({"name": "manual_Farkas", "result": lp.rational_json(record)})
    check("manual sign-checked Farkas equals one",
          manual == 1 and record["status"] == "infeasible_exact")
    test_matrix = cases[0][1]
    bad = [
        ("negative_primal", lambda: lp.verify_primal(test_matrix, (F(-1),), ops)),
        ("infeasible_primal", lambda: lp.verify_primal(test_matrix, (F(0),), ops)),
        ("wrong_dimension", lambda: lp.verify_primal(test_matrix, (), ops)),
        ("boolean_primal", lambda: lp.verify_primal(test_matrix, (True,), ops)),
        ("floating_primal", lambda: lp.verify_primal(test_matrix, (2.0,), ops)),
        ("negative_lambda", lambda: lp.verify_dual(test_matrix, (), (F(-1),), ops)),
        ("dual_column_violation", lambda: lp.verify_dual(test_matrix, (), (F(2),), ops)),
        ("dual_wrong_dimension", lambda: lp.verify_dual(test_matrix, (), (), ops)),
        ("zero_Farkas", lambda: lp.verify_dual(test_matrix, (), (F(0),), ops, farkas=True)),
        ("false_Farkas", lambda: lp.verify_dual(test_matrix, (), (F(1),), ops, farkas=True)),
    ]
    for name, operation in bad:
        rejected = False
        try:
            operation()
        except original.Invalid:
            rejected = True
        capture.append({"name": name, "rejected": rejected})
        check("malformed result rejected: " + name, rejected)


def unknown_cases(fixtures, budget, check, capture):
    ops = lp.Ops(budget)
    matrix = lp.Matrix(2, ((((0, F(1)), (1, F(1))), F(1)),), (),
                       (F(1), F(0)), (F(1), F(0)))
    result = lp.solve(matrix, ops, pivot_cap=1)
    capture["phase_two_pivot_cap"] = lp.rational_json(result)
    check("phase-II stop retains a checked Phase-I primal",
          result["status"] == "unknown_resource" and result["primal"] is not None and
          result["primal"]["vector"] == (F(1), F(0)) and result["dual"] is None and
          result["farkas"] is None)
    check("retained primal independently feasible",
          lp.verify_primal(matrix, result["primal"]["vector"], ops) == (F(1), F(1)))
    zero_budget = original.Budget(seconds=45, max_work=0)
    zero_budget.deadline = budget.deadline
    empty = driver.solve(original.canonical(fixtures[0]["input"]), zero_budget)
    capture["zero_work"] = empty
    check("zero-work retains no fabricated bound", empty["status"] == "unknown_resource" and
          not empty["input_validated"] and empty["partition_bound"] is None and
          empty["verified_partition_lower"] is None)
    dimensions = lp.Matrix(97, (((), F(0)),), (), (F(0),) * 97, (F(0),) * 97)
    bits = lp.Matrix(1, ((((0, F(1 << lp.MAX_BITS)),), F(0)),), (), (F(0),), (F(0),))
    cells = lp.Matrix(96, (), (((), F(0)),) * 160, (F(0),) * 96, (F(0),) * 96)
    for name, candidate in (("variable_cap", dimensions), ("bit_cap", bits), ("cell_cap", cells)):
        result = lp.solve(candidate, ops)
        capture[name] = lp.rational_json(result)
        check(name + " is unknown, not infeasible", result["status"] == "unknown_resource" and
              result["farkas"] is None and not result["optimal_lower_problem"])

def rejection_inputs(fixtures):
    base = fixtures[0]["input"]

    def clone():
        return json.loads(json.dumps(base))
    rows = [("duplicate_key", b'{"schema":"a","schema":"b"}')]
    value = clone()
    value["eta"] = [1.0, 1]
    rows.append(("float", encoded(value)))
    value = clone()
    value["nodes"][1]["reward_q32_raw"] = True
    rows.append(("boolean_reward", encoded(value)))
    value = clone()
    value["floor"][0] = ["-1", "1"]
    rows.append(("negative_floor", encoded(value)))
    value = clone()
    del value["floor"]
    rows.append(("missing_floor", encoded(value)))
    value = clone()
    value["nodes"][1]["qualities"][0] = None
    rows.append(("null_quality", encoded(value)))
    value = clone()
    value["roots"][0]["weight"] = ["1", "2"]
    rows.append(("root_probability_sum", encoded(value)))
    value = clone()
    value["nodes"][0]["branches"].pop()
    rows.append(("missing_legal_action", encoded(value)))
    value = clone()
    value["nodes"][0]["complete"] = [False] * 4
    rows.append(("illegal_stop", encoded(value)))
    value = json.loads(json.dumps(fixtures[2]["input"]))
    value["nodes"][3]["complete"] = [False] * 4
    rows.append(("indistinguishable_menu_mismatch", encoded(value)))
    value = clone()
    value["nodes"][0]["branches"][0]["outcomes"][0]["next"] = 0
    rows.append(("latent_cycle", encoded(value)))
    value = clone()
    value["nodes"].append(value["nodes"][1].copy())
    rows.append(("unreachable_node", encoded(value)))
    return rows



def reject_cases(fixtures, budget, check, capture):
    for name, raw in rejection_inputs(fixtures):
        result = driver.solve(raw, budget)
        capture.append({"name": name, "result": result})
        if result["status"] == "unknown_resource":
            raise original.Exhausted("rejection suite shared budget")
        check("original parser rejects " + name, result["status"] == "rejected_input" and
              result["partition_bound"] is None and result["selected"] is None)
    check("twelve original domain rejections", len(capture) == 12)


def shared_scope_checks(fixtures, extra, budget, check, capture):
    # Do not compare incidental count tables for nonunique old cases 4, 6, 8.
    hidden = prepared(original.canonical(fixtures[2]["input"]), budget)
    observed = prepared(original.canonical(fixtures[3]["input"]), budget)
    check("alias raw-history sharing", len(hidden["groups"]) == 1 and len(observed["groups"]) == 2)
    check("reference posterior retains hidden roots",
          len(hidden["buckets"][("61",)]) == 2 and hidden["reference"][("61",)] == 1)
    base = prepared(original.canonical(fixtures[0]["input"]), budget)
    stricter = prepared(original.canonical(extra["input"]), budget)
    original_counts = ((8, 0, 0, 0, 8),)
    old_ok = flow.check_counts(base, original_counts, lp.Ops(budget))
    new_ok = flow.check_counts(stricter, original_counts, lp.Ops(budget))
    check("same counts cannot move an upper bound across floors", old_ok["feasible"] and
          not new_ok["feasible"] and base["raw_sha256"] != stricter["raw_sha256"] and
          base["matrix_sha256"] != stricter["matrix_sha256"])
    capture.update(hidden_groups=1, observed_groups=2, old_floor_feasible=old_ok["feasible"],
                   new_floor_feasible=new_ok["feasible"],
                   same_count_original_input_sha256=base["raw_sha256"],
                   different_floor_input_sha256=stricter["raw_sha256"])


def hamilton_cases(fixtures, budget, check, capture):
    ops = lp.Ops(budget)
    singleton = prepared(original.canonical(fixtures[7]["input"]), budget)
    binary = prepared(original.canonical(fixtures[0]["input"]), budget)
    five = prepared(original.canonical(fixtures[8]["input"]), budget)
    cases = [
        ("K1", singleton, ((F(1), F(0), F(0), F(0), F(0)),),
         ((16, 0, 0, 0, 0),), F(0)),
        ("K2_tie", binary, ((F(15, 32), F(0), F(0), F(0), F(17, 32)),),
         ((8, 0, 0, 0, 8),), F(1, 32)),
        ("K5_sharp", five, ((F(3, 20), F(17, 80), F(17, 80), F(17, 80), F(17, 80)),),
         ((3, 4, 3, 3, 3),), F(3, 40)),
    ]
    for name, view, probabilities, counts, tv in cases:
        record = flow.hamilton(view, probabilities, ops)
        capture[name] = lp.rational_json(record)
        check(name + " manual counts and exact TV",
              record["counts"] == counts and record["maximum_local_tv"] == tv)
        check(name + " count law valid", flow.check_counts(view, counts, ops)["feasible"])
    for name, bad in (
        ("boolean_count", ((True, 0, 0, 0, 15),)),
        ("illegal_action_mass", ((7, 1, 0, 0, 8),)),
        ("wrong_total", ((7, 0, 0, 0, 8),)),
        ("zero_legal_mass", ((16, 0, 0, 0, 0),)),
    ):
        rejected = False
        try:
            flow.check_counts(binary, bad, ops)
        except original.Invalid:
            rejected = True
        check(name + " witness rejected", rejected)
