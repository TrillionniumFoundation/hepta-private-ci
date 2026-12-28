"""Deterministic scalar diagnostics for the task-tail proofs."""
import argparse, hashlib, json, math, platform, time
from pathlib import Path
MU, GAMMA = .1, .25

def sp(x):
    return max(x, 0.) + math.log1p(math.exp(-abs(x)))

def sig(x):
    return 1/(1+math.exp(-x))

def values(b, aligned):
    signs = [-1.]*4 if aligned else [-1., -1., -1., 1.]
    return [sp(a*b)-math.log(2) for a in signs], [a*sig(a*b) for a in signs]

def prior(b):
    return MU*b*b/2 + GAMMA*(sp(b)-b/2-math.log(2))

def objective(b, k, aligned):
    return prior(b)+sum(sorted(values(b,aligned)[0],reverse=True)[:k])/k

def solution(k, aligned):
    if not aligned and k<=2:
        return 0., [1/6,1/6,1/6,.5]
    target = 1. if aligned else (k-1)/k
    lo, hi = 0., 8.
    for _ in range(100):
        b = (lo+hi)/2
        g = MU*b+GAMMA*.5*math.tanh(b/2)+sig(b)-target
        if g>0:
            hi=b
        else:
            lo=b
    q = [2/9,2/9,2/9,1/3] if not aligned and k==3 else [.25]*4
    return (lo+hi)/2, q

def run():
    begin, cpu = time.perf_counter(), time.process_time()
    counts, failures, cases = {}, [], []
    def check(group, yes, context):
        counts[group] = counts.get(group,0)+1
        if not yes:
            failures.append({'group':group,'context':context})
    for aligned in (False,True):
        for k in (1,2,3,4):
            b,q = solution(k,aligned)
            ds,gs = values(b,aligned)
            risk = sum(sorted(ds,reverse=True)[:k])/k
            r = abs(MU*b+GAMMA*.5*math.tanh(b/2)+sum(a*g for a,g in zip(q,gs)))
            gap = risk-sum(a*d for a,d in zip(q,ds))
            context = [aligned,k]
            check('dual_feasible',abs(sum(q)-1)<1e-14 and all(0<=a<=1/k for a in q),context)
            check('active_dual_gap',abs(gap)<1e-13,context)
            check('stationarity',r<1e-13,context)
            check('training_tail_bound',risk<=-prior(b)+1e-13,context)
            if aligned:
                check('common_nonzero_gain',b>0 and max(ds)<0,context)
            elif k<=2:
                check('conflicting_parent_optimal',b==0,context)
            elif k==4:
                check('mean_gain_harms_one',sum(ds)<0 and ds[-1]>0,context)

            for j in range(41):
                x=(j-20)/10
                delta,gradient=values(x,aligned)
                order=sorted(range(4),key=lambda i:(-delta[i],i))
                top=sum(delta[i] for i in order[:k])/k
                tau=delta[order[k-1]]
                check('epigraph_identity',abs(top-tau-sum(max(d-tau,0) for d in delta)/k)<1e-13,context+[x])
                for exact in (False,True):
                    w=[1/k if i in order[:k] else 0 for i in range(4)] if exact else [.25]*4
                    zeta=top-sum(a*d for a,d in zip(w,delta))
                    residual=abs(MU*x+GAMMA*.5*math.tanh(x/2)+sum(a*g for a,g in zip(w,gradient)))
                    bound=zeta+residual**2/(2*MU)
                    difference=objective(x,k,aligned)-objective(b,k,aligned)
                    check('dual_gap_nonnegative',zeta>=-1e-13,context+[x,exact])
                    check('objective_bound',-1e-13<=difference<=bound+1e-12,context+[x,exact])
                    distance=math.sqrt(max(0,2*zeta/MU+residual**2/MU**2))
                    check('parameter_bound',abs(x-b)<=distance+1e-12,context+[x,exact])
            cases.append({'aligned':aligned,'k':k,'b':b,'task_delta_nll':ds,
                          'mean_delta_nll':sum(ds)/4,'worst_delta_nll':max(ds),
                          'tail_delta_nll':risk,'objective':prior(b)+risk,
                          'worst_weights':q,'gradient_residual':r,'dual_gap':gap})

    return {'schema':'pft.task_tail.math_diagnostic.v1',
            'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'python':platform.python_version(),'mu':MU,'gamma':GAMMA,
            'checks_by_group':counts,'checks':sum(counts.values()),'failures':failures,
            'passed':not failures,'cases':cases,
            'model_calls':0,'training_updates':0,'random_samples':0,
            'wall_seconds':time.perf_counter()-begin,'cpu_seconds':time.process_time()-cpu,
            'scope':'Deterministic scalar real-theorem diagnostics in ordinary floating point; no new language-model experiment or interval-arithmetic guarantee.'}

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',required=True)
    args=parser.parse_args()
    result=run()
    destination=Path(args.out)
    destination.parent.mkdir(parents=True,exist_ok=True)
    with destination.open('x',encoding='utf-8') as handle:
        json.dump(result,handle,ensure_ascii=False,indent=2,allow_nan=False)
        handle.write('\n')
    print(json.dumps({'passed':result['passed'],'checks':result['checks'],
                      'failures':len(result['failures']),'source_sha256':result['source_sha256']},
                     sort_keys=True),flush=True)
    raise SystemExit(0 if result['passed'] else 1)
