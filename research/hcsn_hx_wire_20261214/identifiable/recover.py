"""Registered one- and two-frame terminal probes of the trained two-layer HX arc.
The estimator never receives target weights, full trajectories or class labels.
"""
import os
import sys
for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name]='1'
sys.dont_write_bytecode=True
import json
from hashlib import sha256
from pathlib import Path
from time import thread_time
import argparse
from dataclasses import dataclass,asdict

ROOT=Path(__file__).resolve().parent.parent
HERE=ROOT/'identifiable'
sys.path.insert(0,str(ROOT/'debt_put'))
import arc
import numpy as np
from scipy.linalg import qr
from threadpoolctl import threadpool_limits

DOMAINS=('audio','digits')
LAYERS=(*DOMAINS,'top')
H=16
DIM={'audio':16,'digits':8,'top':16}
START={'audio':0,'digits':528,'top':928}
D=1456


def maxabs(a):
    return float(np.max(np.abs(a)))


def rms(a):
    return float(np.sqrt(np.mean(np.square(a))))


def train(sets,seed):
    p=arc.init('dual',seed)
    mom,vel=[{k:np.zeros_like(v) for k,v in p.items()} for _ in range(2)]
    rng=np.random.default_rng(seed+900)
    for epoch in range(30):
        if epoch==29:
            earlier={k:v.copy() for k,v in p.items()}
        splits={k:np.array_split(rng.permutation(len(sets[k][0][1])),10) for k in DOMAINS}
        for i in range(10):
            g={k:np.zeros_like(v) for k,v in p.items()}
            for k in DOMAINS:
                x,y,_=sets[k][0]
                sel=splits[k][i]
                for name,a in arc.network(p,k,x[sel],'arc',y[sel]).items():
                    g[name]+=.5*a
            arc.adam(p,g,mom,vel,epoch*10+i+1)
    return p,earlier


def layers(p):
    return {k:{a:p[('' if k=='top' else k+'_')+a] for a in ('win','b','w')} for k in LAYERS}


def flat(p):
    return np.concatenate([np.vstack((p[k]['win'],p[k]['b'],p[k]['w'])).ravel() for k in LAYERS])


def unpack(v):
    d={}
    for k in LAYERS:
        l=START[k]
        a=v[l:l+(DIM[k]+1+H)*H].reshape(-1,H)
        d[k]=dict(win=a[:DIM[k]],b=a[DIM[k]],w=a[-H:])
    return d


def pass_layer(p,x):
    m=arc.layer(x,p,'arc')[0]
    return (arc.B0+arc.DB*m-arc.B0)/arc.DB


def last(p,k,x,top):
    low=pass_layer(p[k],x)
    m=pass_layer(p['top'],low) if top else low
    return arc.B0+arc.DB*m[:,-1]


@dataclass
class Options:
    repeat:int=1
    channels:int=16
    radius:float=2.
    second:str='zero'
    design:str='pivot'
    bits:int=0
    sigma:float=0.
    solver:str='inverse'
    seed:int=53


@dataclass
class Request:
    layer:str
    duration:int
    domain:str
    sample:np.ndarray
    sl:slice
    reading:np.ndarray


class Meter:
    """Read selected terminal physical barrier coordinates after a reset."""
    def __init__(self,p,opt):
        self._plant=layers(p)
        self.options=opt
        self.history=[]
        self.rng=np.random.default_rng(opt.seed+4000)

    def measure(self,layer,domain,x,sl):
        b=last(self._plant,domain,x,layer=='top')[:,sl]
        if self.options.sigma:
            b=b+self.options.sigma*self.rng.normal(size=b.shape)
        if self.options.bits:
            q=2**(self.options.bits-1)-1
            v=(b-arc.B0)/arc.DB
            b=arc.B0+arc.DB*np.clip(np.rint(v*q),-q,q)/q
        self.history.append(Request(layer,x.shape[1],domain,x,sl,b))
        return (b-arc.B0)/arc.DB


