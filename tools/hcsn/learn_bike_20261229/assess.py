"""Verify every sealed exposure, KKT certificate, readout and score after issue."""
from hashlib import sha256
import argparse
import json
from pathlib import Path
import math
from bike import (FIELDS, LEADS, METHODS, PLAN, SOURCES, HERE, HEADER, WINDOW, STRIDE, OFFSET,
                  RECORD, S, N, source, np, sha, check, solution)

EPS=1e-10


def unpack(inputs,private,receipt):
    meta=json.loads(receipt.read_bytes())
    check(meta['plan']==PLAN and meta['sources']==SOURCES,'protocol')
    check(meta['issuer']==sha((HERE/'bike.py').read_bytes()),'source')
    check(tuple(meta['fields'])==FIELDS and tuple(meta['leads'])==LEADS and tuple(meta['methods'])==METHODS,'axes')
    check(meta['steps']==N and meta['issued']==N*21 and meta['row_bytes']==N*21*3*1025*4,'counts')
    rows=source(inputs)
    r=meta['receipt']
    link=sha256()
    chain=sha256()
    stream=sha256()
    n=math.prod(RECORD)
    width=HEADER.size+n*8+32
    path=private/'sealed.bin'
    check(r['bytes']==path.stat().st_size==N*width and len(r['seals'])==N,'length')
    record=np.empty((N,)+RECORD,'<f8')
    raw=np.empty((N,)+S,'<f8')
    position=0
    with path.open('rb') as f:
        for t in range(N):
            size=WINDOW+t*STRIDE
            for s in rows[position:size]:link.update(s+b'\n')
            position=size
            payload=f.read(width)
            check(HEADER.unpack_from(payload)==(t,size,link.digest(),chain.digest()),'prefix')
            stamp=sha256(payload[:-32]).digest()
            check(stamp==payload[-32:] and stamp.hex()==r['seals'][t],'frame')
            chain.update(stamp)
            stream.update(payload)
            record[t]=np.frombuffer(payload,dtype='<f8',count=n,offset=HEADER.size).reshape(RECORD)
            for h,lead in enumerate(LEADS):
                raw[t,h]=[float(z) for z in rows[size+lead-1].split(b',')[-7:]]
    for s in rows[position:position+max(LEADS)]:link.update(s+b'\n')
    check(position+max(LEADS)==r['count']==17371 and r['remain']==8,'final')
    check(link.hexdigest()==r['prefix'] and chain.hexdigest()==r['chain'] and stream.hexdigest()==r['stream'],'seal')
    check(sha(raw.tobytes())==meta['digest']['targets'],'outcomes')
    check(np.isfinite(record).all() and np.min(record[...,1])>0,'finite records')
    z=(raw-record[...,0])/record[...,1]
    y=.5+z/(2+2*np.abs(z))
    p=record[...,OFFSET:]
    check(np.min(p)>=1/16 and np.max(p)<=15/16,'probabilities')
    return meta,record,raw,y,p


def prior(x):
    total=np.zeros_like(x)
    total[1:]=np.cumsum(x[:-1],axis=0)
    return total


def distribution(x):
    t=np.exp(x-np.max(x,axis=-1,keepdims=True))
    return t/t.sum(axis=-1,keepdims=True)


