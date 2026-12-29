"""Verify chronology, missing outcomes, convex optimality and state correction after all commitments."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path

from pm import (check,sha,np,source,HEADER,RECORD,LEADS,WINDOW,STRIDE,N,END,MISSING,OFFSET,PLAN,
                SOURCES,HERE,FIELDS,METHODS,solution,centered,Q,SCALE,row)

EPS=1.e-10


def readback(inputs,private,receipt):
    info=json.loads(receipt.read_bytes())
    check(info['plan']==PLAN and info['sources']==SOURCES and info['issuer']==sha((HERE/'pm.py').read_bytes()),'pins')
    check(tuple(info['methods'])==METHODS and tuple(info['leads'])==LEADS and tuple(info['fields'])==FIELDS,'order')
    check(info['steps']==N and info['issued']==3*N and info['full_passes']==2*N and
          info['materialized_bytes']==N*3*3*1025*4,'counts')
    raw=source(inputs)
    r=info['receipt']
    path=private/'sealed.bin'
    width=HEADER.size+32+8*math.prod(RECORD)
    check(path.stat().st_size==N*width==r['bytes'] and len(r['seals'])==N,'size')
    trace=sha256()
    chain=sha256()
    stream=sha256()
    values=np.empty((N,)+RECORD,'<f8')
    outcome=np.zeros((N,3),'<f8')
    mask=np.zeros((N,3),dtype=bool)
    previous=0
    with path.open('rb') as f:
        for j in range(N):
            size=j*STRIDE+WINDOW
            for entry in raw[previous:size]:trace.update(entry+b'\n')
            previous=size
            data=f.read(width)
            check(HEADER.unpack_from(data)==(j,size,trace.digest(),chain.digest()),'order')
            stamp=sha256(data[:-32]).digest()
            check(stamp==data[-32:] and stamp.hex()==r['seals'][j],'receipt')
            chain.update(stamp)
            stream.update(data)
            values[j]=np.frombuffer(data,dtype='<f8',offset=HEADER.size,count=math.prod(RECORD)).reshape(RECORD)
            for i,h in enumerate(LEADS):
                key=raw[size+h-1].split(b',')[5].strip().lower().decode('ascii')
                if key not in MISSING:
                    outcome[j,i]=float(key)
                    mask[j,i]=True
    for entry in raw[previous:END]:trace.update(entry+b'\n')
    check(r['count']==END and r['remain']==43824-END and r['prefix']==trace.hexdigest() and
          chain.hexdigest()==r['chain'] and stream.hexdigest()==r['stream'],'final')
    check(mask.sum(axis=0).tolist()==info['valid'] and (~mask).sum(axis=0).tolist()==info['skipped'],'observed')
    check(sha(mask.tobytes())==info['digest']['masks'] and sha(outcome.tobytes())==info['digest']['targets'],'target hash')
    check(np.isfinite(values).all() and np.all(values[...,1]>0) and np.isfinite(outcome).all(),'domain')
    z=(outcome-values[...,0])/values[...,1]
    y=np.where(mask,.5+.5*z/(1+abs(z)),0.)
    p=values[...,OFFSET:]
    check(p.min()>=1/16 and p.max()<=15/16,'clip')
    return info,values,outcome,mask,y,p


def risk_bound(x,w,y,base,physical):
    errors=x-y[:,None]
    changes=errors[:,:,None]*errors[:,None,:]
    end=np.cumsum(changes,axis=0)+np.eye(12)
    start=np.concatenate((np.eye(12)[None],end[:-1]))
    k=(start@w[...,None])[...,0]
    prices=(k*w).sum(axis=1,keepdims=True)
    residual=np.where(w>0,abs(k-prices),np.maximum(prices-k,0.))
    peak=float(residual.max())
    check(w.min()>=0 and np.max(abs(w.sum(axis=1)-1))<1e-12 and peak<=1e-9,'optimality')
    matrix=errors.T@errors
    fallback=bool(np.linalg.matrix_rank(matrix)<12)
    if fallback:
        c=np.eye(12)[matrix.diagonal().argmin()]
    else:
        c=solution(matrix)
        check((matrix@c).min()>=c@matrix@c-1e-9,'best fixed convex')
    g=(errors*np.linalg.solve(end,errors[...,None])[...,0]).sum(axis=1)
    check(g.min()>=-1e-12 and g.max()<1 and g.sum()<=np.linalg.slogdet(end[-1])[1]+1e-8,'leverage')
    optimum=float(np.sum((errors@c)**2))
    cost=(base-y)**2
    bound=float(c@c-1/12+np.sum(cost*g*(2-g)))
    gap=abs(physical-base)
    extra=float(np.sum(gap*(2-gap)))
    nominal=float(cost.sum()-optimum)
    realized=float(np.sum((physical-y)**2)-optimum)
    return dict(kkt_peak=peak,best_single_fallback=fallback,optimal=optimum,
                nominal=nominal,physical=realized,nominal_bound=bound,physical_bound=bound+extra,
                passed=bool(nominal<=bound+1e-8 and realized<=bound+extra+1e-8))


def controls(z,p,mask,y,info):
    x=p[...,:12]
    w=z[...,12:24]
    costs=(x-y[...,None])**2
    nominal=np.zeros((N,3,8))
    bounds=[]
    def dot(a,b):
        return np.sum(a*b,axis=-1)
    def exp(v):
        a=np.exp(v-v.max(axis=-1,keepdims=True))
        return a/a.sum(axis=-1,keepdims=True)
    for i in range(3):
        ok=mask[:,i]
        ids=np.flatnonzero(ok)
        check(len(ids)>0,'empty lead')
        bounds.append(risk_bound(x[ok,i],w[ok,i],y[ok,i],p[ok,i,17],p[ok,i,27]))
        counts=np.searchsorted(ids,np.arange(N))
        cumulative=np.concatenate([np.zeros((1,12)),np.cumsum(costs[ok,i],axis=0)])
        recent=np.zeros((N,10))
        for j,n in enumerate(counts):
            if n:recent[j]=costs[ids[max(0,n-28):n],i,:10].mean(axis=0)
        leader=x[np.arange(N),i,recent.argmin(axis=1)]
        leader[counts==0]=x[counts==0,i,:10].mean(axis=1)
        fast=dot(x[:,i,:10],exp(-32*recent))
        frozen=w[:,i].copy()
        if (counts>=64).any():
            frozen[counts>=64]=w[np.flatnonzero(counts>=64)[0],i]
        reverse=np.maximum(1/6-w[:,i],0.)
        nominal[:,i]=np.column_stack([leader,fast,x[:,i].mean(axis=1),dot(x[:,i],frozen),
                           dot(x[:,i],np.roll(w[:,i],3,axis=-1)),dot(x[:,i],reverse/reverse.sum(axis=1,keepdims=True)),
                           dot(x[:,i],exp(-.5*cumulative[counts])),dot(x[:,i],w[:,i])])
    g=(z[...,2:12]-z[...,0:1])/z[...,1:2]
    raw=np.clip(.5+.5*g/(1+abs(g)),1/16,15/16)
    err=float(np.max(abs(nominal-p[...,10:18])))
    check(err<1e-10 and np.array_equal(raw,x[...,:10]),'credit')
    mass=sha256()
    integer=sha256()
    for raw_w,raw_x,b in zip(w.reshape(-1,12),x.reshape(-1,12),p[...,18].ravel(),strict=True):
        q=row(np.maximum(raw_w,2.**-80))[0]
        total=sum(a*v for a,v in zip(q,centered(raw_x),strict=True))
        a,r=divmod(total,Q)
        rounded=a+int(2*r>Q or (2*r==Q and a%2!=0))
        check(b==.5+rounded/SCALE,'native')
        mass.update(np.asarray(q,dtype='<u8').tobytes())
        integer.update(np.asarray(rounded,dtype='<i8').tobytes())
    check(mass.hexdigest()==info['digest']['masses'] and integer.hexdigest()==info['digest']['native'],'whole native trace')
    return dict(credit_peak=err,integer_readouts=3*N,bounds=bounds)



def causal_probes(inputs,z,info):
    # Independently reconstruct missingness and every pair of EMA streams.
    records=source(inputs)[:END]
    series=np.empty((END,7),float)
    for j,r in enumerate(records):
        words=r.decode('ascii').split(',')
        for i,v in enumerate(words[5:9]+words[10:]):
            series[j,i]=np.nan if v.strip().lower() in MISSING else float(v)
    missing=np.isnan(series)
    last=np.maximum.accumulate(np.where(missing,-1,np.arange(END)[:,None]),axis=0)
    filled=np.where(last>=0,series[np.maximum(last,0),np.arange(7)],0.)
    receipt=info['receipt']
    lengths=np.arange(END)[:,None]-last
    check(missing.sum(axis=0).tolist()==receipt['missing'] and
          (last<0).sum(axis=0).tolist()==receipt['default'] and
          lengths.max(axis=0).tolist()==receipt['longest'],'missingness')
    hourly=np.empty((N,25,4),float)
    for start in range(0,N,32):
        idx=np.arange(start,min(N,start+32))
        h=filled[STRIDE*idx[:,None]+np.arange(WINDOW)]
        mu=h.mean(axis=1)
        sd=np.sqrt(h.var(axis=1)+1e-8)
        check(np.max(abs(mu[:,0:1]-z[idx,:,0]))<1e-9 and
              np.max(abs(sd[:,0:1]-z[idx,:,1]))<1e-9,'rolling scale')
        values=(h[:,-25:]-mu[:,None])/sd[:,None]
        hour=values/(1+abs(values))
        hourly[idx]=hour[:,:,[0,1,2,4]]
    return hourly,filled


def running(values):
    out=np.empty(values.shape[:-1]+(8,))
    smooth=np.zeros(values.shape[1:-1]+(8,))
    rate=np.array([.5]*4+[.125]*4)
    for i,x in enumerate(values):
        smooth=smooth*(1-rate)+np.concatenate([x,x],axis=-1)*rate
        out[i]=smooth
    return out


def ridge_checks(z,p,mask,y,hours):
    b=p[...,18]
    before=np.zeros_like(y)
    before[1:]=np.where(mask[:-1],y[:-1]-b[:-1],0.)
    r=np.clip(2*np.stack((p[...,0]-.5,p[...,3]-b,p[...,7]-b,before),axis=-1),-1.,1.)
    old=running(r)
    hourly=running(hours.reshape(N*25,4)).reshape(N,25,8)[:,-1]
    proxy=np.column_stack([hourly[:,:4]-hourly[:,4:],abs(hours[:,-1]-hourly[:,4:])])
    m=np.concatenate([old,np.broadcast_to(hourly[:,None],old.shape)],axis=-1)
    def cutoff(x):
        return x/np.maximum(1.,4*np.sum(abs(x),axis=-1,keepdims=True))
    def dot(a,b):
        return np.sum(a*b,axis=-1)
    def sum_before(values):
        v=np.zeros_like(values)
        v[1:]=np.cumsum(values[:-1],axis=0)
        return v
    peaks={'ema':float(np.max(abs(m-z[...,24:40]))),
           'surrogate':float(np.max(abs(proxy[:,None,:]-z[...,56:64])))}
    clip=lambda x:np.clip(x,1/16,15/16)
    def note(k,a,b):
        peaks[k]=max(peaks.get(k,0.),float(np.max(abs(a-b))))
    for i in range(3):
        good=mask[:,i]
        signed=(y[:,i]-b[:,i])*good
        for j,X in enumerate((m[:,i,:8],m[:,i,8:],m[:,i])):
            A=4*np.eye(X.shape[1])+sum_before(X[:,:,None]*X[:,None,:]*good[:,None,None])
            v=sum_before(X*signed[:,None])
            u=np.linalg.solve(A,v[...,None])[...,0]
            M=b[:,i]+dot(X,cutoff(u))
            note(METHODS[19+j],p[:,i,19+j],clip(M))
        note('unclipped_M',M,z[:,i,70])
        # The lower block of a single 24-dimensional ridge fit is the Schur-complement solution.
        for k,f in enumerate((proxy,z[:,i,40:48],z[:,i,48:56])):
            joint=np.column_stack([X,f])
            gram=4*np.eye(24)+sum_before(joint[:,:,None]*joint[:,None,:]*good[:,None,None])
            rhs=sum_before(joint*signed[:,None])
            full=np.linalg.solve(gram,rhs[...,None])[...,0]
            gamma=cutoff(full[:,16:])
            P=np.linalg.solve(gram[:,:16,:16],gram[:,:16,16:])
            residual=f-(X[:,None,:]@P)[:,0]
            delta=dot(residual,gamma)
            alpha=np.clip((1/256+sum_before(delta*(y[:,i]-M)*good))/(1/128+sum_before(delta**2*good)),0.,1.)
            note('alpha',alpha,z[:,i,64+k])
            note('delta',delta,z[:,i,67+k])
            if k in (0,2):
                note('corrected',clip(M+alpha*delta),p[:,i,22+(k==2)])
    check(max(peaks.values())<1e-9,'joint regression')
    return peaks


def compare(control,arm):
    gain=control-arm
    return dict(mean=float(gain.mean()),leads=gain.tolist(),wins=int(np.sum(gain>EPS)),
                passed=bool(gain.mean()>EPS and np.min(gain)>EPS))


def assess(inputs,private,receipt):
    meta,z,raw,mask,y,p=readback(inputs,private,receipt)
    check(mask.any(axis=0).all(),'empty stream')
    audit=controls(z,p,mask,y,meta)
    hours,_=causal_probes(inputs,z,meta)
    cert=ridge_checks(z,p,mask,y,hours)
    loss=(p-y[...,None])**2
    u=2*p-1
    inverse=z[...,0:1]+z[...,1:2]*u/(1-abs(u))
    rawloss=(raw[...,None]-inverse)**2
    before=(raw[...,None]-z[...,2:12])**2
    risk=np.empty((3,len(METHODS)))
    rmse=np.empty_like(risk)
    early=np.empty_like(risk)
    late=np.empty_like(risk)
    pre=np.empty((3,10))
    for i in range(3):
        use=mask[:,i]
        scores=loss[use,i]
        check(len(scores)>64,'late split')
        risk[i]=scores.mean(axis=0)
        early[i]=scores[:64].mean(axis=0)
        late[i]=scores[64:].mean(axis=0)
        rmse[i]=np.sqrt(rawloss[use,i].mean(axis=0))
        pre[i]=np.sqrt(before[use,i].mean(axis=0))
    scores={}
    comparisons={}
    for j,k in enumerate(METHODS):
        v=risk[:,j]
        scores[k]=dict(mean=float(v.mean()),leads=v.tolist(),rmse=rmse[:,j].tolist(),
                       early=early[:,j].tolist(),late=late[:,j].tolist(),
                       clips_all=np.asarray(meta['clipped'])[:,j].tolist())
        if j<10:scores[k]['unclipped_rmse']=pre[:,j].tolist()
        if k!='physical':comparisons[k]=compare(v,risk[:,-1])
    credit_tests=('equal','frozen','misroute','opposite','hedge','fast')
    credit_compare={k:compare(risk[:,METHODS.index(k)],risk[:,17]) for k in credit_tests}
    credit=all(item['passed'] for item in credit_compare.values())
    ema=all(comparisons[k]['passed'] for k in ('old','hourly','combined','plain'))
    state=ema and all(comparisons[k]['passed'] for k in ('surrogate','reset','reset_same','analytic'))
    full=credit and state and all(comparisons[k]['passed'] for k in METHODS[:17])
    return dict(issued=sha(receipt.read_bytes()),plan=PLAN,methods=METHODS,leads=LEADS,
                valid=meta['valid'],omitted=meta['skipped'],regression=cert,controls=audit,scores=scores,
                analytic_vs_control=credit_compare,physical_vs_control=comparisons,
                passed=dict(credit=credit,ema=ema,state=state,full=full))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('inputs','private','receipt'):
        cli.add_argument(name,type=Path)
    x=cli.parse_args()
    print(json.dumps(assess(x.inputs,x.private,x.receipt),indent=2,sort_keys=True,allow_nan=False))
