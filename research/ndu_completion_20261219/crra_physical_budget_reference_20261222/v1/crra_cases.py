"""Fixed gamma=2 cases: U=1/Y, physical costs, and discrete linear backups."""
from fractions import Fraction
from ndu_moment_exact import solve, verify
from ndu_moment_tree import tree_case, tree_fixture

EXTRA_COUNTS = ("crra_domain_checks", "crra_domain_refusals", "crra_phi_returns",
                "crra_inverse_returns", "manual_tree_row_checks",
                "crra_direct_action_values", "diagnostic_wrong_budget_LP_calls")


def initialize_work(w):
    for name in EXTRA_COUNTS:
        if name in w.counts:
            raise ValueError("new CRRA counter collision")
        w.counts[name] = 0


def require(ok, message):
    if not ok:
        raise ValueError(message)


def reciprocal(w, value, inverse=False):
    w.check()
    w.counts["crra_domain_checks"] += 1
    label = "inverse" if inverse else "phi"
    if type(value) is not Fraction or value <= 0:
        w.counts["crra_domain_refusals"] += 1
        raise ValueError("CRRA "+label+" requires positive Fraction")
    result = w.op("div",w.q(1),value)
    w.counts["crra_"+label+"_returns"] += 1
    return result


def checked_lp(w, columns, budget, expected, price=None, weights=None):
    result = solve(columns,budget,w)
    certificate = verify(columns,budget,result,w)
    if expected is None:
        require(result["status"] == "infeasible","manual infeasibility")
        root = None
    else:
        require(result["status"] == "optimal","manual feasible status")
        require(result["optimal"]["moment"] == w.q(*expected),"manual transformed optimum")
        require(result["dual_optimal"]["lambda"] == w.q(*price),"manual dual multiplier")
        if weights is not None:
            require(result["optimal"]["x"] == [w.q(*v) for v in weights],"manual mixture")
        root = reciprocal(w,result["optimal"]["moment"],True)
        require(root == w.q(expected[1],expected[0]),"hand reciprocal optimum")
    return {"LP":result,"certificate":certificate,"root_CRRA":root,
            "legacy_moment_field_means":"positive transformed U, not exp(-eta reward)"}


def columns_from_Y(w, ys, costs):
    return [("p"+str(i),reciprocal(w,w.q(*y)),w.q(*c))
            for i,(y,c) in enumerate(zip(ys,costs))]


def two(w):
    cols = columns_from_Y(w,[(1,1),(4,1)],[(0,1),(2,1)])
    answer = checked_lp(w,cols,w.q(1),(5,8),(3,8),[(1,2),(1,2)])
    require(answer["root_CRRA"] == w.q(8,5),"manual harmonic root")
    return answer


def three(w, upper):
    cols = columns_from_Y(w,[(1,1),(2,1),(4,1)],[(0,1),(1,1),(2,1)])
    if upper:
        return checked_lp(w,cols,w.q(3,2),(3,8),(1,4),[(0,1),(1,2),(1,2)])
    return checked_lp(w,cols,w.q(1,2),(3,4),(1,2),[(1,2),(1,2),(0,1)])


def degenerate(w):
    cols = columns_from_Y(w,[(2,1)]*3,[(1,1)]*3)
    answer = checked_lp(w,cols,w.q(1),(1,2),(0,1),[(1,1),(0,1),(0,1)])
    dense = [w.q(1,3)]*3
    u = w.total([w.op("mul",x,col[1]) for x,col in zip(dense,cols)])
    c = w.total([w.op("mul",x,col[2]) for x,col in zip(dense,cols)])
    require(u == w.q(1,2) and c == w.q(1),"dense optimum manual identity")
    answer["also_optimal_dense_mixture"] = {"x":dense,"U":u,"cost":c}
    return answer


def boundary_budget(w, infeasible):
    cols = columns_from_Y(w,[(1,1),(4,1)],[(1,1),(2,1)])
    if infeasible:
        return checked_lp(w,cols,w.q(1,2),None)
    return checked_lp(w,cols,w.q(1),(1,1),(3,4),[(1,1),(0,1)])


def oracle_is_not_feasible(w):
    answer = two(w)
    lp = answer["LP"]
    cols,lam = lp["columns"],lp["dual_optimal"]["lambda"]
    priced = [w.op("add",m,w.op("mul",lam,c)) for _,m,c in cols]
    require(priced == [w.q(1),w.q(1)] and cols[1][2] > lp["budget"],
            "priced pure minimizer can violate physical budget")
    answer["infeasible_pure_minimizer"] = {"index":1,"priced_value":priced[1],
                                         "physical_cost":cols[1][2]}
    return answer


