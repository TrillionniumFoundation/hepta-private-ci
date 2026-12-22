"""Fit on statement 1. Never use held frames for normalization or the SVD."""
import io,sys,itertools,hashlib,json,zipfile
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_limits
from scipy.special import expit
N=('audio','video')
ARM=('Linear','Sigmoid','LastHX','Gate','Flow','Exact','Cut')
SHIFT=np.array([-6,-3,0,3,6])
PINS={'av_sync_features.npz':'7306c2abb1f631c97b26cf0407335fe16012e6d4219f44cdb3d532f6e3a5f070',
      'av_sync_statement2_features.npz':'8f0be146ddcf7c13656f1da2aecea90b1c41d75243196f5a94e13670e8990854'}
def sha(b):return hashlib.sha256(b).hexdigest()
def prepare(archive):
    ans=[]
    with zipfile.ZipFile(archive) as z:
        for i,key in enumerate(PINS):
            b=z.read(key)
            assert sha(b)==PINS[key]
            a=np.load(io.BytesIO(b))
            actors,lengths=a['actors'],a['lengths']
            assert len(actors)==48 and np.array_equal(actors,np.repeat(np.arange(1,25),2))
            frames=[a[t].astype(float) for t in N]
            if not i:
                mu=[];sd=[]
                for v in frames:
                    fit=np.vstack([v[c,:lengths[c]] for c in range(24)])
                    mu.append(fit.mean(0));sd.append(np.maximum(fit.std(0),1e-4))
            w=[(v-m)/s for v,m,s in zip(frames,mu,sd)]
            ans.append((w,lengths))
    return ans,mu,sd
