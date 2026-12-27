"""Post-hoc causal controls with relaxed labels and continuation constraints."""
from core import *
from first import first
from search import beam,tune
from upper import public_witness


def read(p,t,c,x,subset):
    # Real margins are still required wherever constraints are retained.
    exact=forward(c,x)[0]
    vector=float(np.linalg.norm(x))
    out=dict(l2=vector,model_gap=float(exact[subset].min()),full_gap=float(exact.min()),
             model_words=int(np.count_nonzero(x[196:])))
    if vector>R:
        return out
    actor,rec=joint_read(x)
    states,acts,labels=check(p,t)
    acts.update({k:4+int(z)for k,z in labels.items()})
    margins=[]
    lost=[]
    trace=[]
    for i,(key,state) in enumerate(states.items()):
        q=actor.predict(p,state)['q']
        action=acts[key]
        rivals=[j for j,m in enumerate(CTX.legal(p,state)) if m and j!=action]
        rival=max(rivals,key=lambda j:q[j])
        if q[action]-q[rival]<LIMIT:
            lost.append([i,action,rival,float(q[action]-q[rival])])
        if i in (3,9,15,16):
            trace.append([i,action,rival,float(q[action]-q[rival])])
        for j in rivals:
            if action>=4 and j>=4:continue
            if action<=3 and j==0:continue
            margins.append(q[action]-q[j])
    assert np.max(abs(np.array(margins)-exact))<1.e-11
    out.update(receipt=rec,passed_subset=bool(np.array(margins)[subset].min()>=LIMIT),
               lost=lost,pivots=trace,full=bool(public_witness(p,t,x)))
    return out


def run(p,t,c):
    states,actions,labels=check(p,t)
    assert len(labels)==19 and len(states)==30
    term=np.array([key in labels for key in states])[c.index]
    signed=term&(np.abs(c.competition[:,:3]).sum(1)==0)
    assert np.count_nonzero(signed)==len(labels)
    result={}
    for name,subset in [('sign',signed),('submit',term),('except_repair3',c.index!=3),
                        ('except_read15',c.index!=15)]:
        d=c._replace(index=c.index[subset],competition=c.competition[subset])
        rows=beam(d,6,4,8)
        trials=[]
        for stage in rows:
            chosen=[]
            for positions,(cost,values) in stage:
                x,w,_=tune(d,positions,values)
                chosen.append((float(x@x),x,list(positions),w.tolist()))
            _,x,loc,v=min(chosen,key=lambda z:z[0])
            trials.append(float(np.linalg.norm(x)))
            direct=read(p,t,c,x,subset)
            if direct.get('passed_subset',False):
                break
        coords=[divmod(j,86) for j in loc]
        g,opt=sqp(d,coords)
        gradient=read(p,t,c,g,subset)
        result[name]=dict(constraints=int(sum(subset)),best=trials,direct=direct,hidden=coords,
                          delta=v,sqp=gradient,calls=int(opt.nfev))
    return result


if __name__=='__main__':
    print(json.dumps({'627':run(*get()),'10':run(*first()[1:]),
        'source':{f:digest(HERE/f)for f in ('localize.py','upper.json','first.json')}},
        indent=2,sort_keys=True))
