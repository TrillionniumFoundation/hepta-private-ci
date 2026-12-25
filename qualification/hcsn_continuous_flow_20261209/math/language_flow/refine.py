"""Sharper static diagnostics and likelihood ascent using hidden sufficient statistics."""
import time,json,sys,tempfile,shutil
import numpy as np
from pathlib import Path
from scipy.optimize import minimize
import checks
from checks import BASE,run,hazard,load,sha
def contexts(root):
    # Pack the old byte bin and the context frequency into a single unsigned byte.
    s=(BASE/'lm.cpp').read_text()
    s=s.replace('double n=z->second.n,nchild=z->second.k;','''double n=z->second.n,nchild=z->second.k;
         if(k==std::min(4,i%64+1)){
            int u=n<2?0:n<5?1:n<17?2:n<65?3:nchild==1?4:5;
            bucket[i]+=6*u;
         }''')
    with tempfile.TemporaryDirectory() as tmp:
        checks.BASE=Path(tmp);(checks.BASE/'lm.cpp').write_text(s)
        checks.setup()
    checks.BASE=BASE
    data,meta=load(root)
    return data,meta
def mixture(e,blocks):
    if blocks:
        v=np.log(e).reshape(-1,64,5).sum(1)
        return np.exp(v-v.max(1,keepdims=True)),v.max(1)
    return e,np.zeros(len(e))
def mixscores(e,p,blocks):
    z,w=mixture(e,blocks)
    return -(w+np.log(z@p))
def optimal(e,blocks=False):
    z,w=mixture(e,blocks)
    def obj(p):
        y=np.maximum(z@p,1e-290)
        return -np.mean(np.log(y)),-(1/y)@z/len(z)
    p=np.ones(5)*.2
    r=minimize(obj,p,jac=True,method='SLSQP',constraints={'type':'eq','fun':lambda x:x.sum()-1,'jac':lambda x:np.ones(5)},bounds=[(1e-13,1.)]*5,options={'maxiter':300,'ftol':1e-14})
    p=r.x/r.x.sum()
    for k in range(40):
        score,g=obj(p)
        gap=p@g-g.min()
        if gap<1e-9:break
        valid=(p>1e-10)|(g<g@p-1e-8)
        if valid.sum()<=1:break
        basis=np.eye(5)[valid];basis=basis[1:]-basis[0]
        D=((z@basis.T)/(z@p)[:,None])
        u=basis.T@np.linalg.lstsq(D.T@D/len(z),-basis@g,rcond=1e-13)[0]
        step=1.
        if min(u)<0:step=min(1.,.999*np.min(-p[u<0]/u[u<0]))
        for _ in range(40):
            if obj(p+u*step)[0]<score+1e-14:break
            step*=.5
        p=p+u*step
    g=obj(p)[1]
    return p,float((p@g-g.min())/(64 if blocks else 1))
def metric(v):
    b=v.reshape(-1,1 if len(v)<100000 else 64).sum(1)/(64*np.log(2))
    return dict(bits=float(b.mean()),by_region=[float(s.mean()) for s in np.array_split(b,40)])
def static(data,key):
    cat=key.startswith('bucket')
    block=key=='static'
    e,g=data['cal']
    opt=[optimal(e[g==k]) for k in range(6)] if cat else [optimal(e,block)]
    M=np.stack([q[0] for q in opt])
    out=dict(p=M.tolist(),gap=max(q[1] for q in opt))
    for name,(a,b) in data.items():
        if cat:v=-np.log(np.einsum('ij,ij->i',a,M[b]))
        else:v=mixscores(a,M[0],block)
        out[name]=metric(v)
    return out
def switches(data,wait,kind,start):
    lo,hi=(.0001,.9999) if kind=='relaxed' else (hazard(.146),hazard(.034))
    n=1 if kind=='constant' else 6
    bounds=[(1e-10,1.)]*5+[(lo,hi)]*n
    if start==0:x=np.r_[np.full(5,.2),np.full(n,.25)]
    if start==1:x=np.r_[[.05,.05,.15,.05,.70],np.full(n,max(lo,.1))]
    if start==2:x=np.r_[[.2,.1,.4,.1,.2],np.full(n,min(hi,.55))]
    def split(z):
        p=z[:5]/z[:5].sum()
        f=np.broadcast_to(z[5:],(6,)).copy()
        return p,f
    def objective(z):
        p,f=split(z)
        cost,s=run(*data['cal'],p,f,wait)
        a=s[:5]/p
        b=s[5:11]/f-s[11:]/(1-f)
        grad=np.r_[(a-a@p)/z[:5].sum(),b.sum() if n==1 else b]
        return cost.mean(),-grad/len(cost)
    t=time.perf_counter()
    result=minimize(objective,x,jac=True,method='SLSQP',constraints={'type':'eq','fun':lambda v:v[:5].sum()-1,'jac':lambda v:np.r_[np.ones(5),np.zeros(n)]},bounds=bounds,options=dict(maxiter=160,ftol=2e-11))
    p,f=split(result.x)
    val,g=objective(result.x)
    residual=float((p@g[:5]-g[:5].min()+np.maximum((result.x[5:]-lo)*g[5:],(result.x[5:]-hi)*g[5:]).sum())/64)
    out=dict(start=start,pi=p.tolist(),f=f.tolist(),iterations=result.nit,evaluations=result.nfev,
             fit_s=time.perf_counter()-t,success=bool(result.success),message=result.message,stationarity=residual)
    for name,case in data.items():out[name]=metric(run(*case,p,f,wait)[0])
    if start==0:
        u,h=split(x)
        for iteration in range(result.nfev):
            val,s=run(*data['cal'],u,h,wait)
            if iteration==result.nfev-1:break
            u=s[:5]/s[:5].sum()
            d=s[5:11]+s[11:]
            if n==1:h.fill(s[5:11].sum()/d.sum())
            else:h=np.divide(s[5:11],d,out=h,where=d>0)
            h=np.clip(h,lo,hi)
        out['paired_em']={'cal':metric(val)['bits'],'test':metric(run(*data['test'],u,h,wait)[0])['bits']}
    return out
def main(root,out):
    out.mkdir(exist_ok=False)
    data,meta=contexts(root)
    scores={}
    for scheme in ['byte','context']:
        subset={k:(x,b%6 if scheme=='byte' else b//6) for k,(x,b) in data.items()}
        for key in (['iid','static','bucket'] if scheme=='byte' else ['bucket']):
            name=scheme+'_'+key
            r=static(subset,key)
            (out/(name+'.json')).write_text(json.dumps(r,allow_nan=False))
            scores[name]=r
            print(name,r['test']['bits'],r['gap'],flush=True)
        for name,wait,kind in [('no_wait',False,'bounded'),('physical',True,'bounded'),('constant',True,'constant'),('relaxed',True,'relaxed')]:
            if name=='constant' and scheme=='context':continue
            k=scheme+'_'+name
            results=[]
            for j in range(3):
                trial=switches(subset,wait,kind,j)
                results.append(trial)
                print(k,j,trial['test']['bits'],trial['evaluations'],trial['stationarity'],flush=True)
            r=dict(runs=results,choice=int(np.argmin([v['cal']['bits'] for v in results])))
            scores[k]=r
            (out/(k+'.json')).write_text(json.dumps(r,allow_nan=False))
    result=dict(scores=scores,meta=meta,source=sha(Path(__file__).read_bytes()))
    with (out/'RESULT.json').open('x') as file:json.dump(result,file,indent=1,allow_nan=False)
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
