"""Evaluation phase. Independent law loaded after both public decisions were sealed."""
from shared import F,np,tag,record,clock,Counter
from route import ARMS,SAFE,SETUPS
from schedule_scoring import worldscores,aggregate
from finite import SAVE,audit

def metrics(table):
    row,raw,z=aggregate(table,None)
    return row,raw

def both_laws():
    from experiment import E6,context,codec
    from edits import OWN
    auditlaw=context.load_independent(codec.decode(E6)['nominal_raw'],31)
    return [('learned',OWN),('independent',auditlaw)]

def floor(tasks):
    quote=[]
    for plans,t in tasks:
        p=t['greedy']
        quote.append([int(F(p['calls'])*SAVE),int(F(p['lower'])*SAVE)])
    n=len(quote)
    a=sum(x for x,y in quote)
    b=sum(y for x,y in quote)
    return quote,dict(calls=F(a,SAVE*n).__str__(),mean=F(b,SAVE*n).__str__(),
               J=F(a+100*b,100*SAVE*n).__str__())

def local_tail(table):
    left=.05
    cost=0.
    for z,v in sorted(table[1].items(),reverse=True):
        n=min(left,v)
        cost+=n*z
        left-=n
        if left<=0:break
    assert abs(left)<1.e-13
    return cost*20

def analyze(panel,tasks,law):
    rows=[worldscores(p,law,arms) for p,(arms,notes) in zip(panel,tasks,strict=True)]
    report={}
    measurements={}
    for k in ARMS:
        tables=[v[k] for v in rows]
        z,raw=metrics(tables)
        local=np.array([local_tail(t) for t in tables])
        values=np.column_stack([raw[:,0],-local,-raw[:,3],raw[:,0]-.25*local-.01*raw[:,3]])
        measurements[k]=values
        gains=values-measurements['base']
        ref=report.get('base',dict(total=z))['total']
        delta={key:z[key]-ref[key] for key in z}
        risk=np.min(gains,axis=0)
        if k in SAFE:
            assert risk.min()>=-1e-10
            assert abs(delta['accuracy'])<1e-10
        report[k]=dict(total=z,gain=delta,world_lower=risk.tolist(),
              losses=(gains< -1e-10).sum(0).tolist(),wins=(gains>1e-10).sum(0).tolist())
    sample,certain=audit(panel,tasks,law)
    for i,(u,v) in enumerate(sample):
        measured=measurements['greedy'][i]-measurements['base'][i]
        assert 1.e-10>measured[2]-u/SAVE>=-1e-10
        assert 1.e-10>measured[0]-v/SAVE>=-1e-10
    check=report['greedy']['gain']
    for k,sign in [('J',1),('calls',-1),('CVaR95',-1),('mean',1)]:
        assert abs(sign*check[k]-float(F(certain[k])))<1.e-10
    hits={}
    for k in ('greedy','bp','prune','compiled'):
        diff=measurements[k][:,3]-measurements['greedy'][:,3]
        hits[k]=[int(sum(diff>1.e-10)),int(sum(diff< -1.e-10))]
    return dict(arms=report,finite=certain,against_greedy=hits),sample
