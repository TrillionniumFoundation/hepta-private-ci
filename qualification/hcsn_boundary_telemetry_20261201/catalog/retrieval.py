"""Paired retail image-title retrieval: canonical supervision, native-price towers and BP."""
import argparse
import json
from pathlib import Path
import sys
from time import perf_counter
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.linalg import cho_factor,cho_solve
from scipy.special import expit,ndtr,ndtri,softmax,logsumexp
from sklearn.decomposition import PCA,TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from threadpoolctl import threadpool_limits

H=16
D=64
SEEDS=(7919,12289,17431)
CHECKS={0,1,2,4,8,16,32}
LEVELS=(.08,.12,.18,.25)
ARMS=('linear_cca','native_direct','generic_direct','native_bp','native_direct_bp','generic_direct_bp')


def norm(x):
    r=np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1e-10)
    return x/r


def hit(z,deriv=False):
    m=np.logaddexp(0.,-z)
    g=2*ndtr(-m)
    if deriv:
        return g,np.sqrt(2/np.pi)*np.exp(-m*m/2)*expit(-z)
    return g


G0=hit(0.)


def inverse_hit(p):
    return -np.log(np.expm1(-ndtri(p/2)))


def generic(m,deriv=False):
    z=np.exp(-4*m)
    return (m*m,z,2*m,-4*z) if deriv else (m*m,z)


class Table:
    def __init__(self,price):
        grid=np.linspace(.08,.8,1025)
        v=np.column_stack(price(grid))
        anchor=v.mean(0);span=np.ptp(v,axis=0)
        self.f=CubicSpline(grid,(v-anchor)/span,axis=0)
        self.df=self.f.derivative()
        query=np.random.default_rng(49831).uniform(.08,.8,257)
        a,b,da,db=price(query,True)
        self.err=float(np.max(abs(self.f(query)-(np.column_stack((a,b))-anchor)/span)))
        self.derr=float(np.max(abs(self.df(query)-np.column_stack((da,db))/span)))
        assert self.err<1e-8 and self.derr<1e-6


def read_inputs(path):
    info=json.loads((path/'inputs.json').read_text())
    catalog={r['handle']:r for r in json.loads((path/'manifest.json').read_text())}
    rows=[catalog[h] for h in info['representatives']]
    with np.load(path/'descriptors.npz') as f:
        x=f['x']
    import hashlib
    assert hashlib.sha256(x.astype('<f8').tobytes()).hexdigest()==info['descriptor_sha256']
    n,d,t=info['split_counts']
    assert n+d+t==len(x) and [r['split'] for r in rows]==['train']*n+['dev']*d+['test']*t
    return info,rows,x


def features(info,rows,x):
    n,d,t=info['split_counts']
    slices=(slice(0,n),slice(n,n+d),slice(n+d,None))
    titles=[r['title'] for r in rows]
    start=perf_counter()
    mu=x[:n].mean(0);sd=np.maximum(x[:n].std(0),.02)
    xp=PCA(n_components=D,svd_solver='full').fit((x[:n]-mu)/sd)
    vectors=TfidfVectorizer(ngram_range=(1,2),min_df=2,sublinear_tf=True,strip_accents='unicode')
    ts=vectors.fit_transform(titles[:n])
    tp=TruncatedSVD(n_components=D,n_iter=7,random_state=3121).fit(ts)
    xx=xp.transform((x[:n]-mu)/sd);yy=tp.transform(ts)
    xi,si=xx.mean(0),np.maximum(xx.std(0),1e-6)
    yi,sy=yy.mean(0),np.maximum(yy.std(0),1e-6)
    sets=[((xx-xi)/si,(yy-yi)/sy)]
    for s in slices[1:]:
        if s==slices[2]:
            train_dev_s=perf_counter()-start
        xx=xp.transform((x[s]-mu)/sd)
        yy=tp.transform(vectors.transform(titles[s]))
        sets.append(((xx-xi)/si,(yy-yi)/sy))
    return sets,train_dev_s,len(vectors.vocabulary_)


def whiten(x):
    w,v=np.linalg.eigh(x.T@x/len(x)+.2*np.eye(x.shape[1]))
    return (v/np.sqrt(w))@v.T


def axes(x,y):
    ix,iy=whiten(x),whiten(y)
    u,s,v=np.linalg.svd(ix@(x.T@y/len(x))@iy,full_matrices=False)
    a=ix@u[:,:H];b=iy@v.T[:,:H]
    a/=np.std(x@a,axis=0);b/=np.std(y@b,axis=0)
    return a,b


