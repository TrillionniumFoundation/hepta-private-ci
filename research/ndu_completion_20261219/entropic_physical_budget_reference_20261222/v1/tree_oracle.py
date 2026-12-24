"""Two observable stages, complete pure contingent tables and two independent DPs."""
from itertools import product
from ndu_moment_exact import solve, verify


def tree_fixture(w):
    # (physical chance probability, exp(-eta stage reward), physical stage cost)
    first = [
        [(w.q(1,2),w.q(1),w.q(0)),(w.q(1,2),w.q(1,4),w.q(1))],
        [(w.q(1,3),w.q(1,2),w.q(1,2)),(w.q(2,3),w.q(1),w.q(0))]]
    second = [
        [(w.q(1),w.q(0)),(w.q(1,2),w.q(1))],
        [(w.q(1),w.q(0)),(w.q(1,4),w.q(2))]]
    return first,second


def enumerate_tree(w, terminal_factor):
    first,second = tree_fixture(w)
    rows,columns,lookup = [],[],{}
    # Five binary choices: root; two observations after each possible root action.
    for choices in product((0,1),repeat=5):
        w.check(); w.counts["pure_tree_policies"] += 1
        a = choices[0]
        moments,costs = [],[]
        for o,(p,u,c) in enumerate(first[a]):
            w.counts["tree_edges"] += 1
            b = choices[1+2*a+o]
            v,d = second[a][b]
            moments.append(w.op("mul",p,w.op("mul",u,w.op("mul",v,terminal_factor))))
            costs.append(w.op("mul",p,w.op("add",c,d)))
        m,c = w.total(moments),w.total(costs)
        key = (m,c)
        if key not in lookup:
            lookup[key] = len(columns)
            columns.append(("tree"+str(len(columns)),m,c))
        rows.append({"choices":list(choices),"moment":m,"cost":c,"column":lookup[key]})
    if len(rows) != 32 or not 1 <= len(columns) <= 8:
        raise ValueError("complete 2*(2**4) contingent tables")
    return rows,columns


def oracle_W(w, lam, terminal_factor):
    first,second = tree_fixture(w)
    roots,trace = [],[]
    for a in (0,1):
        edges = []
        for o,(p,u,c) in enumerate(first[a]):
            continuations = []
            for v,d in second[a]:
                w.counts["tree_action_values"] += 1
                terminal = w.op("mul",w.op("mul",u,v),terminal_factor)
                continuations.append(w.op("add",w.op("mul",lam,d),terminal))
            value = w.op("add",w.op("mul",lam,c),min(continuations))
            edges.append(w.op("mul",p,value))
            trace.append({"history":[a,o],"z":u,"actions":continuations})
        roots.append(w.total(edges))
    return min(roots),{"root_actions":roots,"states":trace}


def oracle_xi(w, lam, terminal_factor):
    first,second = tree_fixture(w)
    roots,trace = [],[]
    for a in (0,1):
        edges = []
        for o,(p,u,c) in enumerate(first[a]):
            xi = w.op("div",lam,u)
            continuations = []
            for v,d in second[a]:
                w.counts["tree_action_values"] += 1
                continuations.append(w.op("add",w.op("mul",xi,d),w.op("mul",v,terminal_factor)))
            value = w.op("add",w.op("mul",lam,c),w.op("mul",u,min(continuations)))
            edges.append(w.op("mul",p,value))
            trace.append({"history":[a,o],"xi":xi,"actions":continuations})
        roots.append(w.total(edges))
    return min(roots),{"root_actions":roots,"states":trace}


def tree_case(w, scaled):
    factor = w.q(1,2) if scaled else w.q(1)
    policies,columns = enumerate_tree(w,factor)
    multipliers = [(0,1),(1,8),(1,2)] if scaled else [(0,1),(1,4),(1,1)]
    expected = [(5,48),(5,16),(1,2)] if scaled else [(5,24),(5,8),(1,1)]
    oracles = []
    for lp,answer in zip(multipliers,expected):
        lam = w.q(*lp)
        enumerated = min(w.op("add",r["moment"],w.op("mul",lam,r["cost"])) for r in policies)
        value_W,trace_W = oracle_W(w,lam,factor)
        value_xi,trace_xi = oracle_xi(w,lam,factor)
        if not (enumerated == value_W == value_xi == w.q(*answer)):
            raise ValueError("tree enumeration/W/xi/manual rational mismatch")
        oracles.append({"lambda":lam,"enumerated":enumerated,"W":value_W,"xi":value_xi,
                        "W_trace":trace_W,"xi_trace":trace_xi})
    budget = w.q(1)
    result = solve(columns,budget,w)
    certificate = verify(columns,budget,result,w)
    m,lam = ((3,16),(1,14)) if scaled else ((3,8),(1,7))
    if result["optimal"]["moment"] != w.q(*m) or result["dual_optimal"]["lambda"] != w.q(*lam):
        raise ValueError("tree constrained manual certificate")
    # This exact row uses physical p, not moment-tilted cost weights.
    baseline = next(r for r in policies if r["choices"] == [0,0,0,0,0])
    if baseline["moment"] != w.op("mul",w.q(5,8),factor) or baseline["cost"] != w.q(1,2):
        raise ValueError("tree joint physical moment/cost")
    return {"terminal_factor":factor,"pure_policies":policies,"complete_columns":columns,
            "off_path_choices_enumerated":True,"oracles":oracles,"LP":result,"certificate":certificate,
            "physical_baseline_cost":w.q(1,2),"unconstrained_tilted_baseline_cost":w.q(1,5)}
