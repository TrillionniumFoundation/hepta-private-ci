"""Streaming reduced Gauss-Newton with exact forward sensitivities; no Torch or reverse pass."""
import argparse
import io
import json
import os
from pathlib import Path
import platform
from time import perf_counter
from zipfile import ZIP_DEFLATED,ZipFile
import numpy as np
from scipy.linalg import cho_factor,cho_solve,solve,solve_triangular

BANDS=20
SLOTS=np.arange(360).reshape(6,20,3)
EYE=np.c_[np.eye(20),np.zeros(20)]


def port(x,mix,table,obs,basis=None):
    n=len(x);u=np.concatenate((x,np.ones((n,48,1))),axis=-1);z=np.tanh(u@mix.T)
    loc=32*(1+z);ix=np.minimum(loc.astype(np.intp),63);sl=np.diff(table,axis=0)
    s=np.zeros((n,20,1,6));s[...,2]=1
    cols=[]
    if basis is not None:
        dd=np.einsum('nti,cir->ntcr',u,basis,optimize=True)
        ds=np.zeros((n,20,basis.shape[-1],6));dcols=[]
    for t in range(48):
        k=ix[:,t];slope=sl[k];K=table[k]+(loc[:,t]-k)[...,None,None]*slope
        if basis is not None:
            q=32*(1-z[:,t]**2)[...,None]*dd[:,t]
            ds=ds@K+q[...,None]*(s@slope)
        s=s@K
        if t%8==0:
            acc=s.copy()
            if basis is not None:dacc=ds.copy()
        else:
            acc+=s
            if basis is not None:dacc+=ds
        if t%8==7:
            cols.append((acc@obs).reshape(n,20,3)/8)
            if basis is not None:dcols.append((dacc@obs).transpose(0,1,3,2)/8)
    return np.stack(cols,1).reshape(n,360),np.stack(dcols,1) if basis is not None else None


def encode(x,mm,table,obs):
    return np.concatenate([port(x[i:i+32],mm,table,obs)[0] for i in range(0,len(x),32)])


def head(f,mu,sd,y):
    X=np.c_[(f-mu)/sd,np.ones(len(f))];A=X.T@X;A.flat[::len(A)+1]+=np.r_[np.ones(360),0]
    factor=cho_factor(A)
    W=cho_solve(factor,X.T@y)
    R=X@W-y
    loss=(np.square(R).sum()+np.square(W[:-1]).sum())/len(f)
    return X,A,W,R,float(loss)


def evaluation(f,ft,mu,sd,y,W,truth,sp):
    x=(f-mu)/sd;xx=(ft-mu)/sd
    pred=(xx@W[:-1]+W[-1]).argmax(1)
    means=np.stack([x[y==c].mean(0) for c in range(20)])
    residual=x-means[y];v=residual.T@residual/len(y);dim=len(v)
    trace=v.trace()/dim;a=np.mean(v**2);den=(len(y)+1)*(a-trace**2/dim);sh=1. if den==0 else min(1.,(a+trace**2)/den)
    v*=1-sh;v.flat[::dim+1]+=sh*trace;coef=solve(v,means.T,assume_a='pos');o=(xx@coef-.5*(means.T*coef).sum(0)).argmax(1)
    masks={'unseen':np.isin(sp,[4,5]),'speaker4':sp==4,'speaker5':sp==5,'familiar':~np.isin(sp,[4,5]),'whole':np.ones(len(sp),bool)}
    metric=lambda s:{k:float(np.mean(s[idx]==truth[idx])) for k,idx in masks.items()}
    return {'ridge':metric(pred),'oas':metric(o)},pred.astype('u1'),o.astype('u1')


def directions(mode,cycle):
    if mode=='full':return np.repeat(np.eye(21)[None],20,axis=0)
    rng=np.random.default_rng(8117+cycle)
    return np.stack([np.linalg.qr(rng.normal(size=(21,3)),mode='reduced')[0] for b in range(20)])


def curvature(x,mm,table,obs,sd,X,A,W,R,basis):
    width=basis.shape[2];k=20*width
    G=np.zeros((k,k));g=np.zeros(k);B=np.zeros((361,20*k));T=np.zeros((361,20,k))
    for i in range(0,len(x),32):
        xx=x[i:i+32];n=len(xx);r=R[i:i+n];f,ds=port(xx,mm,table,obs,basis)
        direct=np.empty((n,20,k),dtype=np.float64)
        for b in range(20):
            ids=slice(b*width,(b+1)*width);sel=SLOTS[:,b,:].ravel()
            draw=ds[:,:,b,:,:].reshape(n,18,width)/sd[sel][None,:,None]
            direct[:,:,ids]=(draw.transpose(0,2,1)@W[sel]).transpose(0,2,1)
            T[sel,:,ids]+=(draw.reshape(n,-1).T@r).reshape(18,width,20).transpose(0,2,1)
        B+=X[i:i+n].T@direct.reshape(n,-1)
        d=direct.reshape(-1,k);G+=d.T@d;g+=d.T@r.ravel()
    L=np.linalg.cholesky(A)
    WB=solve_triangular(L,B,lower=True,overwrite_b=True).reshape(-1,k)
    WT=solve_triangular(L,T.reshape(361,-1),lower=True,overwrite_b=True).reshape(-1,k)
    unadjusted=np.diag(G).copy()
    G-=WB.T@WB;G+=WT.T@WT
    G=(G+G.T)*.5
    norms=np.sqrt(np.maximum(np.diag(G),1e-8));Gn=G/norms[:,None]/norms[None,:]
    eig=np.linalg.eigvalsh(Gn)
    assert eig[0]>-1e-5
    step=solve(Gn+.25*np.eye(k),-g/norms,assume_a='pos')/norms
    step*=min(1.,.5/np.linalg.norm(step))
    delta=np.einsum('cir,cr->ci',basis,step.reshape(20,width))
    assert abs(np.linalg.norm(delta)-np.linalg.norm(step))<1e-12
    diag={'normalized_min_eigenvalue':float(eig[0]),'normalized_max_eigenvalue':float(eig[-1]),
          'median_profile_conditional_norm_ratio':float(np.median(np.sqrt(np.maximum(np.diag(G),0)/np.maximum(unadjusted,1e-15)))),
          'projected_dimensions':k,'projected_gradient_norm':float(np.linalg.norm(g))}
    return delta,float(2*g@step/len(x)),G,g,diag