def control(z,y,p):
    x=p[...,:12]
    w=z[...,12:24]
    b=p[...,18]
    raw=(z[...,2:12]-z[...,0:1])/z[...,1:2]
    primary=np.clip(.5+.5*raw/(1+abs(raw)),1/16,15/16)
    cost=(x-y[...,None])**2
    recent=np.zeros_like(cost[...,:10])
    for i in range(1,N):
        recent[i]=cost[max(0,i-28):i,...,:10].mean(axis=0)
    def dot(a,b):
        return np.einsum('...i,...i->...',a,b)
    leader=np.take_along_axis(x[...,:10],recent.argmin(axis=-1,keepdims=True),axis=-1)[...,0]
    leader[0]=x[0,...,:10].mean(axis=-1)
    fast=dot(x[...,:10],distribution(-32*recent))
    frozen=w.copy()
    frozen[64:]=w[64]
    anti=np.maximum(0.,1/6-w)
    alt=np.stack((leader,fast,x.mean(axis=-1),dot(x,frozen),dot(x,np.roll(w,3,axis=-1)),
                  dot(x,anti/anti.sum(axis=-1,keepdims=True)),dot(x,distribution(-.5*prior(cost))),
                  dot(x,w)),axis=-1)
    old=np.zeros_like(y)
    old[1:]=y[:-1]-b[:-1]
    r=np.clip(2*np.stack((x[...,0]-.5,x[...,3]-b,x[...,7]-b,old),axis=-1),-1,1)
    smooth=np.zeros((N,*S,8))
    v=np.zeros(S+(8,))
    rate=np.array([.5]*4+[.125]*4)
    for i in range(N):
        v=(1-rate)*v+rate*np.concatenate((r[i],r[i]),axis=-1)
        smooth[i]=v
    def residual(a):
        base=4*np.eye(a.shape[-1])+prior(a[...,None]*a[...,None,:])
        rhs=prior((y-b)[...,None]*a)
        t=np.linalg.solve(base,rhs[...,None])[...,0]
        u=t/np.maximum(1,4*abs(t).sum(axis=-1,keepdims=True))
        return np.clip(b+dot(u,a),1/16,15/16)
    clean=np.stack([residual(a) for a in (r,smooth,z[...,32:40])],axis=-1)
    reset=residual(z[...,24:32])
    analytical=np.concatenate((primary,alt,b[...,None],clean),axis=-1)
    peaks=abs(analytical-p[...,:22]).max(axis=(0,1,2))
    check(np.max(peaks)<1e-10,'historical and correction formulas')
    return dict(max_primary=float(peaks[:10].max()),max_credit=float(peaks[10:18].max()),
                max_residual=float(peaks[19:].max()),native_not_recomputed=True,
                max_corrected_reset_float_gap=float(np.max(abs(reset-p[...,23]))))


def bounds(z,y,p):
    d=p[...,:12]-y[...,None]
    w=z[...,12:24]
    check(np.min(w)>=0 and np.max(abs(w.sum(axis=-1)-1))<1e-12,'simplex')
    k=np.broadcast_to(np.eye(12),S+(12,12)).copy()
    errors=[]
    levy=np.zeros(S)
    det=np.zeros(S)
    for i in range(N):
        r=(k@w[i,...,None])[...,0]
        price=(r*w[i]).sum(axis=-1,keepdims=True)
        tolerance=np.where(w[i]>0,abs(r-price),np.maximum(0,price-r))
        errors.append(np.max(tolerance))
        k+=d[i,...,None]*d[i,...,None,:]
        g=np.sum(d[i]*np.linalg.solve(k,d[i,...,None])[...,0],axis=-1)
        check(g.min()>=-1e-13 and g.max()<1,'leverage')
        levy+=(p[i,...,17]-y[i])**2*g*(2-g)
        det+=g
    check(max(errors)<1e-9,'optimality')
    raw=k-np.eye(12)
    comparator=[]
    fallback=[]
    for idx,t in enumerate(raw.reshape(-1,12,12)):
        if np.linalg.matrix_rank(t)<12:
            c=np.eye(12)[t.diagonal().argmin()]
            fallback.append(idx)
        else:
            c=solution(t)
            check((t@c).min()>=c@t@c-1e-9,'post-hoc comparator')
        comparator.append(c)
    combo=np.stack(comparator).reshape(*S,12)
    optimum=np.sum(np.sum(d*combo,axis=-1)**2,axis=0)
    nominal=np.sum((p[...,17]-y)**2,axis=0)-optimum
    actual=np.sum((p[...,25]-y)**2,axis=0)-optimum
    penalty=levy+(combo**2).sum(axis=-1)-1/12
    delta=abs(p[...,25]-p[...,17])
    added=np.sum(delta*(2-delta),axis=0)
    limits=penalty+added
    good=(nominal<=penalty+1e-8)&(actual<=limits+1e-8)
    sign,ld=np.linalg.slogdet(k)
    check(np.all(sign==1) and np.all(det<=ld+1e-8),'leverage budget')
    return dict(kkt_peak=float(max(errors)),passed=int(np.sum(good)),all_passed=bool(np.all(good)),
                singular_best_single_stream_indices=fallback,optimal_loss=optimum.tolist(),
                nominal_regret=nominal.tolist(),physical_regret=actual.tolist(),nominal_bound=penalty.tolist(),
                physical_bound=limits.tolist(),worst_nominal=float(nominal.max()),worst_physical=float(actual.max()),
                max_nominal_bound=float(penalty.max()),max_physical_bound=float(limits.max()),
                min_nominal_slack=float((penalty-nominal).min()),min_physical_slack=float((limits-actual).min()))



