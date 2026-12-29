"""Replay the sealed archive, independently reconstruct credit, score and check pathwise regret."""
import json
from hashlib import sha256
import argparse
from pathlib import Path
import math

from issue import (HERE, OUT, PROTOCOL, META, sha, np, streams, check, HEADER, RECORD,
                   PARENT, WINDOW, STRIDE, LEADS, FIELDS, N, METHODS, RANGE, S)
EPS=1e-10


def link(reader,path,summary):
    size=HEADER.size+math.prod(RECORD)*8+32
    check(path.stat().st_size==size*N==summary['record_bytes'],'archive length')
    digest=sha256()
    chain=sha256()
    trace=sha256()
    t0=0
    receipt=summary['receipt']
    with path.open('rb') as f:
        for j in range(N):
            t=WINDOW+j*STRIDE
            for i in range(t0,t):
                for stream in reader:
                    digest.update(stream[i]+b'\n')
            t0=t
            raw=f.read(size)
            charge=sha256(raw[:-32]).digest()
            check(charge==raw[-32:] and charge.hex()==receipt['seals'][j],'frame')
            check(HEADER.unpack_from(raw)==(j,t,digest.digest(),chain.digest()),'record order')
            content=np.frombuffer(raw,dtype='<f8',count=math.prod(RECORD),offset=HEADER.size).reshape(RECORD)
            check(np.isfinite(content).all(),'finite output')
            trace.update(raw)
            chain.update(charge)
            yield j,t,content
        check(not f.read(1),'suffix')
    for i in range(t0,t0+max(LEADS)):
        for s in reader:
            digest.update(s[i]+b'\n')
    check(digest.hexdigest()==receipt['prefix'] and chain.hexdigest()==receipt['chain'] and
          trace.hexdigest()==receipt['stream'],'receipt')


def material(root,private,summary):
    check(summary['plan']==PROTOCOL and summary['source']==META,'inputs')
    check(summary['implementation']==sha((HERE/'issue.py').read_bytes()),'issuer')
    check(tuple(summary['methods'])==METHODS and tuple(summary['leads'])==LEADS and
          tuple(summary['fields'])==FIELDS,'order')
    check(summary['steps']==N and summary['model']['full_forward_sha256']==PARENT and
          summary['model']['tensors']==208 and summary['row_bytes']==N*42*1025*4,'readout')
    files=streams(root)
    targets=[]
    records=[]
    for _,t,v in link(files,private/'sealed.bin',summary):
        records.append(v)
        y=[[[float(z) for z in stream[t+h-1].split(b',')[1:]] for h in LEADS] for stream in files]
        targets.append(y)
    actual=np.asarray(targets,dtype='<f8')
    check(actual.shape==(N,2,3,7) and sha(actual.tobytes())==summary['digest']['targets'],'targets')
    a=np.stack(records)
    mu,sd=a[...,0],a[...,1]
    check(np.min(sd)>0,'scale')
    z=(actual-mu)/sd
    truth=.5+.5*z/(1+abs(z))
    p=a[...,12:]
    check(p.shape==(N,*S,len(METHODS)) and np.min(p)>=RANGE[0] and np.max(p)<=RANGE[1],'range')
    return a,actual,truth,p


def mixture(y,p):
    loss=(y[...,None]-p[...,:12])**2
    totals=np.zeros_like(loss)
    totals[1:]=np.cumsum(loss[:-1],axis=0)
    recent=np.zeros_like(totals[...,:10])
    for t in range(1,N):
        recent[t]=np.mean(loss[max(0,t-28):t,...,:10],axis=0)
    def dist(score):
        m=np.exp(score-score.max(axis=-1,keepdims=True))
        return m/m.sum(axis=-1,keepdims=True)
    def apply(w):
        return np.einsum('...j,...j->...',w,p[...,:w.shape[-1]])
    w=dist(-totals*.5)
    fixed=w.copy()
    fixed[64:]=w[64]
    leader=np.take_along_axis(p[...,:10],np.argmin(recent,axis=-1,keepdims=True),axis=-1)[...,0].copy()
    leader[0]=p[0,...,:10].mean(axis=-1)
    restored=np.stack([leader,apply(dist(-32*recent)),p[...,:12].mean(axis=-1),apply(fixed),
                       apply(dist(totals*.5)),apply(np.roll(w,3,axis=-1)),apply(w)],axis=-1)
    errors=np.max(abs(restored-p[...,10:17]),axis=(0,1,2,3))
    check(np.max(errors)<1e-11,'posterior')
    return dict(zip(METHODS[10:17],errors.tolist()))


