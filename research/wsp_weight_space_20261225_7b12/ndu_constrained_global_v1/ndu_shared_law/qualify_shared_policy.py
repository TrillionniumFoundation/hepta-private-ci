"""Exact common-policy two-law NDU qualification on constructed small DAGs."""
import hashlib
import itertools
import json
import sys
import time
from fractions import Fraction as F
from pathlib import Path
import numpy as np
from scipy.optimize import linprog

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "ndu_constraints" / "qualify_constrained_ndu.py"
SOURCE_SHA = "0df290ed2f8524798f224983839e22a8e41167a1d954e4a8b93be8929dd027ed"
assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == SOURCE_SHA
sys.path.insert(0, str(SOURCE.parent))
from qualify_constrained_ndu import (ALPHA, GAMMA, LAMBDA, COST, World, hinge,
    merge_pmf, statistics, square_solve, successors, terminal, serial)

TERMINAL = ("stop", "put", "call")
TREES = ([(a,) for a in TERMINAL]
    + [("read", a, b) for a, b in itertools.product(TERMINAL, repeat=2)]
    + [("reset", a) for a in TERMINAL])


def execute_tree(world, tree):
    if tree[0] in TERMINAL:
        return terminal(world.prior, F(0), tree[0])
    branches = successors(world, (world.prior, F(0), 1), tree[0])
    assert len(branches) == len(tree) - 1
    terms = []
    for (probability, (p, fee, remaining)), action in zip(branches, tree[1:]):
        assert remaining == 0
        terms.append((probability, terminal(p, fee, action)))
    return merge_pmf(terms, 1)


def problem(pmfs_by_law, budgets, etas):
    rows, rhs, objective_rows = [], [], []
    for pmfs, budget, eta in zip(pmfs_by_law, budgets, etas):
        measured = [statistics(p) for p in pmfs]
        hs = [hinge(p, eta) for p in pmfs]
        rows.extend([[-s["mean"] for s in measured] + [F(0)],
            [s["calls"] for s in measured] + [F(0)], hs + [F(0)]])
        rhs.extend([-budget["mean"], budget["calls"], (1-ALPHA)*(budget["risk"]-eta)])
        values = [s["mean"]-LAMBDA*h-COST*s["calls"]-GAMMA*eta
            for s, h in zip(measured, hs)]
        objective_rows.append([-v for v in values] + [F(1)])
    rows.extend(objective_rows)
    rhs.extend([F(0)] * len(etas))
    return {"A":rows, "b":rhs, "variables":len(TREES), "laws":len(etas)}


def infeasibility_witness(p):
    """Feasibility would imply min_j(G^T z)_j <= b^T z for every z>=0."""
    m, n = 3*p["laws"], p["variables"]
    g, b = [row[:n] for row in p["A"][:m]], p["b"][:m]
    aub = [[-g[i][j] for i in range(m)] + [F(1)] for j in range(n)]
    aub.append([F(1)]*m + [F(0)])
    result = linprog(np.asarray(b+[F(-1)],dtype=float), A_ub=np.asarray(aub,dtype=float),
        b_ub=np.asarray([F(0)]*n+[F(1)],dtype=float),
        bounds=[(0,None)]*m+[(None,None)],method="highs")
    assert result.success
    z = [max(F(0),F.from_float(float(v))) for v in result.x[:m]]
    lower = min(sum(g[i][j]*z[i] for i in range(m)) for j in range(n))
    upper = sum(v*w for v,w in zip(b,z))
    assert lower > upper, "infeasibility lacks an exact separating witness"
    return {"simplex_lower":lower,"constraint_upper":upper,
        "positive_gap":lower-upper,"multipliers":z}


def recover_exact_primal(p, result):
    n = p["variables"]
    support = [i for i,v in enumerate(result.x[:n]) if v > 0]
    assert support
    active = [i for i,(row,rhs) in enumerate(zip(p["A"],p["b"]))
        if abs(float(rhs)-sum(float(a)*float(x) for a,x in zip(row,result.x))) <= 1e-7]
    candidates = []
    for selected in itertools.combinations(active,len(support)):
        matrix, rhs = [[F(1)]*len(support)+[F(0)]], [F(1)]
        for i in selected:
            matrix.append([p["A"][i][j] for j in support]+[p["A"][i][-1]])
            rhs.append(p["b"][i])
        solved = square_solve(matrix,rhs)
        if solved is None or any(v < 0 for v in solved[:-1]):
            continue
        full = [F(0)]*n+[solved[-1]]
        for i,v in zip(support,solved[:-1]):
            full[i] = v
        if all(sum(a*x for a,x in zip(row,full)) <= b for row,b in zip(p["A"],p["b"])):
            candidates.append(full)
    assert candidates, "solver success has no recovered exact feasible basis"
    best = max(candidates,key=lambda x:x[-1])
    assert sum(best[:n]) == 1 and all(x >= 0 for x in best[:n])
    return best


def exact_dual(p, result):
    """The free epigraph variable requires exact objective-dual mass one."""
    z = [max(F(0),-F.from_float(float(v))) for v in result.ineqlin.marginals]
    laws = p["laws"]
    total = sum(z[-laws:])
    assert total > 0
    z[-laws:] = [v/total for v in z[-laws:]]
    assert sum(z[-laws:]) == 1
    y = max(-sum(row[j]*zi for row,zi in zip(p["A"],z)) for j in range(p["variables"]))
    upper = y+sum(v*zi for v,zi in zip(p["b"],z))
    assert all(y+sum(row[j]*zi for row,zi in zip(p["A"],z)) >= 0
        for j in range(p["variables"]))
    assert sum(row[-1]*zi for row,zi in zip(p["A"],z)) == 1
    return {"upper":upper,"simplex_multiplier":y,
        "inequality_multipliers":z,"epigraph_mass_exactly_one":True}


