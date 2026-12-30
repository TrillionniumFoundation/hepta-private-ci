"""All tests deterministic and synthetic. No model or external data."""
import sys
from pathlib import Path
from collections import Counter
from itertools import combinations,product
from random import Random
from time import process_time_ns,perf_counter_ns
import json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from replay_select import solve,verify


def need(ok):
    if not ok:
        raise ArithmeticError('independent check failed')


def enumerate_small(rows,cells,budget,kw):
    # Explicitly enumerate bad keys instead of summing top frequencies.
    # Minima for quotas are interpreted lexicographically as in the solver.
    bad = [sum(s,()) for s in product(*(tuple(combinations(c,r)) for c,r in cells))]
    history = kw['history']
    tasks = kw['tasks']
    best = (-1,-1)
    tested = visits = 0
    for candidate in product(*([*row,(None,0)] for row in rows)):
        tested += 1
        live = [(k,t) for (k,_),t in zip(candidate,tasks) if k is not None]
        if len(live)>kw['touch_cap']:
            continue
        uses = Counter(k for k,_ in live)
        calls = Counter(t for _,t in live)
        visits += len(bad)
        worst = max(sum(uses[k]+history.get(k,0) for k in s) for s in bad)
        if worst>budget:
            continue
        coverage = sum(min(calls[t],q) for t,q in kw['min_active'].items())
        best = max(best,(coverage,sum(s for _,s in candidate)))
    result = solve(rows,cells,budget,**kw)
    check = json.loads(json.dumps(result))
    need(verify(rows,cells,budget,check,**kw))
    got = result['best']
    need((got['quota_filled'],got['proxy'])==best)
    need(result['feasible'] or not any(k is not None for k in result['selection']))
    return tested,visits,int(not result['feasible'])


def small():
    total = [0,0,0]
    cases = 0
    for masks in product(range(8),repeat=3):
        rows = [sorted([(k,20-(7*k+3*i)%13) for k in range(3) if mask>>k & 1],
                       key=lambda p:-p[1]) for i,mask in enumerate(masks)]
        for b in range(4):
            kw = dict(tasks=[0,1,1],min_active={0:1,1:1},touch_cap=3,history={})
            val = enumerate_small(rows,[(range(3),2)],b,kw)
            total = [x+y for x,y in zip(total,val)]
            cases += 1
    exhaustive = cases
    rng = Random(8901)
    for _ in range(1400):
        n = rng.randint(0,6)
        cells = []
        history = {}
        oldrisk = 0
        for g in range(rng.randint(1,3)):
            keys = [4*g+i for i in range(rng.randint(0,4))]
            r = rng.randint(0,len(keys))
            cells.append((keys,r))
            for k in keys:
                history[k] = rng.choice((0,0,0,1,2,3,10**18))
            oldrisk += sum(sorted((history[k] for k in keys),reverse=True)[:r])
        keys = [k for group,r in cells for k in group]
        rows = [sorted([(k,rng.randint(1,11)) for k in rng.sample(keys,rng.randint(0,min(len(keys),3)))],
                       key=lambda p:-p[1]) for i in range(n)]
        kw = dict(tasks=[rng.randrange(3) for i in range(n)],
                  min_active={k:rng.randint(0,2) for k in range(3)},
                  touch_cap=rng.randint(0,n),history=history)
        val = enumerate_small(rows,cells,oldrisk+rng.randint(0,n),kw)
        total = [x+y for x,y in zip(total,val)]
        cases += 1
    return dict(all_three_by_three=exhaustive,other_instances=cases-exhaustive,
                assignments=total[0],bad_set_checks=total[1],infeasible=total[2],
                errors=0)


