"""Cold start and warm starts. Exhaustive synthetic replies over a frozen binary grammar."""
from pathlib import Path
from itertools import product
from collections import Counter
import json
import implication as m
base=Path(__file__).parent
data=json.loads((base/'GRAPH.json').read_text())
m.Q={tuple(v):k for k,v in data['queries'].items()}
Q=data['queries']|{'0B':[0]*4,'0D':[0]*4}
def observe(st,answers):
    return tuple(min(2,x+int(any(Q[k][i]!=v for k,v in answers))) for i,x in enumerate(st))
zero=(0,0,0,0)
def walk(st,i,depth,c,seen):
    assert st[i]<=1
    live=[j for j,x in enumerate(st) if x<=1]
    limit,a=m.finish(st)
    if a=='done':
        assert live==[i]
        c[depth]+=1
        return depth
    assert set(Q[a][j] for j in live)=={0,1}
    if str(st) not in seen:
        seen[str(st)]={'remaining':limit,'next':a}
    ys=[Q[a][i]] if st[i] else [0,1]
    return max(walk(observe(st,[(a,y)]),i,depth+1,c,seen) for y in ys)
def check(st):
    best,plan=m.open_loop(st)
    observed={}
    for i,b in enumerate(st):
        if b>1:continue
        for flip in range(-1,best if b==0 else 0):
            z=tuple(Q[a][i]^int(t==flip) for t,a in enumerate(plan))
            assert observed.setdefault(z,i)==i
    return best
def run():
    states=set()
    for row in data['rows']:
        ordered=[[str(j)+a for a in pair] for j,pair in enumerate(row['mask'])]
        for obs in product((0,1),repeat=4):
            st=zero
            for j,g in enumerate(ordered):st=observe(st,ziplist(g,obs[j*2:j*2+2]))
            if min(st)<=1:states.add(st)
    c=Counter();cases=[];policy={}
    for st in sorted(states|{zero}):
        worst=max(walk(st,i,0,c,policy) for i,b in enumerate(st) if b<2)
        assert worst==m.finish(st)[0]
        cases.append({'state':st,'minimax':worst,'fixed':check(st),'warm':st in states})
    return dict(cold=next(r for r in cases if r['state']==zero),n_warm=len(states),
        warm_counts=dict(Counter(str((r['fixed'],r['minimax'])) for r in cases if r['warm'])),
        complete_paths=sum(c.values()),path_lengths=dict(c),cases=cases,nonterminal_policy=policy)
def ziplist(a,b):return list(zip(a,b,strict=True))
if __name__=='__main__':
    out=run()
    print({k:v for k,v in out.items() if k not in ('cases','nonterminal_policy')})
    (base/'ACTIVE.json').write_text(json.dumps(out,indent=1)+'\n')
