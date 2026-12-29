"""One sealed integer comparison. No DP action or value enters controller construction."""
import base64
import hashlib
import io
import itertools
import json
import lzma
import math
import os
from pathlib import Path
import resource
import time
import sys


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def jsonfile(name):
    return json.loads(Path(name).read_bytes())


def verify():
    spec = jsonfile('FREEZE.json')
    for k,v in spec['files'].items():
        b = Path(k).read_bytes()
        require(digest(b)==v['sha256'] and len(b)==v['bytes'],'input')
    require(digest(Path('science.py').read_bytes())==spec['science_sha256'],'script')


def run():
    begin = time.perf_counter()
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    cap = 2**31
    resource.setrlimit(resource.RLIMIT_AS,(cap,cap))
    require(__debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES') and len(os.sched_getaffinity(0))==1,'CPU')
    verify()
    import numpy as np
    import torch
    import scipy
    from policy.residual_hcsn_replay_20261229 import replay
    from policy.finite_ndu_hcsn_bridge_20261229 import finite_control as finite
    from policy.residual_controller_20261229.assess import refine
    from policy.residual_controller_20261229.policy_residual import quantize
    from policy.conditional_ndu_control_20261229 import conditional as cond
    import balance
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    require(torch.get_num_threads()==1 and not torch.cuda.is_initialized(),'thread')
    spec = jsonfile('PRE_RUN.json')
    limits = spec['thresholds']
    def load(k):
        with np.load(k+'.npz',allow_pickle=False) as z:
            return dict(z)
    cont,actor = load('CONTINUOUS_SOLUTIONS'),load('ACTOR_EVALUATION')
    old = [tuple(float(t) for t in c) for c in actor['contexts']]
    new = list(itertools.product(spec['budget'],spec['deadline'],spec['cost']))
    require(len(set(new))==len(new)==48 and len(old)==37 and
            not set(new).intersection(map(tuple,cont['contexts'])) and
            np.array_equal(cont['contexts'][24:],actor['contexts']),'cohorts')
    cohort = old+new
    profile = lambda c,k:finite.Profile(units=int(k),budget=c[0],deadline_probability=c[1],service_cost=c[2])
    weights = [load('final_'+str(s)) for s in spec['old_seed_ids']]
    raw = np.array([replay.forward(w,replay.features([profile(c,12) for c in cohort]))[0] for w in weights])
    require(np.max(abs(raw[:,:37]-actor['raw_q']))<5e-13,'old actor')
    started = time.perf_counter()
    timing = dict()
    t = started
    def stamp(name):
        nonlocal t
        now = time.perf_counter()
        timing[name] = now-t
        t = now
    table = []
    for i,c in enumerate(cohort):
        for k in spec['old_k'] if i<37 else spec['new_k']:
            table.append((i,k))
    require(len(table)==458,'rows')
    balanced = [balance.solve(cohort[i],k) for i,k in table]
    challenges = balance.controls()
    stamp('balanced')
    slots = ['balanced','same_total','cold']+[name+'_'+str(seed)
        for name in ('warm','slsqp','late_only','raw','refined') for seed in spec['old_seed_ids']]
    continuous = []
    statuses = []
    for i,c in enumerate(cohort):
        if i<37:
            rows = [cont['conditional_q'][24+i]]
            rows.extend(cont['warm_q'][:,i])
            rows.extend(cont['slsqp_q'][:,i])
            rows.extend(cont['late_only_q'][:,24+i])
            rows.extend(actor['raw_q'][:,i])
            rows.extend(actor['refined_q'][:,i])
        else:
            p = profile(c,12)
            q = raw[:,i]
            cold = cond.solve(p)
            warm = [cond.solve(p,float(u[0,0])) for u in q]
            forced = [refine(p,u,-1) for u in q]
            controller = cond.ConditionalController(p)
            late = [controller.point(float(u[0,0]))[0] for u in q]
            gated = [refine(p,u,.005) for u in q]
            rows = [cold['q']]+[w['q'] for w in warm]+[x[0] for x in forced]+late+list(q)+[x[0] for x in gated]
            gaps = replay.PolicyBatch([p]*4).evaluate(q)['observed_root_budgeted_gap'].tolist()
            statuses.append(dict(context=i,raw_gap=gaps,cold_gap=cold['summary']['observed_gap'],
                       warm_gap=[w['summary']['observed_gap'] for w in warm],
                       forced=[x[1] for x in forced],gated=[x[1] for x in gated]))
        continuous.append(np.array(rows))
    continuous = np.array(continuous)
    require(continuous.shape==(85,21,5,4) and replay.feasible(continuous),'controls')
    counts = []
    for (i,k),solution in zip(table,balanced):
        y = [np.rint(k*quantize(q,k)[0]).astype('int64') for q in continuous[i]]
        m = int(y[0][0].sum())
        counts.append([solution['selected'],solution['rows'][m],*y])
    counts = np.array(counts,dtype='u1')
    require(counts.shape==(458,23,5,4) and
            (counts[:,:,:1].sum(-1)+counts[:,:,1:].sum(-1)).max()<=31 and
            all((q[:,:1].sum(-1)+q[:,1:].sum(-1)).max()<=k for q,(_,k) in zip(counts,table)), 'integer')
    stamp('continuous_controls_and_rounding')
    seal = dict(phase='all integer choices before reference scoring',slots=slots,
                counts_sha256=digest(counts.tobytes()),table_sha256=digest(np.array(table,dtype='<i4').tobytes()),
                continuous_sha256=digest(continuous.astype('<f8').tobytes()))
    with Path('SEALED.json').open('xb') as f:
        f.write(json.dumps(seal,sort_keys=True).encode())
        f.flush()
        os.fsync(f.fileno())
    # From here reference scoring may inspect every integer action. No re-selection.
    grids = load('GRID_SCORES')
    scored = load('SCORED_POLICIES')
    metrics = {}
    gates = []
    def check(key,a,b,limit='utility'):
        e = float(np.max(abs(np.asarray(a)-np.asarray(b))))
        require(math.isfinite(e),'finite')
        metrics[key] = max(metrics.get(key,0.),e)
        if e>limits[limit]:
            gates.append([key,e,limits[limit]])
    if not (challenges['guard_rejected']==8 and challenges['skew_gain']>1e-4 and
            challenges['off_target_second_difference']>1e-7):
        gates.append(['controls'])
    # Independent unconstrained four-coordinate DP. The update takes either
    # no service or one of all four single-coordinate children at the next level.
    lattice = {}
    for k in sorted(set(v for i,v in table)):
        states = finite.simplex_states(k)
        levels = states.sum(axis=1)
        idx = {tuple(a):u for u,a in enumerate(states.tolist())}
        edges = []
        groups = [np.flatnonzero(levels==m) for m in range(k+1)]
        for row in groups[:-1]:
            child = np.array([[idx[tuple(v+int(j==h) for j,v in enumerate(x))] for h in range(4)]
                              for x in states[row].tolist()])
            edges.append((row,child))
        lattice[k] = states,levels,groups,edges
    stamp('oracle_setup')
    total_states = 0
    n = len(table)
    cand = np.full((n,32),0.)
    reference = np.full_like(cand,0.)
    for h,((i,k),sol) in enumerate(zip(table,balanced)):
        p = profile(cohort[i],k)
        states,levels,groups,edges = lattice[k]
        total_states += len(states)
        output = finite.analytic_output_table(p)
        if k>=2:
            target = -(1-output)**2
            unit = p.unit_cost
            functions = [-output**2,target]
            for carry in range(k+1):
                functions.append(np.array([max(target[i:i+carry+1]-unit*np.arange(min(k-i,carry)+1))
                                           for i in range(k+1)]))
            positive = max(0.,float(np.diff(np.stack(functions),n=2,axis=1).max()))
            check('positive_second_difference',positive,0.,'curvature')
        terminal = finite.terminal_values(states,output)
        best = terminal-p.unit_cost*levels[:,None]
        for rows,children in reversed(edges):
            best[rows] = np.maximum(best[rows],best[children].max(axis=1))
        late = finite.roots(best+p.unit_cost*levels[:,None],0.,0.,p)[0]
        events = np.column_stack((terminal,late))
        probs,xi = finite.event_law(p)
        mean,z,_,_,_ = finite.projection(events,probs,xi)
        values = finite.roots(mean,-p.unit_cost*levels/p.dt,np.linalg.norm(z,axis=1),p)[0]
        scores = np.array([values[g].max() for g in groups])
        reference[h,:k+1] = scores
        cand[h,:k+1] = sol['values']
        check('per_total',scores,sol['values'])
        check('best',scores.max(),sol['value'])
        if i==37:
            original = finite.solve(p)
            check('original_dp_all_states',values,original['root_values'])
        if i<37:
            check('old_dp',scores.max(),scored['oracle_value'][i][spec['old_k'].index(k)])
    stamp('full_dp')
    model = replay.load_flow(Path('upstream'))
    physical = {k:[] for k in ('early','final','value','z')}
    for start in range(0,len(table),32):
        pairs = table[start:start+32]
        batch = replay.PolicyBatch([profile(cohort[i],k) for i,k in pairs for _ in slots])
        unit = np.array([k for i,k in pairs])
        q = (counts[start:start+32]/unit[:,None,None,None]).reshape(-1,5,4)
        budgets = torch.tensor([p.budget for p in batch.profiles],dtype=torch.float64)
        early,final,flow = replay.actual_outputs(model,torch.tensor(q,dtype=torch.float64),budgets)
        actual = replay.solve_actual(q,early.numpy(),final.numpy(),batch)
        ref = batch.evaluate(q)
        y0 = -np.expm1(-batch.alpha[:,None]*q[:,0])/batch.denominator[:,None]
        y1 = -np.expm1(-batch.alpha[:,None,None]*(q[:,:1]+q[:,1:]))/batch.denominator[:,None,None]
        check('flow',max(flow.values()),0,'flow')
        check('early',early.numpy(),y0,'output')
        check('final',final.numpy(),y1,'output')
        check('utility',actual['value'],ref['value'])
        check('projection',actual['z'],ref['z'],'z')
        for name,data in zip(physical,(early.numpy(),final.numpy(),actual['value'],actual['z'])):
            physical[name].append(data.reshape(len(pairs),23,*data.shape[1:]))
    arrays = {k:np.concatenate(v,axis=0) for k,v in physical.items()}
    check('physical_optimum',arrays['value'][:,0],[x['value'] for x in balanced])
    for h,(i,k) in enumerate(table[:74]):
        t = spec['old_k'].index(k)
        y = arrays['value'][h]
        for j in range(4):
            check('old_six_arms',y[[2,3+j,7+j,11+j]],grids['value'][j,i,t,:])
            check('old_six_arms',y[[15+j,19+j]],scored['integer_value'][j,i,t,:])
    stamp('physical_flow')
    require(not torch.cuda.is_initialized(),'GPU')
    verify()
    require(seal==jsonfile('SEALED.json') and seal['counts_sha256']==digest(counts.tobytes()),'seal')
    arrays.update(counts=counts,contexts=np.array(cohort),axis=np.array(table,dtype='<i4'),continuous=continuous,
                  candidate_totals=cand,reference_totals=reference)
    buf = io.BytesIO()
    np.savez(buf,**{k:np.ascontiguousarray(v) for k,v in arrays.items()})
    payload = lzma.compress(buf.getvalue(),preset=4)
    report = dict(ok=not gates,gates=gates[:100],total_failed=len(gates),metrics=metrics,challenges=challenges,
                  rows=n,physical_rows=n*23,early_states=total_states,balanced_totals=sum(k+1 for i,k in table),
                  seal=seal,statuses=statuses,timing=timing,input_freeze=digest(Path('FREEZE.json').read_bytes()),
                  setup_seconds=started-begin,rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  torch=str(torch.__version__),scipy=scipy.__version__,numpy=np.__version__,
                  python=sys.version.split()[0],training_steps=0,updates=0,sha256=digest(buf.getvalue()),
                  bytes=len(buf.getvalue()),xz_sha256=digest(payload),xz_bytes=len(payload))
    return dict(report=report,arrays_b85=base64.b85encode(payload).decode('ascii'))


if __name__=='__main__':
    try:
        print(json.dumps(run(),allow_nan=False,separators=(',',':')))
    except Exception as exc:
        import traceback
        print(json.dumps(dict(error=type(exc).__name__,
              frames=[[Path(s.filename).name,s.lineno] for s in traceback.extract_tb(exc.__traceback__)[-8:]])))
        sys.exit(1)