def latent(x,params,table,grad=False):
    u,b,w,c=params
    sig=expit(x@u+b)
    m=.08+.72*sig
    f=table.f(m)
    flat=f.reshape(len(f),-1)
    z=flat@w+c
    if grad:
        val,sl=hit(z,True)
        val=val-G0
        length=np.maximum(np.linalg.norm(val,axis=1,keepdims=True),1e-10)
        emb=val/length
        return emb,(x,sig,flat,table.df(m),sl,emb,length,w)
    return norm(hit(z)-G0)


def back(cache,grad):
    x,sig,h,der,sl,e,length,w=cache
    gz=(grad-e*(e*grad).sum(1,keepdims=True))/length*sl
    gt=((gz@w.T).reshape(der.shape)*der).sum(2)*(.72*sig*(1-sig))
    return [x.T@gt,gt.sum(0),h.T@gz,gz.sum(0)]


def direct(x,u,target,table):
    b=np.zeros(H)
    f=table.f(.08+.72*expit(x@u)).reshape(len(x),2*H)
    m=f.mean(0);t=target.mean(0);fc=f-m
    w=cho_solve(cho_factor(fc.T@fc+.1*np.eye(2*H)),fc.T@(target-t))
    return [u.copy(),b,w,t-m@w]


def init_random(rng):
    return [rng.normal(size=(D,H))/np.sqrt(D),np.zeros(H),
            rng.normal(size=(2*H,H))/np.sqrt(2*H),np.zeros(H)]


def symmetric_loss(x,y,p,t,table,gradient=False):
    a,ca=latent(x,p,table,True);b,cb=latent(y,t,table,True)
    tau=.12
    score=a@b.T/tau
    loss=.5*(logsumexp(score,axis=0).mean()+logsumexp(score,axis=1).mean())-np.diag(score).mean()
    if not gradient:return loss
    ds=(softmax(score,axis=1)+softmax(score,axis=0)-2*np.eye(len(score)))/(2*len(score)*tau)
    return loss,back(ca,ds@b),back(cb,ds.T@a)


def ranks(score):
    truth=np.diag(score)[:,None]
    indices=np.arange(len(score))
    # Handle any exact ties with deterministic gallery index.
    return 1+(score>truth).sum(1)+((score==truth)&(indices[None,:]<indices[:,None])).sum(1)


def metrics(a,b,keep=False):
    s=a@b.T
    ri,rt=ranks(s),ranks(s.T)
    pair=[]
    for r in (ri,rt):
        pair.append({**{f'r{k}':float((r<=k).mean()) for k in (1,5,10)},'median':float(np.median(r))})
    out=dict(i2t=pair[0],t2i=pair[1],r10=(pair[0]['r10']+pair[1]['r10'])/2)
    if keep:out.update(ri=ri.tolist(),rt=rt.tolist())
    return out


def copies(params):
    return [[v.copy() for v in tower] for tower in params]


def test_specific(a,b,cat):
    out=metrics(a,b,True)
    local=[];size=[]
    for group in sorted(set(cat)):
        ids=np.flatnonzero(cat==group)
        if len(ids)<5:continue
        c=metrics(a[ids],b[ids],True)
        local.extend([[i,t] for i,t in zip(c['ri'],c['rt'])]);size.extend([len(ids)]*len(ids))
    r=np.array(local);g=np.array(size)
    out['category']={'queries':len(r),'groups':len(set(cat[i] for i in range(len(cat)) if np.sum(cat==cat[i])>=5)),
                     'directional_r1':(r<=1).mean(0).tolist(),'chance_r1':float(np.mean(1/g)),
                     'directional_r5':(r<=5).mean(0).tolist(),'chance_r5':float(np.mean(np.minimum(1,5/g)))}
    null=[metrics(a,b[np.random.default_rng(seed).permutation(len(b))])['r10'] for seed in range(40)]
    out['permuted_r10']=float(np.mean(null))
    return out


