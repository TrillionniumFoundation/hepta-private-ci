"""Exact four-resource KKT analysis versus independent SciPy SLSQP."""
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import random
import time
import numpy as np
from scipy.optimize import minimize


def solve(matrix, rhs):
    rows = [list(row)+[b] for row,b in zip(matrix,rhs)]
    n = len(rows)
    for col in range(n):
        pivot = next(i for i in range(col,n) if rows[i][col])
        rows[col],rows[pivot] = rows[pivot],rows[col]
        scale = rows[col][col]
        rows[col] = [x/scale for x in rows[col]]
        for i in range(n):
            if i != col:
                scale = rows[i][col]
                rows[i] = [x-scale*y for x,y in zip(rows[i],rows[col])]
    return [rows[i][-1] for i in range(n)]


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def multiply(q,a):
    return [dot(row,a) for row in q]


def value(mu,q,a):
    return dot(mu,a)-dot(a,multiply(q,a))/2


def exact_optimum(mu,q):
    candidates = []
    for mask in itertools.product((False,True),repeat=4):
        active = [i for i,yes in enumerate(mask) if yes]
        for binding in (False,True):
            if not active:
                if not binding and max(mu) <= 0:
                    candidates.append(([F(0)]*4,F(0)))
                continue
            sub = [[q[i][j] for j in active] for i in active]
            rhs = [mu[i] for i in active]
            if binding:
                sub = [row+[F(1)] for row in sub]+[[F(1)]*len(active)+[F(0)]]
                rhs += [F(1)]
            solution = solve(sub,rhs)
            a = [F(0)]*4
            for k,i in enumerate(active):
                a[i] = solution[k]
            lam = solution[-1] if binding else F(0)
            grad = [x-y for x,y in zip(mu,multiply(q,a))]
            if min(a) < 0 or sum(a) > 1 or lam < 0 or lam*(1-sum(a)):
                continue
            if any(grad[i] != lam if a[i] else grad[i] > lam for i in range(4)):
                continue
            candidates.append((a,lam))
    assert candidates and all(a == candidates[0][0] for a,_ in candidates)
    return candidates[0]


def main():
    started = time.perf_counter()
    rng = random.Random(20261219)
    rows = []
    example_q = [[F(i == j)+F(1,5) for j in range(4)] for i in range(4)]
    cases = [([F(x,10) for x in (9,8,7,6)],example_q,"stated_four_channel_example")]
    for case in range(32):
        diagonal = [F(3+(case+j)%5,5) for j in range(4)]
        v = [F((-1)**(case+j)*(1+(case+2*j)%3),3) for j in range(4)]
        rho = F(case%3,5)
        q = [[(diagonal[i] if i==j else F(0))+rho*v[i]*v[j] for j in range(4)] for i in range(4)]
        mu = [F((case*(j+2)+3*j)%23-5,10) for j in range(4)]
        cases.append((mu,q,"diagonal_plus_psd_"+str(case)))
    for mu,q,name in cases:
        optimum,lam = exact_optimum(mu,q)
        best = value(mu,q,optimum)
        gradient = [x-y for x,y in zip(mu,multiply(q,optimum))]
        for _ in range(64):
            numerators = [rng.randrange(20) for _ in range(5)]
            candidate = [F(x,max(1,sum(numerators))) for x in numerators[:4]]
            delta = [x-y for x,y in zip(candidate,optimum)]
            gap = best-value(mu,q,candidate)
            assert gap == -dot(gradient,delta)+dot(delta,multiply(q,delta))/2
            assert gap >= 0 and dot(gradient,delta) <= 0
        qf,muf = np.array(q,dtype=float),np.array(mu,dtype=float)
        numerical = minimize(lambda x: .5*x@qf@x-muf@x,np.full(4,.2),
                             jac=lambda x:qf@x-muf,method="SLSQP",bounds=[(0.,1.)]*4,
                             constraints=[{"type":"ineq","fun":lambda x:1.-sum(x),"jac":lambda x:-np.ones(4)}],
                             options={"ftol":1e-12,"maxiter":200})
        coordinate_error = float(np.max(np.abs(np.array(optimum,dtype=float)-numerical.x)))
        objective_error = abs(float(best)+float(numerical.fun))
        assert numerical.success and objective_error < 1e-9 and coordinate_error < 1e-5
        rows.append({"name":name,"mu":list(map(str,mu)),"Q":[list(map(str,row)) for row in q],
                     "allocation":list(map(str,optimum)),"budget_multiplier":str(lam),"value":str(best),
                     "exact_gap_checks":64,"slsqp_success":bool(numerical.success),
                     "slsqp_objective_error":objective_error,"slsqp_coordinate_error":coordinate_error})
    assert rows[0]["allocation"] == ["2/5","3/10","1/5","1/10"] and rows[0]["value"] == "11/20"
    result = {"schema":"hepta.ndu.resource-qp-exact-check.v1","cases":rows,"case_count":len(rows),
              "exact_gap_checks":sum(r["exact_gap_checks"] for r in rows),"all_passed":True,
              "maximum_slsqp_coordinate_error":max(r["slsqp_coordinate_error"] for r in rows),
              "new_optimizer_algorithm_claim":False,"examples_are_model_assumptions_not_measured_decoder_laws":True,
              "model_calls":0,"sealed_targets_read":False,"wall_seconds":time.perf_counter()-started,
              "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    Path(__file__).with_name("RESOURCE_QP_RESULTS.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k != "cases"}))


if __name__ == "__main__":
    main()
