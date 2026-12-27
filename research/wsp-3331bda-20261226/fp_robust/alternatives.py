"""Each opposed terminal vote is a constructive counterexample without an environmental prior."""
from core import (np,S,F,g,KEY,LAWS,BASE,compiled,worlds,FIT,FIT_SEED,LAM,plan,paths,
                  directed,coefficients,physical_witness,quotient,schedule,HERE,meta,json,
                  Counter,sha256,sys)
from itertools import product


def laws():
    yield 'archived',quotient(BASE['core']['raw'])
    for sd,gain,reset,center,drift in product((.36,.55,.69),(0.,.89,-.89),
                                         (1.95,.26),(1,-1),(1,-1)):
        k=256*sd**2
        m=.55*center
        d=.195*drift
        yield 'synthetic',np.array([k,.5+8*d/k,.5+8*(d+gain)/k,reset,m,m,.105])


def proof(lib,level):
    pending=[]
    n=0
    for i,p in enumerate(worlds(FIT_SEED,FIT,level)):
        tree=plan(p,g.BASE)
        w=paths(p,tree)
        ts=schedule(p)
        for key,a in tree.items():
            if a not in (4,5):
                continue
            n+=1
            if w[key]>0:
                pending.append((i,ts,json.loads(key),a))
    total=len(pending)
    trace=sha256()
    hit=[]
    for k,(origin,t) in enumerate(laws()):
        if not pending:
            break
        assert physical_witness(t)
        coef=coefficients(np.stack([t,t],1))
        todo=[]
        masses=[]
        for i,ts,s,action in pending:
            bounds=directed(lib,coef,ts,s)
            score=int(bounds[0,0]) if action==5 else -int(bounds[0,1])
            if score>0:
                trace.update(g.codec.canonical([k,i,s,action,score]))
                masses.append(score)
            else:
                todo.append((i,ts,s,action))
        if masses:
            entry=dict(index=k,origin=origin,opposed=len(masses),min_gap_units=min(masses))
            if origin=='synthetic':
                entry['theta']=t.tolist()
            hit.append(entry)
        pending=todo
    return dict(terminals=n,positive=total,unresolved=len(pending),witnesses=hit,
                digest=trace.hexdigest(),tried=k+int(bool(pending)),gap_unit=1/S)


def run():
    with compiled(trap=True) as lib:
        results={}
        for level in LAM:
            item=proof(lib,level)
            print(level,item['unresolved'],len(item['witnesses']),file=sys.stderr,flush=True)
            results[str(level)]=item
    return dict(**meta('alternatives.py','ALTERNATIVES.md'),results=results,
                worlds=FIT,seed=FIT_SEED)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
