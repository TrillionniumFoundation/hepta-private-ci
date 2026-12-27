"""Controlled local interventions, all 12 distinct and precommitted."""
from front import (np,F,CTX,known,two,new_panel,signature,search,clock,
                   incidents,tag,serial,loaded,digest,PRIOR,OUT)
from copy import deepcopy

SEED=2012169853
FILES=('DESIGN.md','front.py','panels.py','choose.py','clean.py','sharp.py','floor.py',
       'evaluate.py','experiment_front.py')
PINNED=('pool.py','matrix.py','ordered.py','cascade.py','revisit.py','residual.py',
        'witness.py','screen.py','deploy.py','confirm.py','mix.py','rounds.py')

def versions():
    return dict(prior=loaded(),seed=SEED,
              dependencies={n:digest(PRIOR/n) for n in PINNED},
              source={n:digest(OUT/n) for n in FILES})

def challenge():
    edge=two(known()['old'][0])
    rng=np.random.default_rng(SEED)
    panels=[]
    for i in (67,81,92):
        parent=edge[i]
        for k in range(4):
            p=deepcopy(parent)
            p['id']='frontier/'+str(i)+'/'+str(k)
            if k<2:
                ratios=[(31+2*k)/32]*8
            else:
                ratios=[(64+int(sign))/64 for sign in rng.choice([-1,1],8)]
            p['read_price']=[a*b for a,b in zip(p['read_price'],ratios[:6],strict=True)]
            p['latency_price']*=ratios[6]
            p['repair_price']*=ratios[7]
            if k==3:
                p['reliability']=[v+int(sign)/256 for v,sign in
                                  zip(p['reliability'],rng.choice([-1,1],6),strict=True)]
                p['failure_probability']+=1/256
            CTX.validate_public(p)
            panels.append((str(i)+'-'+str(k),p))
    sig=signature([p for _,p in panels])
    assert len(sig)==len(panels)
    for rows in list(known().values())+[edge,new_panel()]:
        assert not sig&signature(rows)
    return panels

def oldcases():
    return [(group+str(i),p) for group,i,p,old,batch,goal,item in incidents()]

def target(name,p):
    start=clock()
    old,batch,goal=search(p,'quick' if name.startswith('iid') else 'full')
    return old,batch,goal,clock()-start
