"""Frozen policies, public holdout response trees, and rational conservative savings."""
from base import *

DEN=1<<36
ARMS=('parent','old3','new3','four','prune')

def project(p,key):
    nodes=first(p)
    prior=target(nodes,())
    useful=bounds(p,nodes)
    trunc=early((),nodes,useful)
    tree=target(nodes,trunc)
    if tree==prior:
        return None,None
    assert trunc and link(prior,tree) is not None
    states,act,directions=check(p,tree)
    act.update({h:4+int(v) for h,v in directions.items()})
    observations=[]
    for h,s in states.items():
        pred=nodes[h][1]
        hidden=inputs(p,s,pred)
        valid=[i for i,m in enumerate(CTX.legal(p,s)) if m]
        observations.append((act[h],valid,hidden,pred['q'],float(pred['logit'])))
    t=Task(key,p,prior,tree,trunc,observations)
    lower=[sum((useful[h][k] for h in trunc),F(0)) for k in (0,1)]
    assert min(lower)>=0
    return t,lower

def material(plan):
    previous=vectors('four')
    old=plan['prior']
    assert old==['four_1','four_2','four_3']
    sources={'old3':previous[1:],'new3':vectors(plan['winner']),'four':previous}
    return {k:[player(x)[0] for x in bank] for k,bank in sources.items()}

def check_piece(t,bank):
    for j,a in enumerate(bank):
        actual=physical(t.p,a,t.tree)
        if actual is None:continue
        exact=check_gap(t,a)
        if exact>=F(GAP):
            return j,min(float(exact),float(actual)),j+1
    return -1,None,len(bank)

def evaluate(name,panel,bank):
    totals={k:dict(matched=0,root=0,later=0,lower_fee=0,lower_calls=0,
                   used=Counter(),checks=0,smallest=None,positive=0) for k in ARMS}
    unchanged=0
    routes=[]
    allroot=0
    for i,p in enumerate(panel):
        t,lower=project(p,name+str(i))
        if t is None:
            unchanged+=1
            routes.append(None)
            continue
        root=t.cut==[()]
        allroot+=int(root)
        row=[]
        for k in ARMS:
            if k=='parent':
                idx,gap,queries=-1,None,0
            elif k=='prune':
                idx,gap,queries=0,None,0
            else:
                idx,gap,queries=check_piece(t,bank[k])
            a=totals[k]
            a['checks']+=queries
            row.append(idx)
            if idx<0:continue
            a['used'][str(idx)]+=1
            a['matched']+=1
            a['root' if root else 'later']+=1
            a['lower_fee']+=int(lower[0]*DEN)
            a['lower_calls']+=int(lower[1]*DEN)
            a['positive']+=int(lower[0]+lower[1]>0)
            if gap is not None:
                a['smallest']=gap if a['smallest'] is None else min(a['smallest'],gap)
                assert a['smallest']>=GAP
        routes.append(row)
    for k,a in totals.items():
        a['fallback']=len(panel)-unchanged-a['matched']
        q=DEN*len(panel)
        a['J_lower']=str(F(100*a['lower_fee']+a['lower_calls'],100*q))
    pairs={}
    for a,b in [('new3','old3'),('new3','four')]:
        pairs[b]=Counter(str(int(r[ARMS.index(a)]>=0))+str(int(r[ARMS.index(b)]>=0))
             for r in routes if r is not None)
    return dict(n=len(panel),unchanged=unchanged,changed=len(panel)-unchanged,initial=allroot,
           arms=totals,paired=pairs,routes=tag(routes),inputs=tag(panel))

def study():
    from freeze3 import plan
    frozen=read3('frozen.json')
    assert frozen==plan()
    bank=material(frozen)
    worlds=sample(SEED,N_HOLD)
    output=dict(seed=SEED,scale=DEN,n=N_HOLD,freeze=tag(frozen),panels={})
    for name,rows in worlds.items():
        assert len(rows)==N_HOLD
        d=evaluate(name,rows,bank)
        output['panels'][name]=d
        print('panel',name,d['changed'],d['initial'],d['paired'],flush=True)
        for k,a in d['arms'].items():
            print(k,a['matched'],a['root'],a['later'],a['positive'],a['checks'],a['smallest'],
                float(F(a['lower_fee'],DEN*N_HOLD)),float(F(a['lower_calls'],DEN*N_HOLD)),
                float(F(a['J_lower'])),flush=True)
    return output

if __name__=='__main__':
    now=clock()
    output=study()
    write3('fresh.json',output,sys.argv[1])
    print('cpu',(clock()-now)*1.e-9,flush=True)
