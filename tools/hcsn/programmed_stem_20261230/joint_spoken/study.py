"""Direct baselines, diagnostics and pre-defined scoring."""
import numpy as np
import base64,zlib
from features import Reference,fields,HERE,BANK,IMAGE,simple
from waveform import need,pin
from quadratic import front,write,infer,gate,rank,summary,SCALE,REG
import assign
from spoken import CUTOFF,GAP,decide


def decisions(scores,tau):
    out={}
    for k,z in scores.items():
        low,gap=(-1,tau) if k in ('old','aligned') else (CUTOFF,GAP)
        out[k]=gate(z,low,gap)
    return out


def report(scores,target,tau):
    pred=decisions(scores,tau)
    out={}
    for k,z in scores.items():
        d,v,m=rank(z)
        def coverage(f):
            n=max(1,int(len(m)*f))
            cut=np.sort(m)[-n]
            a=m>cut
            b=m==cut
            fail=d!=target
            return [n,round(float(np.sum(a&fail)+np.sum(b&fail)*(n-a.sum())/b.sum()),3)]
        out[k]=dict(top=int(np.sum(d==target)),gate=summary(pred[k],target),
                    half=coverage(.5),three_quarters=coverage(.75))
    return out


def fit(f,y):
    out={}
    for k in ['ordinary','separate','fixed','joint','delta','central']:
        x=front(f,k,spread=k!='central')
        w,c=write(x,y)
        out[k]=w
    out['linear']=assign.solve(assign.moments(f['acoustic'],y),4.)
    return out


def scores(f,w,train,y):
    z={}
    for k in ['ordinary','separate','fixed','joint','delta','central']:
        z[k]=infer(front(f,k,spread=k!='central'),w[k])
    z['mute']=infer(front(f,'mute'),w['joint'])
    z['rotate']=infer(front(f,'rotate'),w['joint'])
    z['linear']=assign.predict(f['acoustic'],w['linear'])
    z['old']=f['old']
    z['aligned']=f['aligned'].mean(1)
    t=front(train,'ordinary')
    x=front(f,'ordinary')
    centers=simple(np.eye(10)[y].T@t)
    z['centroid']=x@centers.T
    near=np.argsort(-(x@t.T),axis=1,kind='stable')[:,:5]
    z['five']=np.eye(10)[y[near]].mean(1)
    return z


def slice_inputs(f,mask):
    return {k:v[mask] for k,v in f.items()}


def packed(w):
    b=base64.b64encode(zlib.compress(w.tobytes(),9)).decode()
    return b[:len(b)//2]+'\n',b[len(b)//2:]+'\n'


def metadata(ref,weights,n):
    w=weights['joint']
    return dict(physical=IMAGE,keys=BANK,assignment=pin(w.tobytes()),features=138,
                words=10,shape=list(w.shape),scale=8192,nbytes=w.nbytes,train=n,source_tau=ref.tau,
                gate=[CUTOFF,GAP],reg=REG,tap_scale=SCALE,
                license='CC BY-SA 4.0, derived from FSDD contributors. See README_ZH.md',
                controls={k:pin(v.tobytes()) for k,v in weights.items()})


def development(ref,f,y,g):
    mask=g<3
    train=slice_inputs(f,mask)
    test=slice_inputs(f,~mask)
    w=fit(train,y[mask])
    z=scores(test,w,train,y[mask])
    result=report(z,y[~mask],ref.tau)
    sweeps={}
    for k,t in assign.transforms(f).items():
        rows=[]
        for spread,reg in [(True,v) for v in (.05,.25,1,4)]+[(False,.25)]:
            try:
                v=assign.solve(assign.moments(t[mask],y[mask],spread),reg)
            except ValueError:
                rows.append([spread,reg,'overflow'])
                continue
            score=assign.predict(t[~mask],v,spread)
            rows.append([spread,reg,int(np.sum(score.argmax(1)==y[~mask])),
                         summary(gate(score,.4,.12),y[~mask])])
        sweeps[k]=rows
    q=[]
    for level in [.1,.35,.65]:
        a=front(f,level=level)
        for reg in [.15,.85,3]:
            v,c=write(a[mask],y[mask],reg)
            score=infer(a[~mask],v)
            g1=a[~mask]@a[mask].T
            dual=(.1+g1+g1*g1)@c
            q.append(dict(tap=level,reg=reg,top=int((score.argmax(1)==y[~mask]).sum()),
                  quantized_error=float(abs(dual-score).max()),
                  gates=[summary(gate(score,l,m),y[~mask]) for l,m in
                         [(.30,.12),(.40,.18),(.45,.25),(.55,.31)]]))
    return dict(held=int((~mask).sum()),arms=result,linear=sweeps,quadratic=q)