def regret(loss,p):
    exact=loss[...,16].sum(axis=0)
    actual=loss[...,18].sum(axis=0)
    optimal=loss[...,:12].sum(axis=0)
    best=optimal.min(axis=-1)
    penalty=2*math.log(12)
    difference=abs(p[...,18]-p[...,16])
    allowance=np.sum(difference*(2-difference),axis=0)
    nominal=exact-best
    physical=actual-best
    eps=1e-9
    good=(nominal<=penalty+eps)&(physical<=penalty+allowance+eps)
    lhs=loss[...,18]-loss[...,16]
    excess=float(np.max(lhs-difference*(2-difference)))
    return dict(best_expert=optimal.argmin(axis=-1).tolist(),best_cumulative=best.tolist(),
                nominal=nominal.tolist(),physical=physical.tolist(),nominal_bound=penalty,
                physical_bound=(penalty+allowance).tolist(),
                nominal_slack=(penalty-nominal).tolist(),physical_slack=(penalty+allowance-physical).tolist(),
                worst_nominal=float(nominal.max()),worst_physical=float(physical.max()),
                largest_allowance=float(allowance.max()),max_pointwise_excess=excess,
                passed=int(good.sum()),all_passed=bool(np.all(good) and excess<=eps))


def compare(scores,q):
    # Axes station, horizon and channel. No independence is assumed within either station.
    gain=scores-q
    by_site=gain.mean(axis=(1,2))
    by_lead=gain.mean(axis=(0,2))
    wins=int((gain>EPS).sum())
    worse=int((gain< -EPS).sum())
    return dict(improvement=float(gain.mean()),wins=wins,losses=worse,ties=42-wins-worse,
                station_gain=by_site.tolist(),lead_gain=by_lead.tolist(),
                passed=bool(gain.mean()>EPS and min(by_site)>EPS and min(by_lead)>EPS and wins>=22))


def evaluate(root,private,receipt):
    summary=json.loads(receipt.read_bytes())
    a,actual,truth,p=material(root,private,summary)
    delta=mixture(truth,p)
    mu=a[...,0:1]
    sd=a[...,1:2]
    v=2*p-1
    inverse=mu+sd*v/(1-np.abs(v))
    rmse=np.sqrt(np.mean((inverse-actual[...,None])**2,axis=0))
    raw=np.sqrt(np.mean((a[...,2:12]-actual[...,None])**2,axis=0))
    loss=(p-truth[...,None])**2
    risks=loss.mean(axis=0)
    early=loss[:64].mean(axis=(0,1,2,3))
    later=loss[64:].mean(axis=(0,1,2,3))
    scores={}
    for j,k in enumerate(METHODS):
        r=risks[...,j]
        item=dict(mean=float(r.mean()),by_station=r.mean(axis=(1,2)).tolist(),
                  by_lead=r.mean(axis=(0,2)).tolist(),by_column=r.mean(axis=(0,1)).tolist(),
                  early=float(early[j]),late=float(later[j]),cell=r.tolist(),
                  rmse=rmse[...,j].tolist(),clipped=int(np.sum(np.asarray(summary['clipped'])[...,j])))
        if j<10:
            item['rmse_unclipped']=raw[...,j].tolist()
        if k!='physical':item['comparison']=compare(r,risks[...,-1])
        scores[k]=item
    flags={k:v['comparison']['passed'] for k,v in scores.items() if k!='physical'}
    return dict(protocol=PROTOCOL,seal=sha(receipt.read_bytes()),arithmetic=delta,
                order=dict(stations=['ETTh1','ETTh2'],leads=LEADS,columns=FIELDS,methods=METHODS),
                decisions=dict(timing=all(flags[k] for k in ('equal','frozen','opposed','misroute')),
                               recurrent=flags['reset'] and flags['analytic'],full=all(flags.values())),
                regret=regret(loss,p),scores=scores)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('inputs','private','receipt'):
        cli.add_argument(name,type=Path)
    a=cli.parse_args()
    print(json.dumps(evaluate(a.inputs,a.private,a.receipt),indent=2,sort_keys=True,allow_nan=False))
