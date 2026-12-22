"""Independent finite tail-integration checks; no real graph, model, training or solver."""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import time

HERE = Path(__file__).resolve().parent

def hinge(x):
    return max(F(0), x)

def merge(rows):
    pmf = {}
    for loss, mass in rows:
        assert mass >= 0
        pmf[loss] = pmf.get(loss, F(0)) + mass
    assert sum(pmf.values(), F(0)) == 1
    return {loss: mass for loss, mass in pmf.items() if mass}

def tail(pmf, tau):
    """Reference: sorted upper-tail integration, no eta minimization."""
    left, total = tau, F(0)
    for loss in sorted(pmf, reverse=True):
        take = min(left, pmf[loss])
        total += take * loss
        left -= take
        if left == 0:
            return total / tau
    raise AssertionError("missing total mass")

def distribution(rows, x):
    out = []
    for row, keep in zip(rows, x):
        w, q, f, n, locked = row
        assert 0 <= keep <= 1 and (not locked or keep == 0)
        out.extend(((f, w * (1-keep)), (f-1, w*keep*q), (f+1, w*keep*(1-q))))
    return merge(out)

def reference(rows, x, c, kappa, tau):
    pmf = distribution(rows, x)
    mean = -sum((loss * mass for loss, mass in pmf.items()), F(0))
    calls = F(2) + sum((r[0] * r[3] * keep for r, keep in zip(rows, x)), F(0))
    return mean - c*calls - F(3, 100) - kappa*tail(pmf, tau)

def compiled(rows, c, kappa, tau):
    candidates = sorted({r[2] + z for r in rows for z in (-1, 0, 1)})
    best = None
    for eta in candidates:
        lam = kappa/tau
        base = sum((r[0]*(-r[2]-lam*hinge(r[2]-eta)) for r in rows), F(0))
        base -= 2*c + F(3, 100) + kappa*eta
        keeps, score = [], base
        for w, q, f, n, locked in rows:
            d = q*hinge(f-1-eta)+(1-q)*hinge(f+1-eta)-hinge(f-eta)
            g = 2*q-1-c*n-lam*d
            keep = int(w > 0 and not locked and g > 0)
            keeps.append(F(keep))
            score += w*keep*g
        row = (score, eta, tuple(keeps))
        if best is None or score > best[0]:
            best = row
    return best, len(candidates)

def fixtures():
    return [
        [(F(1), F(3,4), F(1,10), F(1), False)],
        [(F(1,2), F(51,100), F(0), F(0), False),
         (F(1,3), F(3,4), F(17,100), F(1), False),
         (F(1,6), F(9,10), F(8,25), F(2), False)],
        [(F(1,4), F(1,2), F(1,4), F(1), False),
         (F(1,4), F(1), F(1,20), F(2), False),
         (F(1,4), F(1,4), F(2,5), F(1), True),
         (F(1,4), F(3,4), F(1,10), F(0), False)],
    ]