def sample(data,train,alt=False):
    frames,n=data
    a=[];b=[];meta=[]
    for c in range(24) if train else range(24,48):
        end=np.arange(13,(n[c] if train else min(n[c],n[c^1]))-6)
        assert len(end)
        indices=end[:,None,None]+SHIFT[None,:,None]+np.arange(-7,1)
        for j,seq in enumerate((a,b)):seq.append(frames[j][c,indices])
        meta.extend([(c//2+1,c,t) for t in end])
    return [np.concatenate(a),np.concatenate(b)],np.asarray(meta)
def whiten(A):
    d,v=np.linalg.eigh(A+.1*np.eye(A.shape[0]))
    return (v/np.sqrt(d))@v.T
def fit(data,method):
    X,_=sample(data,True)
    a,b=[v[:,2].reshape(-1,32) for v in X]
    cf=a.T@b
    if method=='Signed':
        for j in [0,1,3,4]:
            cf-=(X[0][:,j].reshape(-1,32).T@b+a.T@X[1][:,j].reshape(-1,32))/8
    ha,hb=[whiten(z.T@z/len(z)) for z in (a,b)]
    u,r,v=np.linalg.svd(ha@(cf/len(a))@hb)
    result=[]
    for e,l in zip((a,b),(ha@u[:,:12],hb@v.T[:,:12])):
        R=l/np.maximum(np.sqrt(np.mean((e@l)**2,0)),1e-8)
        x=(e@R).reshape(-1,8,12)
        prev,now=x[:,:-1],x[:,1:]
        beta=(now*prev).sum((0,1))/np.maximum((prev*prev).sum((0,1)),1e-8)
        result.append((R,beta))
    return result
def trace(a,tab):
    idx=(2-a)*(4096/6)
    j=idx.astype(int)
    v=tab[j]+(idx-j)[...,None]*(tab[j+1]-tab[j])
    y,f,u,g=v.transpose(3,1,0,2)
    flow=gate=moment=last=p=q=ready=disabled=0.
    A=[];B=[];C=[];err=0.
    for yt,ft,ut,gt in zip(y,f,u,g):
        retained=(1-ft)*ready+disabled
        moment=moment+ft*(p*last-moment)
        p=ft*(1-p)
        disabled=p*yt
        ready=retained
        moment=moment+disabled
        err=max(err,np.max(abs(ready+disabled-moment)))
        flow=flow+p*(yt-flow)
        q=gt*(1-q)
        gate=gate+q*(ut-gate)
        A.append(gate);B.append(flow);C.append(moment)
        last=yt
    assert err<1e-12
    return [u,y,np.array(A),np.array(B),np.array(C)],float(err)
def embed(raw,params,filt,tab):
    r,b=params
    z=raw@r
    if filt:z=z[:,1:]-z[:,:-1]*b
    a=2*np.tanh(z/2)
    plus,e=trace(a,tab)
    minus,g=trace(-a,tab)
    channels=[z]+[(x-y).transpose(1,0,2) for x,y in zip(plus,minus)]+[np.zeros_like(z)]
    output=np.stack([c.reshape(len(c),-1) for c in channels])
    return output/np.maximum(np.linalg.norm(output,axis=-1,keepdims=True),1e-12),max(e,g)
def evaluate(data,w,filt,tab):
    frames,n=data
    X,meta=sample(data,False)
    rows=[];peak=0.;scores=[];invar=0.
    for direction in [0,1]:
        q=X[direction][:,2]
        queries,e=embed(q,w[direction],filt,tab)
        R,b=w[direction]
        sign=np.where(np.arange(12)%2==0,-1.,1.)
        aug,_=embed(q,(R*sign,b),filt,tab)
        assert np.max(abs(queries.reshape(7,len(q),-1,12)*sign-aug.reshape(7,len(q),-1,12)))<1e-12
        for other in [0,1]:
            _,clip,t=meta.T
            cand=frames[1-direction][(clip^other)[:,None,None],t[:,None,None]+SHIFT[None,:,None]+np.arange(-7,1)]
            keys,h=embed(cand.reshape(-1,8,32),w[1-direction],filt,tab)
            k=keys.reshape(len(ARM),len(q),5,-1)
            score=np.einsum('anc,anbc->anb',queries,k)
            invar=max(invar,float(np.max(abs(score-(queries[:,:,None,:]*k).sum(-1)))))
            d=score-score[:,:,2:3]
            top=(d.max(2)<=1e-7)/(abs(d)<=1e-7).sum(2)
            pair=((d< -1e-7)+.5*(abs(d)<=1e-7))[:,:,[0,1,3,4]].mean(2)
            assert np.all(top[-1]==.2)
            rows.append(np.stack([top,pair],-1))
            scores.append(score)
            peak=max(peak,e,h)
    cube=np.stack(rows).reshape(2,2,len(ARM),len(q),2)
    by=np.stack([cube[:,:,:,meta[:,0]==c].mean(3) for c in range(13,25)])
    return by,np.array(scores),meta,peak,invar
def compare(x):
    x=np.asarray(x)
    mean=x.mean();half=2.2009851601*x.std(ddof=1)/np.sqrt(len(x))
    signs=np.array(list(itertools.product([-1.,1.],repeat=12)))
    return dict(mean=mean,lower=mean-half,upper=mean+half,p_flip=float(np.mean(abs(signs@x)>=abs(x.sum())-1e-12)))
def main(archive,bank,out):
    out.mkdir(exist_ok=False)
    data,mu,sd=prepare(archive)
    tab=np.load(bank)['table']
    arrays=dict(mean=mu,std=sd)
    summary={};peak=gap=0.
    for method in ['CCA','Signed']:
        w=fit(data[0],method)
        for i,(R,b) in enumerate(w):
            arrays[f'{method}_{i}_axis']=R;arrays[f'{method}_{i}_lag']=b
        for filt in [False,True]:
            for st,d in enumerate(data):
                key=method+('_Innovation' if filt else '_Level')+'_statement'+str(st+1)
                a,score,meta,p,g=evaluate(d,w,filt,tab)
                assert np.isfinite(score).all()
                peak=max(p,peak);gap=max(g,gap)
                arrays[key+'_scores']=score
                arrays[key+'_anchor']=meta
                arrays[key+'_byactor']=a
                b=a.mean(1)
                same=b[:,0,:,0];alt=b[:,1,:,0]
                stats=dict(n_per_direction=len(meta),top1=same.mean(0).tolist(),alternate=alt.mean(0).tolist(),
                    top1_each_direction=a[:,:,0,:,0].mean(0).tolist(),pair=b[:,0,:,1].mean(0).tolist(),
                    pairing=[compare(x) for x in (same-alt).T],
                    contrasts={ARM[i]+'_vs_'+ARM[j]:compare(same[:,i]-same[:,j]) for i,j in [(2,0),(4,0),(5,0),(5,4),(5,3)]})
                summary[key]=stats
                print(key,len(meta),np.round(stats['top1'],4),flush=True)
    np.savez_compressed(out/'AV.npz',**arrays)
    r=dict(ordered_arms=ARM,moments_error=peak,score_error=gap,study=summary,pins=PINS,
           source=sha(Path(__file__).read_bytes()),table=sha(tab.tobytes()),evidence=sha((out/'AV.npz').read_bytes()))
    (out/'RESULT.json').write_text(json.dumps(r,indent=2,allow_nan=False))
if __name__=='__main__':
    with threadpool_limits(1):main(*map(Path,sys.argv[1:]))

