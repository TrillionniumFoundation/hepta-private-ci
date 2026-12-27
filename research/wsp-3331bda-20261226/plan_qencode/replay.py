"""Repeat all 194 reloads per arm. Test bias-only feasibility using difference constraints."""
from cases import *
from geometry import GAMMAS,NOISE,CAP,vector,dot,rational_solve,sq_interval
from itertools import permutations,combinations
import math,argparse


def biases(public,nodes,tree,margin):
    states,actions,labels=na.check(public,tree)
    actions.update({k:4+int(y) for k,y in labels.items()})
    constraints={}
    for k,a in actions.items():
        score=vector(nodes[k][1]['q'])
        for j,v in enumerate(CTX.legal(public,states[k])):
            if not v or j==a:
                continue
            u=a if a in (1,2,3) else 0
            z=j if j in (1,2,3) else 0
            gap=margin+score[j]-score[a]
            if (u,z) not in constraints or gap>constraints[u,z][0]:
                constraints[u,z]=(gap,k,a,j)
    return constraints


def violation(inequalities):
    best=None
    for length in (1,2,3,4):
        for path in permutations(range(4),length):
            if path[0]!=min(path):
                continue
            arcs=list(zip(path,path[1:]+path[:1]))
            if all(q in inequalities for q in arcs):
                gap=sum(inequalities[q][0] for q in arcs)
                if gap>0 and (best is None or gap>best[0]):
                    best=(gap,path)
    return best


def solve_bias(ineq):
    C=[]
    rhs=[]
    for (i,j),(v,*_) in ineq.items():
        if i==j:
            require(v<=0,'immutable row')
        else:
            C.append([int(i==a)-int(j==a) for a in (1,2,3)])
            rhs.append(v)
    for size in range(4):
        for active in combinations(range(len(C)),size):
            gram=[[dot(C[i],C[j]) for j in active] for i in active]
            try:
                y=rational_solve(gram,[rhs[i] for i in active])
            except ValueError:
                continue
            if any(v<0 for v in y):
                continue
            q=[sum((w*C[i][k] for w,i in zip(y,active)),F(0)) for k in range(3)]
            if all(dot(v,q)>=t for v,t in zip(C,rhs)):
                return q
    raise ValueError('no KKT basis')


def bias_audit(public,nodes,tree):
    weak=biases(public,nodes,tree,-2*NOISE)
    bad=violation(weak)
    if bad:
        z,path=bad
        return dict(reason='positive_cycle',total=str(z),cycle=path)
    z=solve_bias(weak)
    if dot(z,z)>CAP**2:
        return dict(reason='radius',minimum=sq_interval(dot(z,z)))
    for m in reversed(GAMMAS[1:]):
        hard=biases(public,nodes,tree,m+2*NOISE)
        if violation(hard):
            continue
        u=solve_bias(hard)
        if dot(u,u)>CAP**2:
            continue
        d=np.zeros((4,49))
        d[:3,48]=list(map(float,u))
        ok,rec=na.certify(public,tree,d)
        if ok:
            return dict(reason='recoverable',l2=rec['l2'],gap=rec['gap'])
    return dict(reason='unresolved')


def state(worlds,chosen):
    summaries={}
    receipts={}
    counterexamples={}
    official=json.loads((UP/'plans.json').read_bytes())['statistics']['compilation']
    for kind in ('direct','bp','bias'):
        source=official[kind+'_tv01']
        records=[]
        passed=[]
        failures=[]
        for i,route in chosen.items():
            p=worlds[i]
            nodes=sc.first(p)
            tree=sc.target(nodes,route)
            require(na.present(p)!=tree,'no-edit control unexpectedly correct')
            ok,meta=sc.compile_q(p,nodes,route,kind)
            require(meta.get('restored') is True,'canonical reload')
            records.append([i,ok,{k:v for k,v in meta.items() if not k.endswith('_ns')}])
            if ok:
                passed.append(meta)
            else:
                require(meta['reason']=='replay','unexpected failure')
                failures.append(i)
                if kind=='bias':
                    counterexamples[str(i)]=bias_audit(p,nodes,tree)
        summary=dict(proposed=len(records),passed=len(passed),failed={'replay':len(failures)},
                     written=sum(r['words'] for r in passed),max_l2=max(r['l2'] for r in passed),
                     min_margin=min(r['gap'] for r in passed),reloaded=len(records),
                     queries=sum(row[2]['solver'].get('calls',0) for row in records))
        require(summary==source,'public arm '+kind)
        summaries[kind]=dict(public=summary,failed_indices=failures,trace=sha(pack(records)))
        receipts[kind]=records
        print(kind,summary,flush=True)
    require(summaries['direct']['failed_indices']==summaries['bp']['failed_indices']==[675,1731],'same failures')
    require(set(summaries['direct']['failed_indices'])<=set(summaries['bias']['failed_indices']),'bias failures')
    return dict(summaries=summaries,bias=counterexamples,
                bias_reasons=dict(Counter(row['reason'] for row in counterexamples.values())),
                no_edit_recoveries=0,no_edit_n=len(chosen),
                archive=sc.E6,proposals=TV,sources={k:sha((HERE/k).read_bytes())
                    for k in ('cases.py','geometry.py','replay.py','paths.json')})


if __name__=='__main__':
    check=argparse.ArgumentParser()
    check.add_argument('--check',action='store_true')
    args=check.parse_args()
    res=state(*routes())
    path=HERE/'replay.json'
    raw=pack(res)+b'\n'
    if args.check:
        require(path.read_bytes()==raw,'repetition')
    else:
        with path.open('xb') as f:
            f.write(raw)
    print(res['bias_reasons'])