def main():
    started, cpu = time.monotonic(), time.process_time()
    protocol = json.loads((HERE/'PROTOCOL_FROZEN.json').read_text())
    assert protocol['status'] == 'FROZEN_NOT_EXECUTED'
    for name, value in protocol['pins'].items():
        data = (HERE/name).read_bytes()
        assert len(data) == value['bytes'] and hashlib.sha256(data).hexdigest() == value['sha256']
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (256*1024*1024, 256*1024*1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (128*1024, 128*1024))
    signal.alarm(10)
    results, vertices = [], 0
    log = (HERE/'EVENTS.jsonl').open('x')
    try:
        for case_index, rows in enumerate(fixtures()):
            for c, kappa, tau in product((F(0),F(1,50),F(1,5)), (F(0),F(1,20),F(1,5),F(1)), (F(1),F(1,5),F(1,20))):
                best, knots = compiled(rows,c,kappa,tau)
                plans = product(*[(F(0),) if r[4] else (F(0),F(1)) for r in rows])
                all_values = []
                for plan in plans:
                    all_values.append(reference(rows, plan,c,kappa,tau));vertices += 1
                assert best[0] == max(all_values)
                assert reference(rows,best[2],c,kappa,tau) == best[0]
                row = {'case':case_index,'c':str(c),'kappa':str(kappa),'tau':str(tau),'eta':str(best[1]),'keep':[str(x) for x in best[2]],'optimal_value':str(best[0]),'knots':knots,'vertex_reference_equal':True}
                results.append(row);log.write(json.dumps(row)+'\n');log.flush();os.fsync(log.fileno())
        grid_checked = 0
        rows = fixtures()[1]
        bound = compiled(rows,F(1,50),F(1,5),F(1,20))[0][0]
        for x in product((F(0),F(1,4),F(1,2),F(3,4),F(1)),repeat=3):
            assert reference(rows,x,F(1,50),F(1,5),F(1,20)) <= bound
            grid_checked += 1
        p1 = merge([(F(0),F(1))]);p2=merge([(F(1,10),F(1))])
        c1 = merge([(F(1),F(1,100)),(F(-1,4),F(99,100))])
        pooled_parent = merge([(x, p/2) for pmf in (p1,p2) for x,p in pmf.items()])
        pooled_child = merge([(x,p/2) for pmf in (c1,p2) for x,p in pmf.items()])
        assert tail(p1,F(1,20)) == tail(c1,F(1,20)) == 0
        assert tail(pooled_parent,F(1,20)) == F(1,10)
        assert tail(pooled_child,F(1,20)) == F(19,100)
        mean_gain = sum((x*p for x,p in pooled_parent.items()),F(0))-sum((x*p for x,p in pooled_child.items()),F(0))
        assert mean_gain == F(19,160)
        assert mean_gain/(tail(pooled_child,F(1,20))-tail(pooled_parent,F(1,20))) == F(95,72)
        eta0 = F(1,10)
        child_h = sum((p*hinge(x-eta0) for x,p in pooled_child.items()),F(0))
        assert child_h == F(9,2000)
        band_checks = 0
        for q,lam,f in product((F(1,2),F(3,5),F(3,4),F(1)),(F(0),F(1,2),F(2),F(10)),(F(0),F(17,100),F(1))):
            def g(eta):return 2*q-1-lam*(q*hinge(f-1-eta)+(1-q)*hinge(f+1-eta)-hinge(f-eta))
            delta=lam*(1-q)-(2*q-1)
            if delta>0:
                low=f-delta/(lam*q);high=f+delta/(lam*(1-q))
                assert g(low)==g(high)==0
                assert g((low+high)/2)<0
                assert g(low-1)>=0 and g(high+1)>=0
            else:
                assert all(g(eta)>=0 for eta in (f-2,f-1,f,f+1,f+2))
            band_checks += 1
        result = {'schema':'hepta.global-ndu-risk.exact-fixtures.v1','status':'PASS','finite_objective_cases':len(results),'exhaustive_deterministic_reference_evaluations':vertices,'quarter_grid_mixture_checks':grid_checked,'analytic_band_structures':band_checks,'counterexample':{'per_world_risk_pass':True,'mixture_parent_CVaR':'1/10','mixture_child_CVaR':'19/100','mean_gain':'19/160','kappa_break_even':'95/72','shared_eta0':'1/10','child_hinge':'9/2000'},'real_model_forwards':0,'real_worlds_or_graphs':0,'real_PMF_or_DP':0,'native_or_VM':0,'external_solver_calls':0,'gradient_or_fitting_steps':0,'cpu_seconds_before_result_write':time.process_time()-cpu,'wall_seconds_before_result_write':time.monotonic()-started,'max_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        raw=(json.dumps(result,indent=2)+'\n').encode();assert len(raw)<=128*1024
        with (HERE/'RESULT.json').open('xb') as out:out.write(raw);out.flush();os.fsync(out.fileno())
        print(raw.decode())
    finally:
        log.close()
        signal.alarm(0)

if __name__=='__main__':
    main()
