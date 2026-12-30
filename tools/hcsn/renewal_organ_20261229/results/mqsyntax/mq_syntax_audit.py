"""CPU-only synthetic verification and arithmetic checks. No input corpus required."""
from pathlib import Path
from collections import Counter
from itertools import product
from hashlib import sha256
import json,sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
from mq_orbit_single import OPEN,EMPTY,only,check,decide
from mq_syntax_bound import VIEWS,grade,bundle
from mq_syntax import allocation,align

def options():
    templates=[
     [(5,2,0),(4,1,1)],
     [(5,2,0),(4,1,1)],
     [(9,3,0),(2,1,1),(2,0,2)],
     [(7,2,0),(4,1,1),(8,4,None)],
     [(6,1,0),(6,1,1),(1,1,2)],
    ]
    rows=[]
    for i,template in enumerate(templates):
        feats={};imgs={};scores={}
        for j,(u,w,v) in enumerate(template):
            q=(80+i,(j,))
            feats[q]=(u,w);imgs[q]=OPEN if v is None else only((i+1)*10+v)
            scores[q]=u
        rows.append((feats,imgs,decide(scores,imgs,'feasible')[0]))
    return rows

def policy_test(rows,view):
    # Brute-force every admissible function on the finite input space.
    families={};indices=[];codes=[];base=[];map0=[]
    for f,m,p in rows:
        k,a,u=bundle(f,m,view)
        if k not in families:families[k]=len(families)
        ind=families[k];indices.append(ind)
        maps={v:y for y,v in u.items()};maps[None]=None
        if len(codes)<=ind:codes.append(tuple(maps))
        else:check(set(codes[ind])==set(maps),'invariant codomain')
        map0.append(maps)
        base.append(p)
        f2=dict(reversed(tuple(f.items())))
        m2={h:(OPEN if x is OPEN else only(1000-next(iter(x)))) for h,x in m.items()}
        check(k==bundle(f2,m2,view)[0],'anonymized view')
    policies=[]
    for picks in product(*codes):
        policies.append(tuple(m[picks[i]] for i,m in zip(indices,map0)))
    trials=0
    for choices in product((0,1,2,7),repeat=len(rows)):
        truth=tuple((i+1)*10+y for i,y in enumerate(choices))
        data=[(*bundle(f,m,view),p,t,None) for (f,m,p),t in zip(rows,truth)]
        output=grade(data)
        c=output['counts'];front=[0]*(len(rows)+1);maximum=protected=clean=0
        for answers in policies:
            ok=bad=lost=fixed=0
            for p,x,y in zip(base,answers,truth):
                ok+=x==y;bad+=x is not None and x!=y
                lost+=p==y and x!=y;fixed+=p is not None and p!=y and x==y
            front[lost]=max(front[lost],fixed)
            if not lost:protected=max(protected,ok)
            if not bad:clean=max(clean,ok)
            maximum=max(maximum,ok)
        for b in range(len(rows)+1):
            optimum=output['fix_curve'][min(b,len(output['fix_curve'])-1)]
            check(optimum==max(front[:b+1]),'risk frontier')
        check((maximum,protected,clean)==(c['any_policy_upper'],c['preserve_upper'],
               c['zero_error_answer_upper']),'anonymous upper')
        trials+=1
    return dict(labelings=trials,policies_per_labeling=len(policies),risk_budgets=len(rows)+1)

def interval_test():
    # Direct enumeration of all clue assignments, independently checking
    # disjoint word spans and the two side-specific ordering constraints.
    hits0=[(0,0,1,3,4,1),(0,0,2,5,5,3),(0,1,2,4,6,2),
           (1,0,1,1,2,4),(1,0,2,3,4,12),(1,1,2,1,3,8)]
    tested=0
    for mask in range(64):
        hits={0:[x for j,x in enumerate(hits0) if (mask>>j)&1],
              1:[x for j,x in enumerate(hits0) if (mask>>j)&1 or j==0]}
        for path in product((0,1),repeat=3):
            u=v=w=0
            for selected in product(*[hits[p]+[None] for p in path]):
                active=[h for h in selected if h is not None]
                pairs=[(x,y) for i,x in enumerate(active) for y in active[i+1:]]
                if any(x[-1]&y[-1] for x,y in pairs):continue
                u=max(u,sum(x[3] for x in active))
                if any(x[0]==y[0] and x[2]>y[1] for x,y in pairs):continue
                v=max(v,sum(x[3] for x in active))
                w=max(w,sum(x[4] for x in active))
            check((u,v,w)==(allocation(path,hits),align(path,hits,3),align(path,hits,4)),'alignment')
            tested+=1
    return tested

def audit():
    prior=None;tables=0;detail=0
    for name,key in [('cf','7daee97b704fc6b567c044b911c218d89d57937f0e9570f02429e9fb283fa846'),
                     ('challenge','fa1b73481c3be816a6a758e8edc481dda07ceabf542f3ca207b7c7d43d7afa7b')]:
        raw=(root/('mq_syntax_'+name+'.json')).read_bytes()
        check(sha256(raw).hexdigest()==key,'receipt')
        z=json.loads(raw)
        for k,v in z['locked'].items():check(sha256((root/k).read_bytes()).hexdigest()==v,'lock')
        for tag,d in z['result'].items():
            u=d['scores']['rank_cover']
            for arm,r in d['scores'].items():
                tables+=1
                check(r['answered']==r['correct']+r['wrong'],'coverage')
                check(r['correct']==u['correct']+r['gained']-r['lost'],'retention')
                for i,count in (('good',u['correct']),('wrong',u['wrong']),('none',7200-u['answered'])):
                    check(sum(r.get(i+'_to_'+j,0) for j in ('good','wrong','none'))==count,'transition')
            for view,b in d['bounds'].items():
                detail+=1
                opt=[0]
                for cost,gain,n in b['cost_gain_histogram']:
                    stages=[0]*(len(opt)+cost*n)
                    for k in range(n+1):
                        for i,x in enumerate(opt):
                            stages[i+k*cost]=max(stages[i+k*cost],x+k*gain)
                    for j in range(1,len(stages)):stages[j]=max(stages[j],stages[j-1])
                    opt=stages
                check(opt==b['fix_curve'],'histogram frontier')
                c=b['counts']
                check(c['old_correct']==u['correct'] and c['old_wrong']==u['wrong'],'old')
                check(c['max_fix_without_loss']==opt[0],'protect')
                check(c['preserve_upper']==u['correct']+c['can_fill_old_none']+opt[0],'protected coverage')
            if prior:
                check(prior[tag]['bounds']==d['bounds'],'consistent observations')
                check(prior[tag]['scores']['allocation']==d['scores']['allocation'],'same ablation')
        prior=z['result']
    return dict(finite_policy={v:policy_test(options(),v) for v in VIEWS},
                interval_cases=interval_test(),score_tables=tables,frontiers=detail)
if __name__=='__main__':print(json.dumps(audit(),sort_keys=True,separators=(',',':')))
