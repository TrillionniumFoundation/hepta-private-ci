"""Local nonuniqueness with 8-bit terminal barriers AND 132 complete logit vectors."""
import argparse
from pathlib import Path
from hashlib import sha256
import json
from recover import (np,arc,DOMAINS,LAYERS,ROOT,HERE,Options,Meter,recover,train,readout,
                     forward_jac,matrix,prediction,layers,flat,unpack,maxabs,threadpool_limits,D)
from scipy.linalg import cho_factor,cho_solve,svdvals


def vector(p):
    return np.r_[flat(layers(p)),p['out'].ravel(),p['bias']]


def model(z):
    blocks=unpack(z[:D])
    p={'out':z[D:-10].reshape(32,10),'bias':z[-10:]}
    for k in LAYERS:
        for n,a in blocks[k].items():
            p[('' if k=='top' else k+'_')+n]=a
    return p


def observe(p,raw):
    opt=Options(repeat=4,bits=8,solver='moment')
    meter=Meter(p,opt)
    fitted,_=recover(raw,meter.measure,opt)
    rows=[]
    def ask(k,x):
        rows.append((k,x))
        return arc.network(p,k,x,'arc')[0]
    readout(fitted,raw,ask,4)
    return meter.history,rows


def logits(p,rows):
    return np.concatenate([arc.network(p,k,x,'arc')[0].ravel() for k,x in rows])


def score_jacobian(p,rows,a):
    low=layers(p)
    start=0
    for k,x in rows:
        for i in range(0,len(x),3):
            xx=x[i:i+3]
            m,d=forward_jac(low,k,xx)
            z,grad=forward_jac(low,'top',m,d)
            hidden=grad.mean(1)@p['out'][:16]+grad[:,-1]@p['out'][16:]
            f=np.column_stack((z.mean(1),z[:,-1],np.ones(len(z))))
            end=start+len(xx)*10
            a[start:end,:D]=hidden.transpose(0,2,1).reshape(-1,D)
            a[start:end,D:]=(f[:,None,:,None]*np.eye(10)[None,:,None,:]).reshape(-1,330)
            start=end
    assert start==len(a)


def tighten(p,req,indices,a):
    offset=0
    for r in req:
        sel=np.flatnonzero((indices>=offset)&(indices<offset+r.reading.size))
        if len(sel):
            block=matrix(layers(p),[r])
            a[sel,:D]=block[indices[sel]-offset]
            del block
        offset+=r.reading.size


def experiment(sets):
    full,_=train(sets,13)
    raw={k:sets[k][0][0] for k in DOMAINS}
    req,rows=observe(full,raw)
    original=vector(full)
    n=len(logits(full,rows))
    values=prediction(layers(full),req)
    decoded=np.concatenate([r.reading.ravel() for r in req])
    clearance=arc.DB/(2*127)-np.abs(values-decoded)
    assert min(clearance)>0 and n==1320
    pins=np.argsort(clearance)[:128]
    a=np.zeros((n+len(pins),len(original)))
    score_jacobian(full,rows,a[:n])
    s=svdvals(a[:n],check_finite=False)
    rank=int((s>s[0]*1.e-11).sum())
    tighten(full,req,pins,a[n:])
    def constraints(p):
        return np.r_[logits(p,rows),prediction(layers(p),req)[pins]]
    target=constraints(full)
    rng=np.random.default_rng(337)
    v=rng.normal(size=len(original))
    v/=np.linalg.norm(v)
    eps=1.e-5
    observed=(constraints(model(original+eps*v))-constraints(model(original-eps*v)))/(2*eps)
    fd=maxabs(a@v-observed)
    assert fd<1.e-7
    scale=np.linalg.norm(a,axis=1)
    a/=scale[:,None]
    factors=cho_factor(a@a.T,lower=True,check_finite=False)
    def lift(rhs):
        return a.T@cho_solve(factors,rhs,check_finite=False)
    direction=v-lift(a@v)
    direction-=lift(a@direction)
    direction/=np.linalg.norm(direction)
    assert maxabs(a@direction)<1.e-8
    trial=[]
    for j in range(22):
        radius=.2*2.**(-j)
        w=original+radius*direction
        for _ in range(12):
            residual=constraints(model(w))-target
            if maxabs(residual)<2.e-12:
                break
            w-=lift(residual/scale)
        other=model(w)
        discrepancy=constraints(other)-target
        gap=prediction(layers(other),req)-decoded
        remaining=arc.DB/(2*127)-np.abs(gap)
        trial.append(dict(radius=radius,score_error=maxabs(discrepancy[:n]),
                          min_gap=float(remaining.min()),changes=int((remaining<=0).sum())))
        if maxabs(discrepancy)<2.e-11 and min(remaining)>0.:
            break
    else:
        raise ValueError('No nonzero perturbation found')
    # Verify that adaptive choices, not only the fixed measurement rows, are preserved.
    new_req,new_rows=observe(other,raw)
    for one,two in zip(req,new_req,strict=True):
        assert (one.domain,one.layer)==(two.domain,two.layer)
        assert one.sample.tobytes()==two.sample.tobytes()
        assert one.reading.tobytes()==two.reading.tobytes()
    for (k,x),(l,y) in zip(rows,new_rows,strict=True):
        assert k==l and x.tobytes()==y.tobytes()
    report=dict(parameters=len(original),rows=n,rank=rank,nominal_nullity=len(original)-rank,
                smin=float(s[-1]),smax=float(s[0]),condition=float(s[0]/s[-1]),
                direction_error=fd,original_bin_clearance=float(clearance.min()),
                tangent_norm=maxabs(a@direction),preserved_barriers=len(values),
                score_error=maxabs(discrepancy[:n]),extra_pins=len(pins),
                parameter_delta=float(np.linalg.norm(w-original)),
                hidden_delta=float(np.linalg.norm((w-original)[:D])),
                relative=float(np.linalg.norm(w-original)/np.linalg.norm(original)),
                trials=trial,bitwise_quantized=True)
    for k in DOMAINS:
        x=sets[k][2][0]
        z=arc.network(full,k,x,'arc')[0]
        altered=arc.network(other,k,x,'arc')[0]
        report[k]=dict(max_score_delta=maxabs(z-altered),
                       flips=int((z.argmax(1)!=altered.argmax(1)).sum()))
    return report


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--audio',type=Path,default=ROOT.parent/'audio')
    args=ap.parse_args()
    with threadpool_limits(1):
        r=experiment({k:arc.load_data(k,args.audio) for k in DOMAINS})
        r.update(code=sha256(Path(__file__).read_bytes()).hexdigest(),
                 source=sha256((HERE/'recover.py').read_bytes()).hexdigest())
        print(json.dumps(r,allow_nan=False,indent=1))