def run(arm,seed,sets,cat,common,raw,prices,score_test=test_specific,only_best=False):
    start=perf_counter()
    (x,y),(xd,yd),(xt,yt)=sets
    if arm=='linear_cca':
        a,b=axes(x,y)
        dev=metrics(norm(xd@a),norm(yd@b))
        elapsed=common+perf_counter()-start
        test=score_test(norm(xt@a),norm(yt@b),cat)
        return dict(arm=arm,seed=seed,checkpoints=[dict(epoch=0,dev=dev,test=test,feature_warm_s=elapsed,
                                                    with_raw_s=raw+elapsed)])
    table=Table(generic if arm.startswith('generic') else prices)
    rng=np.random.default_rng(seed)
    if arm=='native_bp':
        params=[init_random(rng),init_random(rng)]
    else:
        a,b=axes(x,y)
        q,r=np.linalg.qr(rng.normal(size=(H,H)))
        q*=np.sign(np.diag(r))
        a=a@q;b=b@q
        target=inverse_hit(.50+.35*np.tanh(.5*(x@a+y@b)))
        params=[direct(x,a,target,table),direct(y,b,target,table)]
    history=[]
    def snap(epoch):
        dev=metrics(latent(xd,params[0],table),latent(yd,params[1],table))
        saved=copies(params)
        elapsed=common+perf_counter()-start
        history.append((epoch,dev,saved,elapsed))
    # Finite differences are outside the training stopwatch, reused only for numerical validation.
    t0=perf_counter()
    probe=symmetric_loss(x[:11],y[:11],*params,table,True)
    par=params[0][0];d=np.random.default_rng(931).normal(size=par.shape);d/=np.linalg.norm(d)
    eps=1e-5
    original=par.copy()
    par[:]=original+eps*d
    plus=symmetric_loss(x[:11],y[:11],*params,table)
    par[:]=original-eps*d
    minus=symmetric_loss(x[:11],y[:11],*params,table)
    par[:]=original
    fd_error=abs((plus-minus)/(2*eps)-np.sum(probe[1][0]*d))
    assert fd_error<1e-6
    start+=perf_counter()-t0
    snap(0)
    if arm.endswith('_bp'):
        moments=[[np.zeros_like(v) for v in tower] for tower in params]
        sq=[[np.zeros_like(v) for v in tower] for tower in params]
        order=np.random.default_rng(np.random.SeedSequence([seed,83003]));step=0
        for epoch in range(1,33):
            ids=order.permutation(len(x))
            for at in range(0,len(x),64):
                batch=ids[at:at+64]
                if len(batch)<2:continue
                _,gx,gy=symmetric_loss(x[batch],y[batch],*params,table,True)
                step+=1
                for t,gg in enumerate((gx,gy)):
                    for j,g in enumerate(gg):
                        moments[t][j]=.9*moments[t][j]+.1*g
                        sq[t][j]=.999*sq[t][j]+.001*(g*g)
                        params[t][j]-=.006*(moments[t][j]/(1-.9**step))/(np.sqrt(sq[t][j]/(1-.999**step))+1e-8)
            if epoch in CHECKS:snap(epoch)
    ck=[]
    if only_best:
        history=[max(history,key=lambda record:record[1]['r10'])]
    for epoch,dev,v,elapsed in history:
        a=latent(xt,v[0],table);b=latent(yt,v[1],table)
        ck.append(dict(epoch=epoch,dev=dev,test=score_test(a,b,cat),feature_warm_s=elapsed,
                       with_raw_s=raw+elapsed))
    return dict(arm=arm,seed=seed,checkpoints=ck,gradient_abs_error=fd_error,
                table_error=table.err,table_slope_error=table.derr)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--inputs',type=Path,required=True);p.add_argument('--price-dir',type=Path,required=True)
    p.add_argument('--output',type=Path,default=Path('results.json'))
    args=p.parse_args();sys.path.insert(0,str(args.price_dir.resolve()))
    from native_graph import prices
    info,rows,x=read_inputs(args.inputs);n,d,t=info['split_counts']
    cat=np.array([r['category'] for r in rows[n+d:]],str)
    runs=[]
    with threadpool_limits(limits=1):
        for i,seed in enumerate(SEEDS):
            for arm in np.roll(list(ARMS),2*i):
                sets,common,vocab=features(info,rows,x)
                run_info=run(arm,seed,sets,cat,common,sum(info['decode_descriptor_s_by_split'][:2]),prices)
                cs=run_info['checkpoints'];run_info.update(common_fit_s=common,vocabulary=vocab,
                      best_dev_epoch=max(cs,key=lambda r:r['dev']['r10'])['epoch'],
                      first={str(level):next((v['epoch'] for v in cs if v['dev']['r10']>=level),None) for level in LEVELS})
                runs.append(run_info)
            print(f'All six held-gallery arms complete for seed {seed}.',flush=True)
    target=dict(source=info['source'],split_counts=info['split_counts'],seeds=SEEDS,
                levels=LEVELS,runs=runs)
    args.output.write_text(json.dumps(target,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':
    main()
