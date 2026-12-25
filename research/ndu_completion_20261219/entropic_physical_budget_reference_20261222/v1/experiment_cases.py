"""Fixed hand-derived finite cases; no transcendental evaluation."""
from ndu_moment_exact import solve, verify
from ndu_moment_tree import tree_case

CASE_IDS = ["C%02d"%i for i in range(1,15)]


def case_functions(w):
    saved = {}
    def lp(values, budget, expected_m=None, expected_lambda=None):
        columns = [("j"+str(i),w.q(*m),w.q(*c)) for i,(m,c) in enumerate(values)]
        b = w.q(*budget)
        result = solve(columns,b,w)
        certificate = verify(columns,b,result,w)
        if expected_m is not None and result["optimal"]["moment"] != w.q(*expected_m):
            raise ValueError("hand-derived primal moment")
        if expected_lambda is not None and result["dual_optimal"]["lambda"] != w.q(*expected_lambda):
            raise ValueError("hand-derived smallest optimal candidate multiplier")
        return {"result":result,"independent_certificate":certificate}
    def c01():
        r = lp([((1,1),(0,1)),((1,4),(2,1))],(1,1),(5,8),(3,8))
        if r["result"]["optimal"]["x"] != [w.q(1,2),w.q(1,2)]:
            raise ValueError("half root mixture")
        saved["two"] = r
        return r
    def c02():
        r = saved["two"]["result"]
        primal_argument = w.op("div",w.q(1),r["optimal"]["moment"])
        dual_argument = w.q(2)
        gap_argument = w.op("div",dual_argument,primal_argument)
        if primal_argument != w.q(8,5) or gap_argument != w.q(5,4):
            raise ValueError("symbolic CE gap ratio")
        return {"eta":w.q(5),"primal_CE":"log(8/5)/5",
                "naive_CE_dual":"log(2)/5","gap":"log(5/4)/5",
                "primal_log_argument":primal_argument,"dual_log_argument":dual_argument,
                "gap_log_argument":gap_argument,"numeric_log_calls":0}
    def c03():
        r = lp([((1,1),(0,1))]*3,(1,1),(1,1),(0,1))
        weights = [w.q(1,3)]*3
        if w.total(weights) != w.q(1) or len(r["result"]["optimal"]["support"]) != 1:
            raise ValueError("degenerate support existence")
        return {"LP":r,"another_optimum":weights,
                "claim":"an optimum with support <=2 exists; not every optimum has support <=2"}
    def c04():
        r = lp([((2,1),(1,1)),((1,1),(2,1))],(1,1),(2,1),(1,1))
        if min(c for _,_,c in r["result"]["columns"]) != r["result"]["budget"]:
            raise ValueError("no Slater at minimum physical cost")
        return {"LP":r,"strictly_feasible_mixture_exists":False}
    def c05():
        r = saved["two"]["result"]; lam = w.q(3,8)
        values = [w.op("add",m,w.op("mul",lam,c)) for _,m,c in r["columns"]]
        if values != [w.q(1),w.q(1)] or r["columns"][1][2] <= r["budget"]:
            raise ValueError("priced inner pure oracle may be physically infeasible")
        return {"lambda":lam,"inner_values":values,"infeasible_inner_minimizer":1,
                "feasible_primal_requires_recovered_mixture":True}
    def c06():
        r = lp([((1,1),(2,1)),((1,2),(3,1))],(1,1))
        ray = r["result"]["dual_ray"]
        if r["result"]["status"] != "infeasible" or ray != {
            "direction":w.q(1),"lower_intercept":w.q(1,2),"lower_slope":w.q(1)}:
            raise ValueError("exact infeasibility ray")
        return r
    def c07():
        return lp([((1,1),(0,1)),((1,4),(2,1))],(3,1),(1,4),(0,1))
    def c08():
        r = lp([((3,1),(1,1)),((1,1),(1,1)),((2,1),(1,1))],(1,1),(1,1),(0,1))
        if r["result"]["nonnegative_intersections"]:
            raise ValueError("equal-cost lines must not divide by zero")
        return r
    def c09():
        r = lp([((1,1),(1,3)),((1,2),(4,3))],(5,6),(3,4),(1,2))
        if r["result"]["optimal"]["x"] != [w.q(1,2),w.q(1,2)]:
            raise ValueError("rational physical budget mixture")
        return r
    def c10():
        return lp([((7,5),(2,1))],(2,1),(7,5),(0,1))
    def c11():
        return tree_case(w,False)
    def c12():
        return tree_case(w,True)
    def c13():
        z = [w.q(1),w.q(4)]
        action0 = z
        action1 = [w.op("add",w.op("div",v,w.q(2)),w.q(1)) for v in z]
        mean0 = w.op("div",w.total(action0),w.q(2))
        mean1 = w.op("div",w.total(action1),w.q(2))
        legal = min(mean0,mean1)
        leaking = w.op("div",w.total([min(a,b) for a,b in zip(action0,action1)]),w.q(2))
        if legal != w.q(9,4) or leaking != w.q(2) or not leaking < legal:
            raise ValueError("hidden accrued reward cannot become observed state")
        return {"hidden_z":z,"physical_probabilities":[w.q(1,2),w.q(1,2)],
                "action_values":[action0,action1],"legal_min_before_observation":legal,
                "illegal_revealed_z_value":leaking,"z_observable":False}
    def c14():
        rejections = []
        for value in (0,-1):
            try:
                solve([("bad",w.q(value),w.q(0))],w.q(0),w)
            except ValueError as error:
                if str(error) != "positive rational moment required":
                    raise
                rejections.append({"moment":value,"error":str(error)})
            else:
                raise ValueError("nonpositive moment was admitted")
        return {"expected_refusals":rejections}
    return list(zip(CASE_IDS,(c01,c02,c03,c04,c05,c06,c07,c08,c09,c10,c11,c12,c13,c14)))
