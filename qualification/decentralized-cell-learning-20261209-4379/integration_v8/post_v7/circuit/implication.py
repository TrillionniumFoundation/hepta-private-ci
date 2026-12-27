"""Deterministic two-position observations. No access to a hidden judge or fresh labels."""
from pathlib import Path
from hashlib import sha256
from itertools import product,combinations,combinations_with_replacement
from collections import Counter
import lzma,json,random
from functools import cache

def forced(n,items):
    # Integer bitsets. Node 2*j+b means decision X_j=b. Opposite is bitwise XOR 1.
    E=[1<<a for a in range(2*n)]
    for pos,y in items:
        assert len(pos)==2 and y in (0,1) and all(0<=j<n and b in (0,1) for j,b in pos)
        u,v=[2*j+b for j,b in pos]
        if y:
            E[u^1]|=1<<u;E[v^1]|=1<<v
        else:
            E[u]|=1<<(v^1);E[v]|=1<<(u^1)
    for k in range(2*n):
        for j in range(2*n):
            if E[j]>>k&1:E[j]|=E[k]
    out=[]
    for j in range(n):
        ok=[b for b in (0,1) if not(E[2*j+b]>>(2*j+(1-b))&1)]
        if not ok:return None
        out.append(set(ok))
    return out

def robust(n,groups,budget):
    # Union over source deletions; a source may get *all* its reports wrong.
    out=[set() for _ in range(n)]
    assert 0<=budget<=len(groups)
    for drop in combinations(range(len(groups)),budget):
        a=forced(n,[item for i,g in enumerate(groups) if i not in drop for item in g])
        if a is not None:
            for j,opts in enumerate(a):out[j].update(opts)
    return out if out[0] else None

def val(r,p):return int(all(r[k]==z for k,z in p))
def space(groups,n,t):
    return [r for r in product((0,1),repeat=n) if
            sum(any(val(r,p)!=y for p,y in group) for group in groups)<=t]
def verify(groups,n,t):
    V=space(groups,n,t)
    actual=robust(n,groups,t)
    assert actual==([set(T) for T in zip(*V)] if V else None)
    return actual

def predict(a,actions):
    if a is None:return None
    answer=[key for key,row in actions.items() if all(a[k]=={z} for k,z in row)]
    assert len(answer)<=1
    return answer[0] if answer else None

def update(state,q,y):return tuple(min(2,b+int(z!=y)) for b,z in zip(state,q))
@cache
def finish(state):
    # Strict descent on sum(2-b) for an informative binary test; each is a new source.
    active=[i for i,b in enumerate(state) if b<=1]
    if len(active)<=1:return (0,'done')
    plans=[]
    for q,name in Q.items():
        if len({q[i] for i in active})<2:continue
        plans.append((1+max(finish(update(state,q,y))[0] for y in (0,1)),name))
    return min(plans)

@cache
def open_loop(state):
    pairs=[(i,j,3-state[i]-state[j]) for i,j in combinations(range(4),2)
            if max(state[i],state[j])<=1]
    for n in range(10):
        for qs in combinations_with_replacement(Q,n):
            if all(sum(q[i]!=q[j] for q in qs)>=k for i,j,k in pairs):
                return n,[Q[q] for q in qs]
    raise AssertionError('three trials per singleton test suffice')

def main():
    global Q
    data=Path(__file__).with_name('INTERVAL_PAIRS_RESULT.json.xz').read_bytes()
    assert sha256(data).hexdigest()=='dccc887b0cd580fc9919af90083cbf7aadd306be0ab7d5fdea435329908afd8b'
    d=json.loads(lzma.decompress(data))
    XY=[i['positions'] for i in d['design']]
    rules=list(product((0,1),repeat=2))
    Q={}
    for i in (0,1):
        for a,p in XY[i].items():
            q=tuple(val(r,p) for r in rules)
            if len(set(q))==2:Q.setdefault(q,str(i)+a)
    rows=[]; counts={};allstates=set()
    for record in d['records']:
        gs=[[(XY[i][a],int(all(d['historical_fit_lookup'][i][a]))) for a in m] for i,m in enumerate(record['mask'])]
        x=verify(gs,2,0)
        actual=[predict(x,actions) for actions in XY[2:]]
        assert actual==record['methods']['logic']['choices']
        row={'mask':record['mask'],'graph':actual}
        for group,t in [('none',0),('event',1),('source',1)]:
            G=[ [e] for g in gs for e in g] if group=='event' else gs
            ret=counts.setdefault(group,Counter())
            for flip in [None]+(list(range(len(G))) if t else []):
                for change in range(1,2**len(G[flip])) if flip is not None else [0]:
                    J=[[(p,y^int(i==flip and (change>>a)&1)) for a,(p,y) in enumerate(g)] for i,g in enumerate(G)]
                    z=verify(J,2,t)
                    assert z is not None
                    picks=[predict(z,actions) for actions in XY[2:]]
                    ret['groups_of_observations']+=1
                    if flip is None:row[group]=picks
                    for a,correct in zip(picks,'BD'):
                        ret['abstain' if a is None else 'correct' if a==correct else 'wrong']+=1
                    clean=verify(J,2,0)
                    for a,correct in zip([predict(clean,z) for z in XY[2:]],'BD'):
                        ret['naive_abstain' if a is None else 'naive_correct' if a==correct else 'naive_wrong']+=1
        state=tuple(sum(any(val(r,p)!=y for p,y in g) for g in gs) for r in rules)
        row.update(state=state,adaptive=finish(state),fixed=open_loop(state))
        allstates.add(state)
        rows.append(row)
    result={'rules':rules,'queries':{a:q for q,a in Q.items()},'counts':counts,'rows':rows,
        'fixed_vs_adaptive':dict(Counter(str((r['fixed'][0],r['adaptive'][0])) for r in rows)),
        'graph_holdouts':{k:sum(a!=None for r in rows for a in r[k]) for k in ('none','source','event')}}
    todo=list(allstates); policy={}
    while todo:
        st=todo.pop()
        if str(st) in policy:continue
        depth,act=finish(st)
        policy[str(st)]=[depth,act]
        if not depth:continue
        q=result['queries'][act]
        for y in range(2):
            st2=update(st,q,y)
            assert finish(st2)[0]<depth
            todo.append(st2)
    result['policy']=policy
    rng=random.Random(4379)
    n_test=0
    for n in range(2,9):
        for sample in range(64):
            truth=[rng.randrange(2) for _ in range(n)]
            graphs=[]
            for i in range(rng.randrange(2,11)):
                g=[]
                for _ in range(rng.randrange(1,4)):
                    p=[(rng.randrange(n),rng.randrange(2)) for _ in range(2)]
                    y=val(truth,p) if sample%2 else rng.randrange(2)
                    g.append((p,y))
                graphs.append(g)
            for t in [0,1]:
                verify(graphs,n,t)
                n_test+=1
    result['synthetic_consistency_checks']=n_test
    Path(__file__).with_name('GRAPH.json').write_text(json.dumps(result,indent=1)+'\n')
    print(counts,result['graph_holdouts'],result['fixed_vs_adaptive'],n_test,len(policy))
if __name__=='__main__':main()