def compare(control,arm):
    gain=control-arm
    group=[float(gain[:,:4].mean()),float(gain[:,4:].mean())]
    lead=gain.mean(axis=-1).tolist()
    wins=int((gain>EPS).sum())
    losses=int((gain< -EPS).sum())
    return dict(wins=wins,losses=losses,ties=21-wins-losses,gain=float(gain.mean()),groups=group,leads=lead,
                passed=bool(gain.mean()>EPS and min(group+lead)>EPS and wins>=11))


def assess(inputs,private,receipt):
    meta,z,raw,y,p=unpack(inputs,private,receipt)
    independent=control(z,y,p)
    regret=bounds(z,y,p)
    inverse=2*p-1
    estimates=z[...,0:1]+z[...,1:2]*inverse/(1-abs(inverse))
    rmse=np.sqrt(np.mean((estimates-raw[...,None])**2,axis=0))
    before=np.sqrt(np.mean((z[...,2:12]-raw[...,None])**2,axis=0))
    risks=(p-y[...,None])**2
    scores=risks.mean(axis=0)
    comparisons={}
    reported={}
    for i,method in enumerate(METHODS):
        a=scores[...,i]
        s=dict(mean=float(a.mean()),groups=[float(a[:,:4].mean()),float(a[:,4:].mean())],
               by_lead=a.mean(axis=1).tolist(),by_column=a.mean(axis=0).tolist(),cell=a.tolist(),
               early=float(risks[:64,...,i].mean()),late=float(risks[64:,...,i].mean()),
               rmse=rmse[...,i].tolist(),clipped=int(np.sum(np.asarray(meta['clipped'])[...,i])))
        if i<10:s['rmse_unclipped']=before[...,i].tolist()
        reported[method]=s
        if i!=25:comparisons[method]=compare(a,scores[...,25])
    tests=('equal','frozen','misroute','opposite','hedge','fast')
    costs={k:compare(scores[...,METHODS.index(k)],scores[...,17]) for k in tests}
    timing=all(v['passed'] for v in costs.values())
    state=all(comparisons[k]['passed'] for k in ('analytic','direct','reset','reset_same','instant','smooth'))
    full=timing and state and all(comparisons[k]['passed'] for k in METHODS[:17])
    return dict(issue=sha(receipt.read_bytes()),plan=PLAN,order=dict(methods=METHODS,fields=FIELDS,
                 leads=LEADS,groups=['weather','usage']),control=independent,regret=regret,scores=reported,
                 physical_vs_control=comparisons,analytic_vs_control=costs,
                 passed=dict(credit=timing,state=state,full=full))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('inputs','private','receipt'):
        cli.add_argument(name,type=Path)
    x=cli.parse_args()
    print(json.dumps(assess(x.inputs,x.private,x.receipt),indent=2,sort_keys=True,allow_nan=False))