def root_order(w):
    half = w.q(1,2)
    mean_b = w.op("mul",half,w.op("add",w.q(1),w.q(4)))
    u_b = w.op("mul",half,w.op("add",reciprocal(w,w.q(1)),reciprocal(w,w.q(4))))
    y_b = reciprocal(w,u_b,True)
    require(mean_b == w.q(5,2) and y_b == w.q(8,5) and mean_b > w.q(2) > y_b,
            "arithmetic-root versus compatible-root strict ranking reversal")
    answer = checked_lp(w,[("constant2",w.q(1,2),w.q(0)),("chance1or4",u_b,w.q(0))],
                        w.q(0),(1,2),(0,1),[(1,1),(0,1)])
    answer["ranking"] = {"mean_Y_B":mean_b,"compatible_Y_B":y_b,"constant_A":w.q(2)}
    return answer


def weighted_cost(w, underestimate):
    d = w.q(1,2) if underestimate else w.q(2)
    terminal_y = w.q(8) if underestimate else w.q(4)
    physical_c = w.q(2) if underestimate else w.q(1)
    u_b = w.op("mul",d,reciprocal(w,terminal_y))
    wrong_c = w.op("mul",d,physical_c)
    budget = w.q(3,2)
    physical = [("A",w.q(1),w.q(0)),("B",u_b,physical_c)]
    wrong = [("A",w.q(1),w.q(0)),("B",u_b,wrong_c)]
    if underestimate:
        good = checked_lp(w,physical,budget,(19,64),(15,32),[(1,4),(3,4)])
        w.counts["diagnostic_wrong_budget_LP_calls"] += 1
        bad = checked_lp(w,wrong,budget,(1,16),(0,1),[(0,1),(1,1)])
        require(wrong_c <= budget < physical_c,"wrong weighting falsely permits pure B")
        actual_bad_cost = w.total([w.op("mul",x,col[2])
                                  for x,col in zip(bad["LP"]["optimal"]["x"],physical)])
        require(actual_bad_cost == w.q(2) and actual_bad_cost > budget,
                "wrong-budget optimum violates original physical constraint")
    else:
        good = checked_lp(w,physical,budget,(1,2),(0,1),[(0,1),(1,1)])
        w.counts["diagnostic_wrong_budget_LP_calls"] += 1
        bad = checked_lp(w,wrong,budget,(5,8),(1,4),[(1,4),(3,4)])
        require(physical_c <= budget < wrong_c,"wrong weighting falsely excludes pure B")
        actual_bad_cost = w.total([w.op("mul",x,col[2])
                                  for x,col in zip(bad["LP"]["optimal"]["x"],physical)])
    return {"D_B":d,"terminal_Y_B":terminal_y,"physical_budget_result":good,
            "deliberately_wrong_D_weighted_problem":bad,
            "wrong_problem_optimum_actual_physical_cost":actual_bad_cost,
            "wrong_problem_certificate_is_not_a_physical_admission":True}


def linear_source(w):
    q0,q1,b0,b1 = w.q(2),w.q(1,2),w.q(1,8),w.q(1,4)
    terminal = reciprocal(w,w.q(4))
    u1 = w.op("add",b1,w.op("mul",q1,terminal))
    u0 = w.op("add",b0,w.op("mul",q0,u1))
    flat = w.total([b0,w.op("mul",q0,b1),w.op("mul",w.op("mul",q0,q1),terminal)])
    y0 = reciprocal(w,u0,True)
    require(u1 == w.q(3,8) and u0 == flat == w.q(7,8) and y0 == w.q(8,7),
            "two-stage affine expectation identity")
    return {"U1":u1,"U0":u0,"flattened_U0":flat,"Y0":y0,
            "q":[q0,q1],"integrated_source":[b0,b1],"terminal_Y":w.q(4)}


def domain_reject(w, value, inverse=True):
    expected = "CRRA "+("inverse" if inverse else "phi")+" requires positive Fraction"
    try:
        reciprocal(w,value,inverse)
    except ValueError as error:
        require(str(error) == expected,"only designated domain error is accepted")
        return {"input":value,"expected_error":expected}
    raise ValueError("nonpositive domain unexpectedly accepted")