def cold_bound(degrees,r,b):
    d = sorted(degrees,reverse=True)
    if not r:
        return sum(d)
    return min(sum(d),b+sum(min(v,b//r) for v in d[r:]))


def capacity():
    cases = 0
    for d in product(range(4),repeat=4):
        loads = tuple(product(*(range(x+1) for x in d)))
        for r in range(5):
            table = [(sum(sorted(v,reverse=True)[:r]),sum(v)) for v in loads]
            for b in range(sum(d)+1):
                need(cold_bound(d,r,b)==max(n for w,n in table if w<=b))
                cases += 1
    return dict(degree_cases=cases,covered_at_384_keys_two_rows_each=[
                [b,cold_bound([2]*384,19,b)] for b in [0,18,19,20,30,37,38]])


def synthetic(seed=799):
    rng = Random(seed)
    rows,tasks = [],[]
    for i in range(768):
        g = i//256
        tasks.append(g)
        offset = (0,190,370)[g]
        row = [(rng.randrange(8),1450-offset+rng.randrange(60))]
        row += [(k,1050-offset-53*l+rng.randrange(40))
                for l,k in enumerate(rng.sample(range(8,384),5))]
        rows.append(row)
    return rows,tasks


def design(name):
    rows,tasks = synthetic(799 if name!='replicate' else 77331)
    cells = [(range(384),19)]
    q,b,w,h = 90,30,350,{}
    if name=='no_quota':
        q = 0
    elif name=='two_cells':
        cells = [(range(192),8),(range(192,384),8)]
    elif name=='prior':
        h = {i:2 for i in range(8)}
        b = 38
    elif name=='five_pct_selected':
        q,b,w = 127,19,384
    elif name=='fair_equal_limit':
        b = 19
    elif name=='scarce':
        b = 18
    else:
        need(name in ('primary','replicate'))
    return rows,cells,b,dict(tasks=tasks,min_active={i:q for i in range(3)},touch_cap=w,history=h)


def greedy(rows,tasks,mode):
    all_arcs = sorted([(-v,i,k) for i,row in enumerate(rows) for k,v in row])
    used = Counter()
    per_task = [0,0,0]
    value = 0
    assignment = {}
    for initial in ([True,False] if mode=='quota_cap' else [False]):
        for neg,i,k in all_arcs:
            if len(assignment)==350:
                break
            if i in assignment or (initial and per_task[tasks[i]]>=90):
                continue
            if mode in ('cap','quota_cap') and used[k]>=1:
                continue
            if mode=='robust':
                used[k] += 1
                bad = sum(sorted(used.values(),reverse=True)[:19])>30
                used[k] -= 1
                if bad:
                    continue
            assignment[i]=k
            value -= neg
            used[k] += 1
            per_task[tasks[i]] += 1
    risk = sum(sorted(used.values(),reverse=True)[:19])
    return dict(touched=len(assignment),affected_upper=risk,proxy=value,task_counts=per_task,
                meets_full_contract=min(per_task)>=90 and risk<=30)


def stress():
    rows,cells,b,kw = design('primary')
    baselines = {mode:greedy(rows,kw['tasks'],mode)
                 for mode in ('unconstrained','robust','cap','quota_cap')}
    cases = {}
    for name in ('primary','replicate','no_quota','two_cells','prior','five_pct_selected','fair_equal_limit','scarce'):
        rows,cells,b,kw = design(name)
        s = solve(rows,cells,b,**kw)
        need(verify(rows,cells,b,s,**kw))
        cases[name] = dict(feasible=s['feasible'],best=s['best'],thresholds=s['thresholds'],
                           flow_runs=len(s['proof']['duals']),budget=b,touch_cap=kw['touch_cap'])
        if name=='primary':
            need(s['feasible'] and s['best']['proxy']>baselines['quota_cap']['proxy'])
        if name=='fair_equal_limit':
            need(s['feasible'] and s['best']['proxy']>baselines['quota_cap']['proxy'])
            need(s['best']['affected_upper']==baselines['quota_cap']['affected_upper'])
        if name=='five_pct_selected':
            need(s['feasible'] and 20*s['best']['affected_upper']<=s['best']['touched'])
        if name=='scarce':
            need(not s['feasible'] and all(k is None for k in s['selection']))
    return dict(greedy=baselines,exact=cases)


def examples():
    rows = [[(0,100),(1,99)],[(0,98)]]
    cells = [([0,1],1)]
    opt = solve(rows,cells,1)
    need(opt['selection']==[1,0] and opt['best']['proxy']==197)
    bad = json.loads(json.dumps(opt))
    bad['proof']['duals'] = []
    receipt = json.loads(json.dumps(opt))
    receipt['selection'] = [0,0]
    witness = json.loads(json.dumps(opt))
    witness['proof']['duals'][0]['touch'] = -1
    forced = solve([[(1,5)]]*99,cells,100,history={0:100})
    need(forced['best']['new_affected_upper']==99 and forced['best']['affected_upper']==100)
    checks = [
        lambda:verify(rows,cells,1,bad),
        lambda:verify(rows,cells,1,receipt),
        lambda:verify(rows,cells,1,witness),
        lambda:solve(rows,cells,1,history={0:2}),
        lambda:solve(rows,cells,1,history={3:1}),
        lambda:solve(rows,cells,1,tasks=['a']),
        lambda:solve(rows,cells,1,touch_cap=3),
        lambda:solve(rows,cells,-1),
        lambda:solve(rows,[([0,1],3)],1),
        lambda:solve(rows,[([0],1),([0,1],1)],1),
        lambda:solve([[(0,3),(0,2)]],cells,1),
        lambda:solve([[(0,3),(1,4)]],cells,1),
        lambda:solve([[(0,3.0)]],cells,1),
        lambda:solve([[(False,2)]],cells,1),
        lambda:solve([[(2,2)]],cells,1)]
    for attempt in checks:
        try:
            attempt()
        except ValueError:
            continue
        raise ValueError('bad input or certificate accepted')
    synthetic,marks=synthetic_pair()
    return dict(greedy_first=100,exact=opt['best']['proxy'],
                prior_shifting=forced['best'],invalid_rejected=len(checks),
                no_transfer_assumption=dict(source_errors=0,changed=synthetic,
                                           possible_net_correct=marks))


def synthetic_pair():
    # Two completions differ only in the latent labels for new contexts.
    rows,cells,b,kw = design('primary')
    state = solve(rows,cells,b,**kw)
    proposal = [0]*384
    base = [1]*len(rows)
    new = [base[i] if k is None else proposal[k] for i,k in enumerate(state['selection'])]
    changed = sum(x!=y for x,y in zip(base,new))
    delta = [sum(int(y==z)-int(x==z) for x,y in zip(base,new)) for z in (1,0)]
    need(delta==[-changed,changed])
    return changed,delta


def main():
    command = sys.argv[1:] or ['test']
    rows,cells,b,kw = design('primary')
    if command==['proof']:
        obj = solve(rows,cells,b,**kw)
    elif command==['verify']:
        obj = json.load(sys.stdin)
        need(verify(rows,cells,b,obj,**kw))
        obj = dict(verified=True,primary=obj['best'])
    elif command==['time']:
        trials = []
        for _ in range(3):
            w,c = perf_counter_ns(),process_time_ns()
            obj = solve(rows,cells,b,**kw)
            x,y = perf_counter_ns(),process_time_ns()
            need(verify(rows,cells,b,obj,**kw))
            trials.append(dict(solve_wall_ns=x-w,solve_cpu_ns=y-c,
                verify_wall_ns=perf_counter_ns()-x,verify_cpu_ns=process_time_ns()-y))
        obj = dict(python=sys.version.split()[0],single_process=True,
                   rows=len(rows),arcs=sum(map(len,rows)),keys=384,trials=trials)
    elif command==['test']:
        obj = dict(synthetic_only=True,small=small(),degree_ceiling=capacity(),
                   examples=examples(),benchmark=stress())
    else:
        raise ValueError('use test, proof, verify or time')
    print(json.dumps(obj,sort_keys=True,indent=None if command==['proof'] else 2))


if __name__ == '__main__':
    main()