def pool(x,opt,domain,stage):
    """Half the training utterances/images for each duration, no shared records."""
    seed=opt.seed+(0 if domain=='audio' else 100)
    samples=np.array_split(np.random.default_rng(seed).permutation(len(x)),2)[stage-1]
    # Overlapping windows are allowed within a duration. No window is queried twice
    # per destination layer; duplicated values in raw data are not deduplicated.
    a=x[samples]
    if stage==1:
        rows=a.reshape(-1,1,x.shape[-1])
    else:
        rows=np.stack((a[:,:-1],a[:,1:]),axis=2).reshape(-1,2,x.shape[-1])
    rows=rows.copy()
    if opt.radius:
        rows*=np.minimum(1.,opt.radius/np.maximum(np.linalg.norm(rows,axis=-1,keepdims=True),1.e-12))
    if stage==2 and opt.second=='zero':
        rows[:,1]=0.
    return rows


def key(x,stage,cell=None):
    if stage==1:
        return np.column_stack((x[:,0],np.ones(len(x)))),0.,0.,0.
    u=x[:,0]@cell['win']+cell['b']
    a=.171*np.tanh(u)
    m=.65*np.tanh(4*a)
    c,p,*_=arc.channels(.32+a,m)
    offset=4*(a+.38*(-a-.8*(c-arc.C0)-.65*(p-arc.P0)))
    base=x[:,1]@cell['win']+cell['b']
    return m,.35*m,offset,base


