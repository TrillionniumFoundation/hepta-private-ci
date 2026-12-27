"""Post hoc settlement of the presealed policies, with no extra candidate selection."""
from fresh import *
from score import both_laws,local_tail
from freeze3 import plan
from schedule_scoring import aggregate,worldscores
from math import comb

def declared(panel,name,bank,frozen):
    rows=[]
    stamp=[]
    for i,p in enumerate(panel):
        t,_=project(p,name+str(i))
        if t is None:
            base=target(first(p),())
            mapping={k:singleton(base) for k in ARMS}
            stamp.append(None)
        else:
            choice=dict(parent=-1,prune=0)
            for k,actors in bank.items():
                choice[k]=check_piece(t,actors)[0]
            mapping={k:singleton(t.tree if choice[k]>=0 else t.original) for k in ARMS}
            stamp.append([choice[k] for k in ARMS])
        rows.append(mapping)
    assert tag(stamp)==frozen['routes']
    return rows

def settle(worlds,maps,law,expected):
    rows=[worldscores(p,law,arms) for p,arms in zip(worlds,maps,strict=True)]
    out={}
    base=None
    for k in ARMS:
        uid=[row[k] for row in rows]
        measurements,raw,_=aggregate(uid,None)
        risk=np.array([local_tail(z) for z in uid])
        if k=='parent':
            base=measurements
            prior=raw
            loss=risk
        assert abs(measurements['accuracy']-base['accuracy'])<1.e-10
        floor_fee=F(expected[k]['lower_fee'],DEN*len(worlds))
        floor_call=F(expected[k]['lower_calls'],DEN*len(worlds))
        assert measurements['mean']-base['mean']>=float(floor_fee)-1.e-10
        assert base['calls']-measurements['calls']>=float(floor_call)-1.e-10
        assert measurements['J']-base['J']>=float(F(expected[k]['J_lower']))-1.e-10
        local=np.column_stack((raw[:,0]-prior[:,0],loss-risk,prior[:,3]-raw[:,3]))
        assert local.min()>=-1.e-10
        out[k]=dict(metrics=measurements,
              benefit={v:float((1 if v in ('mean','J') else -1)*(measurements[v]-base[v]))
                         for v in ('mean','J','calls','CVaR95')},local_strict=(local>1.e-10).sum(axis=0).tolist())
    return out

def postprocess():
    config=read3('frozen.json')
    assert plan()==config
    evidence=read3('fresh.json')
    assert tag(config)==evidence['freeze']
    bank=material(config)
    panels=sample(SEED,N_HOLD)
    policies={name:declared(rows,name,bank,evidence['panels'][name]) for name,rows in panels.items()}
    response={}
    for lawname,law in both_laws():
        response[lawname]={}
        for name,rows in panels.items():
            ref=evidence['panels'][name]
            assert tag(rows)==ref['inputs']
            out=settle(rows,policies[name],law,ref['arms'])
            response[lawname][name]=out
            print(lawname,name,[round(out[k]['benefit']['J'],10) for k in ARMS],out['new3']['benefit'],flush=True)
    return dict(fresh=tag(evidence),scores=response)
if __name__=='__main__':
    now=clock()
    result=postprocess()
    write3('post.json',result,sys.argv[1])
    print('cpu',(clock()-now)*1.e-9)
