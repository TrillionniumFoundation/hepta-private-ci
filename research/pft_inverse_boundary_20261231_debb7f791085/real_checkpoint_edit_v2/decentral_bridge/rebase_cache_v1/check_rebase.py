"""Exact coordinate-translation and objective-drift checks; no model imports."""
from fractions import Fraction as Q
from pathlib import Path
import hashlib
import json
import sys
import time


def dot(x, y):
    return sum((a*b for a, b in zip(x, y)), Q(0))


def mv(a, x):
    return tuple(dot(row, x) for row in a)


def energy(h, b, c, z):
    return (dot(z, mv(h, z)) - 2*dot(b, z) + c)/2


def run():
    # Two raw observations and a positive, non-diagonal physical metric.
    a = ((Q(1), Q(2)), (Q(3), Q(-1)))
    w, r = (Q(1,4), Q(3,4)), (Q(3,2), Q(-2,3))
    m, p, lam = ((Q(2), Q(1)), (Q(1), Q(2))), (Q(1,3), Q(-2,5)), Q(2)
    s = tuple(tuple(sum((w[i]*a[i][j]*a[i][k] for i in range(2)), Q(0))
                    for k in range(2)) for j in range(2))
    g = tuple(sum((w[i]*a[i][j]*r[i] for i in range(2)), Q(0)) for j in range(2))
    h = tuple(tuple(s[j][k]+lam*m[j][k] for k in range(2)) for j in range(2))
    b = tuple(x+lam*y for x,y in zip(g, mv(m,p)))
    c = dot(tuple(wi*ri for wi,ri in zip(w,r)),r)+lam*dot(p,mv(m,p))
    assert h == ((Q(11), Q(1,4)), (Q(1,4), Q(23,4)))
    assert b == (Q(-71,120), Q(19,60)) and c == Q(5209,3600)
    translations = ((Q(0),Q(0)), (Q(2,7),Q(-3,11)), (Q(-5),Q(4,9)))
    points = ((Q(1,13),Q(-4,17)), (Q(0),Q(0)), (Q(3),Q(-2)))
    cases = []
    for t in translations:
        rt = tuple(x-y for x,y in zip(r,mv(a,t)))
        pt = tuple(x-y for x,y in zip(p,t))
        bt_direct = tuple(sum((w[i]*a[i][j]*rt[i] for i in range(2)),Q(0))
                          +lam*mv(m,pt)[j] for j in range(2))
        ct_direct = dot(tuple(wi*ri for wi,ri in zip(w,rt)),rt)+lam*dot(pt,mv(m,pt))
        bt = tuple(x-y for x,y in zip(b,mv(h,t)))
        ct = c-2*dot(b,t)+dot(t,mv(h,t))
        assert bt == bt_direct and ct == ct_direct
        for v in points:
            assert energy(h,b,c,tuple(x+y for x,y in zip(t,v))) == energy(h,bt,ct,v)
        cases.append({'translation': [str(x) for x in t], 'all_three_energy_checks_exact': True})
    t = Q(0); chain=[]
    for n in range(1,7):
        t += (1-t)/2
        assert t == 1-Q(1,2**n)
        chain.append(str(t))
    assert chain[0] == '1/2' and Q(chain[-1]) != Q(1,2)
    # Resetting the prior at a new parent preserves the Hessian but shifts RHS
    # to g-S*t, omitting the transformed prior lambda*M*(p-t).
    t = translations[1]
    wrong_b = tuple(x-y for x,y in zip(g,mv(s,t)))
    correct_b = tuple(x-y for x,y in zip(b,mv(h,t)))
    assert wrong_b != correct_b
    twice_prior_h = tuple(tuple(s[j][k]+2*lam*m[j][k] for k in range(2)) for j in range(2))
    assert twice_prior_h != h
    assert 'numpy' not in sys.modules and 'torch' not in sys.modules
    return {'schema':'pft.absolute-objective-rebase-check.v1','passed':True,
            'translations':cases,'exact_energy_comparisons':9,
            'wrong_prior_rebase_detected':True,'duplicate_common_prior_detected':True,
            'zeroed_increment_prior_sequence':chain,'fixed_absolute_optimum':'1/2',
            'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'model_calls':0,'physical_workers':0,'empirical_speedup_claim':False}


if __name__ == '__main__':
    wall,cpu=time.monotonic(),time.process_time(); result=run()
    result['wall_seconds']=time.monotonic()-wall;result['cpu_seconds']=time.process_time()-cpu
    with Path(sys.argv[1]).open('x') as f:
        json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps({'passed':result['passed'],'exact_energy_comparisons':9,'wall_seconds':result['wall_seconds']}))