def selection(a,opt):
    """Disjoint feature rows per rotating receiver block. Round-robin repeated pivoting."""
    assert H%opt.channels==0
    groups=[[] for _ in range(H//opt.channels)]
    remaining=np.ones(len(a),bool)
    d=a.shape[1]
    for _ in range(opt.repeat):
        for group in groups:
            idx=np.flatnonzero(remaining)
            if len(idx)<d:
                raise ValueError('insufficient unique probe rows')
            if opt.design=='pivot':
                perm=qr(a[idx].T,pivoting=True,mode='economic',check_finite=False)[2]
                idx=idx[perm]
            group.extend(idx[:d])
            remaining[idx[:d]]=False
    return [np.array(v) for v in groups]


def link(z,t):
    v=np.tanh(z)
    u=np.tanh(t+.684*v)
    return .65*u,.65*.684*(1.-u**2)*(1.-v**2)


def fit(a,y,m,t,b,solver):
    """y is normalized final output minus known inherited message."""
    r=y-m
    z=r/.65
    v=(np.arctanh(np.clip(z,-1.+1.e-10,1.-1.e-10))-t)/.684
    invalid=int(((np.abs(z)>=1.)|(np.abs(v)>=1.)).sum())
    warm=np.arctanh(np.clip(v,-1.+1.e-7,1.-1.e-7))-b
    theta,_,rank,s=np.linalg.lstsq(a,warm,rcond=1.e-11)
    stats=dict(n=len(a),cols=a.shape[1],rank=int(rank),invalid=invalid,
               condition=float(s[0]/s[-1]) if rank==len(s) else None)
    if solver=='moment':
        # Fit the monotone score directly. No inverse clipping affects the final optimum.
        theta=np.zeros_like(theta)
        eye=np.eye(len(theta))
        for j in range(theta.shape[1]):
            bb=0. if np.ndim(b)==0 else b[:,j]
            tt=0. if np.ndim(t)==0 else t[:,j]
            d=theta[:,j]
            target=r[:,j]
            for _ in range(25):
                v,dv=link(a@d+bb,tt)
                score=a.T@(v-target)+1.e-10*d
                if maxabs(score)<2.e-12:
                    break
                step=np.linalg.solve(a.T@(dv[:,None]*a)+1.e-10*eye,score)
                for k in range(18):
                    new=d-step*(.5**k)
                    trial=link(a@new+bb,tt)[0]
                    g=a.T@(trial-target)+1.e-10*new
                    if g@g<score@score:
                        d=new
                        break
                else:
                    break
            theta[:,j]=d
    elif solver!='inverse':
        raise ValueError(solver)
    pred,diff=link(a@theta+b,t)
    stats.update(signal_rms=rms(pred-r),min_slope=float(diff.min()))
    return theta,stats


def recover(train_x,measure,opt):
    p={}
    blocks=[]
    pools={k:{s:pool(x,opt,k,s) for s in (1,2)} for k,x in train_x.items()}
    for layer in LAYERS:
        p[layer]={}
        for stage in (1,2):
            domains=DOMAINS if layer=='top' else (layer,)
            # Prediction for a candidate top-layer key uses only the estimated lower weights.
            obs=[pools[k][stage] for k in domains]
            inputs=[pass_layer(p[k],raw) if layer=='top' else raw for k,raw in zip(domains,obs)]
            keys,previous,offset,base=key(np.concatenate(inputs),stage,p[layer])
            chunks=selection(keys,opt)
            coef=np.zeros((keys.shape[1],H))
            for j,index in enumerate(chunks):
                sl=slice(j*opt.channels,(j+1)*opt.channels)
                rows=[]
                start=0
                for k,raw in zip(domains,obs):
                    local=index[(index>=start)&(index<start+len(raw))]
                    if len(local):
                        rows.append((local,measure(layer,k,raw[local-start],sl)))
                    start+=len(raw)
                selected=np.concatenate([i for i,_ in rows])
                y=np.concatenate([z for _,z in rows])
                def piece(a):
                    return a if np.ndim(a)==0 else a[selected,sl]
                values,info=fit(keys[selected],y,piece(previous),piece(offset),piece(base),opt.solver)
                coef[:,sl]=values
                blocks.append(dict(info,layer=layer,stage=stage,first=sl.start))
            if stage==1:
                p[layer]['win']=coef[:-1]
                p[layer]['b']=coef[-1]
            else:
                p[layer]['w']=coef
    return p,blocks


def forward_jac(p,layer,x,derivative=None):
    """Derivatives of normalized messages with respect to all 1,456 hidden entries."""
    n,t,d=x.shape
    q=p[layer]
    m=np.zeros((n,H))
    v=np.full_like(m,.32)
    a=np.zeros_like(m)
    dx,da,dm=np.zeros((3,n,D,H))
    states=np.empty_like(x,shape=(n,t,H))
    tangents=np.empty_like(x,shape=(n,t,D,H))
    L=START[layer]
    eye=np.eye(H)
    for j in range(t):
        u=np.tanh(x[:,j]@q['win']+q['b']+m@q['w'])
        du=dm@q['w']
        if derivative is not None:
            du+=derivative[:,j]@q['win']
        k=np.column_stack((x[:,j],np.ones(n),m))
        width=k.shape[1]
        du[:,L:L+width*H].reshape(n,width,H,H)[:]+=k[:,:,None,None]*eye
        du*=1.-u[:,None,:]**2
        c,r,cx,rx,cm=arc.channels(v,m)
        regen=.65*(r-arc.P0)
        v+=.38*(-(v-.32)-.8*(c-arc.C0)-regen+a+.45*u)
        a+=.152*(regen-a)
        s=np.tanh(4*(v-.32))
        m=.35*m+.65*s
        dx,da=(dx*(1.-.38*(1.+.8*cx+.65*rx))[:,None,:]+.38*(da-.8*cm[:,None,:]*dm+.45*du),
               .848*da+.152*.65*rx[:,None,:]*dx)
        dm=.35*dm+2.6*(1.-s[:,None,:]**2)*dx
        states[:,j]=(arc.B0+arc.DB*m-arc.B0)/arc.DB
        tangents[:,j]=dm
    return states,tangents


def matrix(p,history):
    n=sum(r.reading.size for r in history)
    j=np.empty((n,D))
    start=0
    for r in history:
        for i in range(0,len(r.sample),4):
            x=r.sample[i:i+4]
            m,der=forward_jac(p,r.domain,x)
            if r.layer=='top':
                m,der=forward_jac(p,'top',m,der)
            block=der[:,-1,:,r.sl].transpose(0,2,1).reshape(-1,D)
            j[start:start+len(block)]=arc.DB*block
            start+=len(block)
    assert start==n
    return j


def prediction(p,history):
    return np.concatenate([last(p,r.domain,r.sample,r.layer=='top')[:,r.sl].ravel() for r in history])


def rank_study(p,history):
    """Local condition number for a fixed transcript. Includes both layers and feedback."""
    assert sum(v.reading.size for v in history)==D
    j=matrix(p,history)
    rng=np.random.default_rng(2006)
    v=rng.normal(size=D)
    v/=np.linalg.norm(v)
    e=1.e-5
    z=flat(p)
    diff=(prediction(unpack(z+e*v),history)-prediction(unpack(z-e*v),history))/(2*e)
    err=maxabs(j@v-diff)
    if err>1.e-7:
        raise AssertionError(err)
    s=np.linalg.svd(j,compute_uv=False)
    return dict(columns=D,rows=len(j),directional=err,smax=float(s[0]),smin=float(s[-1]),
                condition=float(s[0]/s[-1]),rank=int((s>s[0]*1.e-11).sum()),
                inverse_rms_factor=float(np.sqrt(np.sum(1./s**2)/D)))


def passive(p,raw,seed=1223):
    """Only top terminal readings from 91 unaltered, full-duration train sequences."""
    rng=np.random.default_rng(seed)
    req=[]
    for k,n in zip(DOMAINS,(48,43)):
        sel=rng.permutation(len(raw[k]))[:n]
        if k=='digits':
            # Cover a rare first pixel column if the random screen omitted it.
            u=np.argmax(raw[k][:,:,0].max(1))
            if u not in sel:
                sel[-1]=u
        x=raw[k][sel]
        req.append(Request('top',x.shape[1],k,x,slice(0,H),last(p,k,x,True)))
    return req


def optimize(initial,history,steps=4):
    """Damped joint least squares on recorded terminal values, using forward sensitivities."""
    from scipy.linalg import cho_factor,cho_solve
    from scipy.linalg.blas import dsyrk
    observed=np.concatenate([r.reading.ravel() for r in history])
    p=initial
    residual=observed-prediction(p,history)
    errors=[rms(residual)]
    for step in range(steps):
        a=np.zeros((D,D),order='F')
        target=np.zeros(D)
        for r in history:
            j=matrix(p,[r])
            y=r.reading.ravel()-prediction(p,[r])
            a=dsyrk(1.,j.T,beta=1.,c=a,trans=0,lower=1,overwrite_c=1)
            target+=j.T@y
            del j
        a.flat[::D+1]+=(.003*(.1**step))*np.trace(a)/D
        fac=cho_factor(a,lower=True,overwrite_a=True,check_finite=False)
        d=cho_solve(fac,target,check_finite=False)
        del a,fac
        for h in range(10):
            trial=unpack(flat(p)+d*2.**(-h))
            err=observed-prediction(trial,history)
            if rms(err)<errors[-1]:
                p=trial
                errors.append(rms(err))
                break
        else:
            break
    return p,errors


def mismatch(p,fitted):
    orig=layers(p)
    return dict(relative=float(np.linalg.norm(flat(fitted)-flat(orig))/np.linalg.norm(flat(orig))),
                max_abs=maxabs(flat(fitted)-flat(orig)),
                by_layer={k:float(np.linalg.norm(np.vstack([orig[k][t]-fitted[k][t] for t in ('win','b','w')]))/
                             np.linalg.norm(np.vstack([orig[k][t] for t in ('win','b','w')]))) for k in LAYERS})


def equivalent(p,raw):
    """A simultaneous permutation leaves the entire upper trajectory unchanged."""
    alt={k:v.copy() for k,v in p.items()}
    perm=np.r_[np.arange(4),np.arange(15,3,-1)]
    for k in DOMAINS:
        alt[k+'_win']=p[k+'_win'][:,perm]
        alt[k+'_b']=p[k+'_b'][perm]
        alt[k+'_w']=p[k+'_w'][perm][:,perm]
    alt['win']=p['win'][perm,:]
    result=mismatch(p,layers(alt))
    for k in DOMAINS:
        old=pass_layer(layers(p)[k],raw[k])
        new=pass_layer(layers(alt)[k],raw[k])
        z=pass_layer(layers(p)['top'],old)
        u=pass_layer(layers(alt)['top'],new)
        low=maxabs(old[:,:,:4]-new[:,:,:4])*arc.DB
        high=maxabs(z-u)*arc.DB
        delta=maxabs(arc.network(p,k,raw[k],'arc')[0]-arc.network(alt,k,raw[k],'arc')[0])
        assert max(low,high,delta)<1e-9
        result[k]=dict(observed_lower=low,unobserved_lower=maxabs(old-new)*arc.DB,
                       all_upper=high,logits=delta)
    return result


def features(fit,k,x):
    low=pass_layer(fit[k],x)
    high=pass_layer(fit['top'],low)
    return np.column_stack((high.mean(1),high[:,-1],np.ones(len(x))))


def readout(fit,train_x,observe,repeat):
    # The logits are requested only for the chosen calibration rows.
    x=np.concatenate([features(fit,k,train_x[k]) for k in DOMAINS])
    split=len(train_x['audio'])
    indices=selection(x,Options(repeat=repeat))[0]
    targets=[]; data=[]
    for k in DOMAINS:
        if k=='audio':
            chosen=indices[indices<split]
            local=chosen
        else:
            chosen=indices[indices>=split]
            local=chosen-split
        if not len(local):
            continue
        targets.append(observe(k,train_x[k][local]))
        data.append(x[chosen])
    truth=np.concatenate(targets)
    a=np.concatenate(data)
    head,_,rank,s=np.linalg.lstsq(a,truth,rcond=1.e-11)
    return head,dict(n=len(a),rank=int(rank),condition=float(s[0]/s[-1]),
                     score_residual=rms(a@head-truth))


def quality(fit,p,head,sets,baseline):
    true_head=np.vstack((p['out'],p['bias']))
    r=mismatch(p,fit)
    r['head_relative']=float(np.linalg.norm(head-true_head)/np.linalg.norm(true_head))
    for k in DOMAINS:
        x,y,_=sets[k][2]
        f=features(fit,k,x)
        original=baseline[k]
        proposed=f@head
        orig_head=f@true_head
        r[k]=dict(n=len(y),base_hits=int((original.argmax(1)==y).sum()),
                  candidate_hits=int((proposed.argmax(1)==y).sum()),
                  flips=int((original.argmax(1)!=proposed.argmax(1)).sum()),
                  logits_max=maxabs(proposed-original),logits_rms=rms(proposed-original),
                  known_head_flips=int((orig_head.argmax(1)!=original.argmax(1)).sum()),
                  known_head_rms=rms(orig_head-original))
    return r


def ablations():
    return {
        'minimal':Options(),
        'rotating4':Options(channels=4),
        'random':Options(design='random'),
        'natural_no_scale':Options(radius=0.,second='next'),
        'natural_capped':Options(second='next'),
        'noise_minimal':Options(sigma=1.e-5),
        'noise4':Options(repeat=4,sigma=1.e-5,solver='moment'),
        'bits16':Options(repeat=4,bits=16,solver='moment'),
        'bits12_minimal':Options(bits=12),
        'bits12_inverse':Options(repeat=4,bits=12),
        'bits12_moment':Options(repeat=4,bits=12,solver='moment'),
        'bits8_inverse':Options(repeat=4,bits=8),
        'bits8_moment':Options(repeat=4,bits=8,solver='moment'),
        'bits8_moment8':Options(repeat=8,bits=8,solver='moment'),
    }


def blind(p,raw,seed,earlier):
    variants=ablations() if seed==13 else {k:v for k,v in ablations().items()
                            if k in ('minimal','rotating4','bits12_moment','bits8_moment')}
    packs={}
    report={}
    def add(name,fitted,record,repeat):
        clk=thread_time()
        def observe(k,rows):
            return arc.network(p,k,rows,'arc')[0]
        head,summary=readout(fitted,raw,observe,repeat)
        record['readout_cpu_s']=thread_time()-clk
        record['head']=summary
        report[name]=record
        packs[name]=(fitted,head)

    for name,opts in variants.items():
        meter=Meter(p,opts)
        start=thread_time()
        estimate,blocks=recover(raw,meter.measure,opts)
        candidate=dict(settings=asdict(opts),blocks=blocks,
                       n_queries=sum(len(r.sample) for r in meter.history),
                       scalars=sum(r.reading.size for r in meter.history),
                       violations=sum(b['invalid'] for b in blocks),
                       hidden_cpu_s=thread_time()-start)
        add(name,estimate,candidate,opts.repeat)
        if seed==13 and name in ('minimal','rotating4'):
            candidate['jacobian']=rank_study(layers(p),meter.history)
        if seed==13 and name in ('bits12_moment','bits8_moment','noise4'):
            start=thread_time()
            improved,trajectory=optimize(estimate,meter.history,3)
            add(name+'_joint',improved,dict(base=name,residual=trajectory,
                                           extra_cpu_s=thread_time()-start),opts.repeat)
    if seed==13:
        req=passive(layers(p),raw)
        base=layers(earlier)
        add('passive_before',base,dict(epoch=29),4)
        start=thread_time()
        improved,trajectory=optimize(base,req,5)
        add('passive_after',improved,dict(n_queries=sum(len(v.sample) for v in req),
                                         scalars=sum(v.reading.size for v in req),
                                         residual=trajectory,extra_cpu_s=thread_time()-start,
                                         jacobian=rank_study(layers(p),req)),4)
    return packs,report


def evaluate(sets,seed):
    p,earlier=train(sets,seed)
    raw={k:v[0][0] for k,v in sets.items()}
    packs,rows=blind(p,raw,seed,earlier)
    # No test-set access in training, selection, readout reconstruction or refinement.
    baseline={k:arc.network(p,k,v[2][0],'arc')[0] for k,v in sets.items()}
    archived=json.loads((ROOT/'debt_put'/'stack_arc.json').read_text())
    row=next(v for v in archived if v['seed']==seed)
    for k in DOMAINS:
        actual=(baseline[k].argmax(1)==sets[k][2][1]).mean()
        assert abs(actual-row[k]['acc'])<1.e-10
    for name,(fitted,head) in packs.items():
        rows[name]['errors']=quality(fitted,p,head,sets,baseline)
    return dict(seed=seed,permutation=equivalent(p,raw),runs=rows)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--audio',type=Path,default=ROOT.parent/'audio')
    parser.add_argument('--seeds',nargs='+',type=int,default=[13,41,97])
    args=parser.parse_args()
    sets={k:arc.load_data(k,args.audio) for k in DOMAINS}
    results={}
    for seed in args.seeds:
        print('measuring seed',seed,file=sys.stderr,flush=True)
        results[str(seed)]=evaluate(sets,seed)
    sha=lambda p:sha256(p.read_bytes()).hexdigest()
    results.update(code=sha(Path(__file__)),source=sha(ROOT/'debt_put'/'arc.py'),numpy=np.__version__)
    print(json.dumps(results,allow_nan=False,indent=1))


if __name__=='__main__':
    with threadpool_limits(1):
        main()
