"""Evaluation only after freezing all plans. No access from the planner."""
from task import (np,MODEL,FAIL,NONE,defaultdict)
from planner import ARMS

TOL=1e-11
FIELDS=('mean','fee','accuracy','calls','reads')
CONTRAST=(('direct','strong'),('direct','act'),('direct','e6'),('single','strong'),
          ('new_rule','pure_rule'),('new_rule','direct'),('mode_unsafe','strong'))


def worldscores(p,law,plans):
    start=law.initial_mass(p['prior_distance'])
    transitions=[law.transition(t,d) for t,d in zip(p['duration'],p['drive'],strict=True)]
    emissions=[law.emission(r,np.asarray(MODEL['confusion'])) for r in p['reliability']]
    f=p['failure_probability']
    delivery={}
    def measure(path):
        if path not in delivery:
            v=start.copy()
            for j,T in enumerate(transitions):
                v=v@T
                if j<len(path):
                    e=path[j][1]
                    if e==FAIL:
                        v*=f
                    elif e!=NONE:
                        v*=(1-f)*emissions[j][:,e]
            positive=float(v[law.positive].sum())
            negative=float(v[~law.positive].sum())
            assert min(positive,negative)>=-1e-15
            delivery[path]=(max(positive,0.),max(negative,0.))
        return delivery[path]
    # A trace's path stops when the candidate submits. The target evolves to 6.
    def integrated(batch):
        output=np.zeros(len(FIELDS))
        losses=defaultdict(float)
        for w,tree in batch:
            for r in tree:
                p1,p0=measure(r.path)
                q=float(r.q)
                gain=float(w)*(q*p1+(1-q)*p0)
                miss=float(w)*(q*p0+(1-q)*p1)
                c=float(r.fee)
                mass=miss+gain
                reads=sum(a==2 for a,e in r.path)
                losses[c-1]+=gain
                losses[c+1]+=miss
                output+=np.array([gain-miss-c*mass,c*mass,gain,mass*r.n,mass*reads])
        total=sum(losses.values())
        assert abs(total-1)<TOL
        return output/total,{x:y/total for x,y in losses.items()}
    done={}
    for key,batch in plans.items():
        if batch not in done:
            done[batch]=integrated(batch)
    return {key:done[value] for key,value in plans.items()}


def shortfall(losses,batch):
    # Exact fill of the outer 5% mass, in descending loss order (binary64 arithmetic).
    tail=np.minimum(np.cumsum(batch,axis=-1),.05)
    return 20*(losses[-1]*tail[...,-1]+tail[...,:-1]@(losses[:-1]-losses[1:]))


def aggregate(items,boot):
    data,table=zip(*items,strict=True)
    values=np.stack(data)
    knots=np.array(sorted(set().union(*(t.keys() for t in table)),reverse=True))
    idx={v:k for k,v in enumerate(knots)}
    pmf=np.zeros((len(items),len(knots)))
    for j,t in enumerate(table):
        for v,p in t.items():
            pmf[j,idx[v]]=p
    assert np.max(np.abs(pmf.sum(axis=1)-1))<TOL
    avg=values.mean(axis=0)
    metrics={key:float(y) for key,y in zip(FIELDS,avg,strict=True)}
    tail=float(shortfall(knots,pmf.mean(axis=0)))
    utility=metrics['mean']-.25*tail-.01*metrics['calls']
    metrics.update(CVaR95=tail,J=utility,submit=1.)
    resampled=None
    if boot is not None:
        resampled=np.concatenate([b@(values[:,0]-.01*values[:,3])-.25*shortfall(knots,b@pmf)
                                  for b in np.array_split(boot,16)])
    return metrics,values,resampled


def score(panel,tasks,law,boot):
    tables=[worldscores(p,law,t['plans']) for p,t in zip(panel,tasks,strict=True)]
    estimates={}
    names=set(v for edge in CONTRAST for v in edge)
    for k in ARMS:
        estimates[k]=aggregate([r[k] for r in tables],boot if k in names else None)
    report={}
    for k,(current,raw,_) in estimates.items():
        entry={'actual':current}
        for ref in ('e6','act','strong'):
            old,prior,_=estimates[ref]
            delta={key:v-old[key] for key,v in current.items()}
            count=dict(drop=int(np.sum(raw[:,0]<prior[:,0]-TOL)),
                       more=int(np.sum(raw[:,3]>prior[:,3]+TOL)),
                       better=int(np.sum(raw[:,0]>prior[:,0]+TOL)),
                       fewer=int(np.sum(raw[:,3]<prior[:,3]-TOL)))
            if ((ref=='e6' and k!='mode_unsafe') or
                (ref in ('act','strong') and k in ('new_rule','pure_rule','Q','B','bias'))):
                assert not count['drop'] and not count['more'] and delta['J']>=-TOL
                assert delta['mean']>=-TOL and delta['CVaR95']<=TOL and delta['calls']<=TOL
            entry[ref]=dict(delta=delta,worlds=count)
        report[k]=entry
    for k,ref in CONTRAST:
        dv=estimates[k][2]-estimates[ref][2]
        report[k].setdefault('paired95',{})[ref]=np.quantile(dv,[.025,.975]).tolist()
    return report