def main(q):
    cold=perf_counter();data=np.load(q.panel);train=np.log1p(data['train_counts'].astype(float));center=train.mean((0,1));scale=np.maximum(train.std((0,1)),.05)
    x=(train-center)/scale;del train;test=(np.log1p(data['test_counts'].astype(float))-center)/scale
    y=data['train_label'].astype(int);Y=np.eye(20)[y];truth=data['test_label'];sp=data['test_speaker']
    bank=json.loads(q.table.read_text());K=np.array(bank['table']);F=np.array(bank['features'][int(q.arm=='moments')]);mm=EYE.copy()
    source=perf_counter()-cold;t=perf_counter();ft=encode(x,mm,K,F);mu=ft.mean(0);sd=np.maximum(ft.std(0),1e-5)
    X,A,W,R,trainloss=head(ft,mu,sd,Y);fit=perf_counter()-t
    rows={};hist=[];weights={};pred={'truth':truth,'speaker':sp};last=4 if q.mode=='full' else 8
    for it in range(last+1):
        if it in (0,1,2,4,8):
            t=perf_counter();held=encode(test,mm,K,F);score,rr,oo=evaluation(ft,held,mu,sd,y,W,truth,sp)
            rows[it]={**score,'fit_seconds':fit,'final_representation_and_two_heads_held_seconds':perf_counter()-t,'objective':trainloss}
            buf=io.BytesIO();np.savez_compressed(buf,mix=mm,w=W,mu=mu,sd=sd);weights[str(it)+'.npz']=buf.getvalue()
            pred[str(it)+'_ridge']=rr;pred[str(it)+'_oas']=oo
        if it==last:break
        t=perf_counter();basis=directions(q.mode,it);dd,slope,G,g,diag=curvature(x,mm,K,F,sd,X,A,W,R,basis)
        tang=perf_counter()-t
        if it==0:
            rng=np.random.default_rng(9321);v=rng.normal(size=len(g));v/=np.linalg.norm(v);dr=np.einsum('cir,cr->ci',basis,v.reshape(20,-1));ep=1e-5
            residuals=[];losses=[]
            for sg in (1,-1):
                z=encode(x,mm+sg*ep*dr,K,F);_,_,ww,rr,ll=head(z,mu,sd,Y);residuals.append(np.r_[rr,ww[:-1]].ravel());losses.append(ll)
            fd=(residuals[0]-residuals[1])/(2*ep);fdg=(losses[0]-losses[1])/(2*ep)
            diag['curvature_quadratic_relative_error']=float(abs(fd@fd-v@G@v)/(fd@fd))
            diag['objective_direction_error']=float(abs(fdg-2*g@v/len(x)))
            assert diag['curvature_quadratic_relative_error']<2e-4 and diag['objective_direction_error']<2e-6
        t=perf_counter()
        for alpha in [2.**-j for j in range(8)]+[0.]:
            if alpha:
                mix=mm+alpha*dd;ff=encode(x,mix,K,F);z,a,w,r,lo=head(ff,mu,sd,Y)
                if lo>trainloss+.0001*alpha*slope:continue
            else:mix,ff,z,a,w,r,lo=mm,ft,X,A,W,R,trainloss
            break
        timings=perf_counter()-t;fit+=tang+timings;mm,ft,X,A,W,R,trainloss=mix,ff,z,a,w,r,lo
        hist.append({**diag,'alpha':alpha,'step':float(np.linalg.norm(alpha*dd)),'curvature_seconds':tang,'line_and_heads_seconds':timings})
    q.out.mkdir(parents=True,exist_ok=True);p=q.out/('drive_'+q.arm+'_'+q.mode)
    p.with_suffix('.json').write_text(json.dumps({'rows':rows,'history':hist,'source_seconds':source,'whole_including_all_checkpoint_and_gradient_validation_seconds':perf_counter()-cold,
             'affinity':sorted(os.sched_getaffinity(0)),'hostname':platform.node(),'cpu_model':next((s.split(':',1)[1].strip() for s in Path('/proc/cpuinfo').read_text().splitlines() if s.startswith('model name')),platform.machine()),
             'numpy':np.__version__},indent=2)+'\n')
    np.savez_compressed(str(p)+'_pred.npz',**pred)
    with ZipFile(str(p)+'_weights.zip','w',ZIP_DEFLATED) as z:
        for k,v in weights.items():z.writestr(k,v)
    print(q.arm,q.mode,rows[last],flush=True)


if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('panel',type=Path);a.add_argument('table',type=Path);a.add_argument('arm',choices=('prices','moments'));a.add_argument('mode',choices=('full','sketch'));a.add_argument('out',type=Path);main(a.parse_args())
