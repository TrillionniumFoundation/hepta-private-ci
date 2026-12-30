"""Least-cost single-row writes and direct, integer protection checks. No test labels accepted."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import head as H
from collections import defaultdict
import numpy as np
def stored_design(data,initial):
    X={name:np.empty((len(data),n),np.int64) for name,n in H.DIM.items()}
    p=np.empty(len(data),np.int64)
    grouped=defaultdict(list)
    for i,(a,w,h,s,g) in enumerate(data):
        x=initial.coarse(w,h)
        p[i]=initial.origin(a,x)
        grouped[a].append(i)
        f=H.outputs(s,g,False)
        for key in X:X[key][i]=np.concatenate((x,f[key]))
    assert (p!=0).all() and all(np.abs(u).max()<=int(2.5*H.Q) for u in X.values())
    return X,p,{a:np.array(t,int) for a,t in sorted(grouped.items())}
def project(x,y,parent):
    # Use only integer feature vectors converted exactly to binary64.
    score=parent.copy()
    pulses=x/H.Q
    history=[]
    for iteration in range(8):
        good=score*y>0
        if good.all():break
        if good.any():
            _,singular,v=np.linalg.svd(np.unique(pulses[good],axis=0),full_matrices=False)
            basis=v[singular>max(1,singular[0])*1e-10]
        else:basis=np.empty((0,x.shape[1]))
        idx=np.flatnonzero(~good)
        prior=pulses[idx]
        f=prior-(prior@basis.T)@basis
        dist=np.linalg.norm(f,axis=1)
        rowset=set()
        proposals=[]
        for j,k in enumerate(idx):
            if dist[j]<.125:continue
            s=x[k].astype('<i4').tobytes()
            if s in rowset:continue
            rowset.add(s)
            gap=float(y[k]-score[k]/H.UNIT)
            gap+=np.sign(gap)*H.DEAD/H.UNIT
            proposals.append((abs(gap)/dist[j],s,k,j,gap))
        for cost,s,k,j,gap in sorted(proposals):
            v=f[j]
            intended=v*(gap/(v@v))
            w=H.quant(intended)
            norm=int(abs(w).sum())
            if not norm or norm>H.CAP:continue
            dot=x@w
            drift=int(abs(dot[good]).max(initial=0))
            if drift>H.DEAD:continue
            after=score+H.changed(dot)
            acquired=(after*y>0)
            if not acquired[k] or abs(after[k]/H.UNIT-y[k])>.001 or not np.array_equal(after[good],score[good]):continue
            if abs(after).min()/H.UNIT<.001:continue
            history.append((w,dict(saved=int(sum(good)),new=int(sum(acquired)-sum(good)),rank=len(basis),
                   norm_Q20=norm,max_old_dot_Q40=drift,free_l2=round(float(dist[j]),9),
                   protected_radius=(H.DEAD-drift)/(norm*H.Q))))
            score=after
            break
        else:break
    return history
def build(data,outcomes,initial):
    X,previous,by_address=stored_design(data,initial)
    models={}
    audit={}
    for name,x in X.items():
        pages=[]
        notes=[]
        if name!='parent':
            for a,r in by_address.items():
                for w,summary in project(x[r],outcomes[r],previous[r]):
                    pages.append((a,w))
                    notes.append(dict(address=a,**summary))
        start=H.Model(name,initial.signs,initial.basis,initial.old,())
        model=start.extend(pages)
        models[name]=model
        audit[name]=notes
    return models,audit
def evaluate(data,models,truth=None,logs=None):
    X,prev,idx=stored_design(data,models['parent'])
    out={}
    for name,model in models.items():
        y=prev.copy()
        if truth is not None:success=prev*truth>0
        for j,(a,w) in enumerate(model.patches):
            if a not in idx:continue
            r=idx[a]
            dot=X[name][r]@w.astype(np.int64)
            updated=y[r]+H.changed(dot)
            if truth is not None:
                prior=success[r]
                assert np.array_equal(updated[prior],y[r][prior])
                new=updated*truth[r]>0
                assert int(new.sum()-prior.sum())==logs[name][j]['new']
                assert np.all(new[prior])
                success[r]=new
            y[r]=updated
        out[name]=y
    return out
def exact_rule(data,y):
    # Same anonymous observation and unanimous reviewed candidates. Unmatched/contested cases defer.
    vote=defaultdict(set)
    for item,v in zip(data,y,strict=True):vote[item].add(int(v))
    return {item:next(iter(value)) for item,value in vote.items() if len(value)==1}