def specifications():
    normal = TREES.index(("read","call","put"))
    reverse = TREES.index(("read","put","call"))
    stop = TREES.index(("stop",))
    return [
        ("opposite_signal_laws",[World(F(1,2),F(9,10),F(1,20),F(1,50),1),
            World(F(1,2),F(1,10),F(1,20),F(1,50),1)],[(normal,F(1,2)),(reverse,F(1,2))]),
        ("aligned_signal_laws",[World(F(1,2),F(4,5),F(1,10),F(1,20),1),
            World(F(1,2),F(9,10),F(1,10),F(1,20),1)],[(normal,F(1,2)),(stop,F(1,2))]),
        ("hidden_opposite_priors",[World(F(9,10),F(1),F(2,5),F(1,20),1),
            World(F(1,10),F(1),F(2,5),F(1,20),1)],[(normal,F(1,2)),(stop,F(1,2))]),
    ]


def run_case(name, worlds, parent):
    pmfs = [[execute_tree(world,tree) for tree in TREES] for world in worlds]
    parent_pmfs = [merge_pmf([(weight,menu[index]) for index,weight in parent]) for menu in pmfs]
    budgets = [statistics(p) for p in parent_pmfs]
    atoms = [sorted({-reward for p in menu for (reward,_),mass in p if mass}) for menu in pmfs]
    records, best_lower, best_upper, chosen = [], None, None, None
    for etas in itertools.product(*atoms):
        p = problem(pmfs,budgets,etas)
        n = p["variables"]
        result = linprog(np.asarray([0]*n+[-1],dtype=float),
            A_ub=np.asarray(p["A"],dtype=float),b_ub=np.asarray(p["b"],dtype=float),
            A_eq=np.asarray([[1]*n+[0]],dtype=float),b_eq=np.asarray([1.]),
            bounds=[(0,None)]*n+[(None,None)],method="highs")
        row = {"eta_pair":etas,"solver_status":int(result.status)}
        if result.status == 2:
            row.update(feasible=False,exact_infeasibility=infeasibility_witness(p))
            records.append(row)
            continue
        assert result.success and result.status == 0
        x = recover_exact_primal(p,result)
        dual = exact_dual(p,result)
        assert x[-1] <= dual["upper"]
        assert dual["upper"]-x[-1] <= F(1,10**9)
        support = [(i,v) for i,v in enumerate(x[:n]) if v]
        outcomes = [merge_pmf([(w,menu[i]) for i,w in support]) for menu in pmfs]
        measured = [statistics(o) for o in outcomes]
        for s,b in zip(measured,budgets):
            assert s["mean"] >= b["mean"] and s["risk"] <= b["risk"] and s["calls"] <= b["calls"]
        true_worst = min(s["J"] for s in measured)
        assert true_worst >= x[-1]
        row.update(feasible=True,exact_primal_epigraph=x[-1],shared_support=support,
            law_statistics=measured,true_worst_J=true_worst,exact_dual=dual,
            fixed_eta_gap=dual["upper"]-x[-1])
        records.append(row)
        if best_lower is None or true_worst > best_lower:
            best_lower, chosen = true_worst, row
        if best_upper is None or dual["upper"] > best_upper:
            best_upper = dual["upper"]
    assert best_lower is not None and best_lower <= best_upper
    assert best_upper-best_lower <= F(1,10**9)
    independently_selectable = []
    for menu,b in zip(pmfs,budgets):
        eligible = [statistics(p) for p in menu if statistics(p)["mean"] >= b["mean"]
            and statistics(p)["risk"] <= b["risk"] and statistics(p)["calls"] <= b["calls"]]
        independently_selectable.append(max((s["J"] for s in eligible),default=None))
    if name == "opposite_signal_laws":
        assert best_lower == -COST and min(independently_selectable) > best_upper
    return {"name":name,"worlds":[w.__dict__ for w in worlds],"policy_trees":TREES,
        "common_parent_support":parent,"parent_law_statistics":budgets,
        "eta_atom_counts":list(map(len,atoms)),"eta_pairs":len(records),
        "feasible_eta_pairs":sum(r["feasible"] for r in records),
        "global_worst_J_lower":best_lower,"global_worst_J_upper":best_upper,
        "global_gap":best_upper-best_lower,"selected_common_support":chosen["shared_support"],
        "independently_chosen_feasible_deterministic_J":independently_selectable,"records":records}


def main():
    start = time.process_time()
    rows = [run_case(*spec) for spec in specifications()]
    record = {"schema":"hepta-shared-policy-two-law-qualification-v1","completed":True,
        "scope":"three constructed one-continuation tasks; law identity is unobserved",
        "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "dependency_sha256":SOURCE_SHA,"common_policy_count":len(TREES),"cases":rows,
        "law_switching_allowed":False,"future_Hepta_evaluation_used":False,
        "checkpoint_forwards":0,"new_Hepta_worlds":0,"parameter_gradient_steps":0,
        "CPU_seconds":time.process_time()-start}
    path = Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"SHARED_LAW_QUALIFICATION.json"
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(serial(record),indent=2,allow_nan=False)+"\n")
    print(json.dumps({"completed":True,"cases":len(rows),"eta_pairs":sum(r["eta_pairs"] for r in rows),
        "feasible_pairs":sum(r["feasible_eta_pairs"] for r in rows),
        "max_global_gap":float(max(r["global_gap"] for r in rows)),"CPU_seconds":record["CPU_seconds"],
        "bytes":path.stat().st_size,"sha256":hashlib.sha256(path.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