def tree_crra(w, scaled):
    old = tree_case(w,scaled)
    terminal_y = w.q(2) if scaled else w.q(1)
    factor = reciprocal(w,terminal_y)
    manual = {(0,0,0):((5,8),(1,2)),(0,0,1):((9,16),(1,1)),
              (0,1,0):((3,8),(1,1)),(0,1,1):((5,16),(3,2)),
              (1,0,0):((5,6),(1,6)),(1,0,1):((1,3),(3,2)),
              (1,1,0):((17,24),(5,6)),(1,1,1):((5,24),(13,6))}
    frequencies,seen = {k:0 for k in manual},set()
    require(len(old["pure_policies"]) == 32 and len(old["complete_columns"]) == 8,
            "complete fixed table and column cardinality")
    for row in old["pure_policies"]:
        w.check(); w.counts["manual_tree_row_checks"] += 1
        bits = tuple(row["choices"])
        require(len(bits) == 5 and all(type(v) is int and v in (0,1) for v in bits)
                and bits not in seen,"complete distinct five-bit policy table")
        seen.add(bits)
        a = bits[0]; key = (a,bits[1+2*a],bits[2+2*a])
        frequencies[key] += 1
        m,c = manual[key]
        require(row["moment"] == w.op("mul",factor,w.q(*m)) and row["cost"] == w.q(*c),
                "independent hand-enumerated table")
        column = old["complete_columns"][row["column"]]
        require(column[1:] == (row["moment"],row["cost"]),"row/column identity")
    require(len(seen) == 32 and all(n == 4 for n in frequencies.values()),
            "all reachable/off-path contingent choices retained")
    first,second = tree_fixture(w)
    root_ys,trace = [],[]
    for a in (0,1):
        terms = []
        for o,(p,d,c) in enumerate(first[a]):
            child_ys = []
            for v,cost in second[a]:
                w.counts["crra_direct_action_values"] += 1
                child_ys.append(reciprocal(w,w.op("mul",v,factor),True))
            best = max(child_ys)
            terms.append(w.op("mul",p,w.op("mul",d,reciprocal(w,best))))
            trace.append({"history":[a,o],"candidate_Y":child_ys,"selected_Y":best})
        root_ys.append(reciprocal(w,w.total(terms),True))
    expected_unconstrained = w.q(48,5) if scaled else w.q(24,5)
    require(max(root_ys) == expected_unconstrained ==
            reciprocal(w,old["oracles"][0]["enumerated"],True),"CRRA recursive value/enumeration")
    constrained = reciprocal(w,old["LP"]["optimal"]["moment"],True)
    require(constrained == (w.q(16,3) if scaled else w.q(8,3)),
            "manual constrained CRRA root")
    return {"terminal_Y":terminal_y,"original_exact_reference":old,
            "independent_manual_rows":32,"per_reachable_table_multiplicity":4,
            "CRRA_unconstrained_root":max(root_ys),"CRRA_constrained_root":constrained,
            "direct_CRRA_root_actions":root_ys,"direct_CRRA_trace":trace,
            "edge_q_interpretation":"positive discrete integrating-factor increments; no exp/log",
            "physical_costs_unweighted":True}


def roundtrip(w):
    answers = []
    for n,d in ((1,4),(1,1),(4,1),(65536,1)):
        y = w.q(n,d); u = reciprocal(w,y); recovered = reciprocal(w,u,True)
        require(recovered == y,"positive rational reciprocal round trip")
        answers.append({"Y":y,"U":u,"recovered_Y":recovered})
    rejected = [domain_reject(w,w.q(0),False),domain_reject(w,w.q(-1),False)]
    return {"fixed_positive_values":answers,"forward_domain_rejections":rejected}


def case_functions(w):
    return [("N01",lambda:two(w)),("N02",lambda:three(w,False)),
            ("N03",lambda:three(w,True)),("N04",lambda:degenerate(w)),
            ("N05",lambda:boundary_budget(w,False)),("N06",lambda:boundary_budget(w,True)),
            ("N07",lambda:oracle_is_not_feasible(w)),("N08",lambda:root_order(w)),
            ("N09",lambda:weighted_cost(w,False)),("N10",lambda:weighted_cost(w,True)),
            ("N11",lambda:linear_source(w)),("N12",lambda:domain_reject(w,w.q(0))),
            ("N13",lambda:domain_reject(w,w.q(-1))),("N14",lambda:tree_crra(w,False)),
            ("N15",lambda:tree_crra(w,True)),("N16",lambda:roundtrip(w))]
