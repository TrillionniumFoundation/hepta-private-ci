"""Matched calibrated ridge and multinomial logistic readouts on real speech."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile

import numpy as np
from scipy.linalg import cholesky,cho_solve,solve_triangular
from scipy.optimize import brentq,minimize
from scipy.sparse.linalg import LinearOperator,cg
from scipy.special import expit,log_ndtr,logsumexp,softmax
from threadpoolctl import threadpool_limits


def load_rows(archive,name,n):
    output=np.empty((n,16,13)); frames=[]; count=0
    def emit():
        nonlocal count
        a=np.asarray(frames);t=np.linspace(0,len(a)-1,16);j=t.astype(int);u=(t-j)[:,None]
        output[count]=(1-u)*a[j]+u*a[np.minimum(j+1,len(a)-1)]
        count+=1;frames.clear()
    with archive.open(name) as f:
        for line in f:
            if line.strip():frames.append(np.fromstring(line.decode(),sep=" "))
            elif frames:emit()
    if frames:emit()
    if count!=n:raise ValueError("wrong record count")
    return output


def features(raw,mu,sd):
    result=np.empty((len(raw),260));times=np.geomspace(.01,1,5)
    sigma=.23;drift=.08-.02-.5*sigma**2; a=drift*np.sqrt(times)/sigma
    for i in range(0,len(raw),32):
        v=(raw[i:i+32]-mu)/sd
        x=(.01+.55*expit(v)).reshape(-1,4,4,13).transpose(0,1,3,2)
        z=x[...,None]/(sigma*np.sqrt(times))
        result[i:i+32]=(np.exp(log_ndtr(-z-a))+np.exp(-2*a*z+log_ndtr(-z+a))).mean(axis=3).reshape(len(v),260)
    return result


def prepare(archive,cache):
    if sha256(archive.read_bytes()).hexdigest()!="3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d":raise ValueError("UCI archive hash")
    with ZipFile(archive) as z:
        tr=load_rows(z,"Train_Arabic_Digit.txt",6600);te=load_rows(z,"Test_Arabic_Digit.txt",2200)
    mean=tr.mean(axis=(0,1));sd=tr.std(axis=(0,1));t=perf_counter()
    x=features(tr,mean,sd); elapsed=perf_counter()-t
    np.savez(cache,x=x,test=features(te,mean,sd),mean=mean,sd=sd,source_feature_s=elapsed)


def calibration(scores,y):
    center=scores-scores.max(axis=1,keepdims=True);truth=center[np.arange(len(y)),y]
    def gradient(scale):
        return float((np.sum(softmax(scale*center,axis=1)*center,axis=1)-truth).mean())
    lo,hi=1e-6,128.
    if gradient(lo)>=0:return lo
    if gradient(hi)<=0:return hi
    return brentq(gradient,lo,hi,xtol=1e-12,rtol=1e-12)


def metrics(scores,y,scale):
    logits=scale*scores;p=softmax(logits,axis=1);label=logits.argmax(axis=1)
    return dict(correct=int((label==y).sum()),ce=float((logsumexp(logits,axis=1)-logits[np.arange(len(y)),y]).mean()),
                brier=float(np.mean(np.sum((p-np.eye(10)[y])**2,axis=1))),prediction_digest=sha256(label.astype("<i2").tobytes()).hexdigest())


def fit(x,y,lam,method):
    n,d=x.shape;mean=x.mean(axis=0);xc=x-mean;yy=np.eye(10)[y]
    factor=cholesky(xc.T@xc+lam*np.eye(d),lower=True)
    if method=="ridge":
        w=cho_solve((factor,True),xc.T@(yy-yy.mean(axis=0)));b=yy.mean(axis=0)-mean@w
        return w,b,{"penalty":lam}
    z=solve_triangular(factor,xc.T,lower=True).T*np.sqrt(n)
    linv=solve_triangular(factor,np.eye(d),lower=True);reg=lam*linv@linv.T
    def value_grad(v):
        a=v.reshape(d+1,10);theta=a[:-1];b=a[-1];logits=z@theta+b
        ln=logits-logsumexp(logits,axis=1,keepdims=True);r=np.exp(ln)-yy;rg=reg@theta
        return -ln[np.arange(n),y].mean()+.5*np.sum(theta*rg),np.vstack((z.T@r/n+rg,r.mean(axis=0))).ravel()
    out=minimize(value_grad,np.zeros(10*(d+1)),jac=True,method="L-BFGS-B",
                 options={"maxiter":500,"gtol":2e-8,"ftol":1e-14,"maxcor":15})
    params=out.x.copy(); steps=[]
    for i in range(14):
        val,grad=value_grad(params)
        if np.max(abs(grad))<=2e-8:break
        a=params.reshape(d+1,10); p=softmax(z@a[:-1]+a[-1],axis=1)
        var=p*(1-p);damping=1e-10
        diag=np.vstack(((z*z).T@var/n+np.diag(reg)[:,None],var.mean(axis=0))).ravel()+damping
        def hess(v):
            v=np.asarray(v).reshape(-1);dv=v.reshape(d+1,10);s=z@dv[:-1]+dv[-1]
            dh=p*(s-np.sum(s*p,axis=1,keepdims=True))
            return np.vstack((z.T@dh/n+reg@dv[:-1],dh.mean(axis=0))).ravel()+damping*v
        N=params.size
        h=LinearOperator((N,N),matvec=hess,dtype=float)
        pre=LinearOperator(h.shape,matvec=lambda v:np.asarray(v).reshape(-1)/diag,dtype=float)
        count=[0]
        def callback(v):count[0]+=1
        step,inner=cg(h,-grad,M=pre,rtol=1e-3,atol=1e-12,maxiter=750,callback=callback)
        slope=grad@step
        if slope>=0:raise ArithmeticError("invalid descent direction")
        size=1.
        while value_grad(params+size*step)[0]>val+1e-4*size*slope:
            size*=.5
            if size<2**-30:raise ArithmeticError("line search failed")
        params+=size*step;steps.append(dict(cg_iterations=count[0],cg_status=inner,step=size))
    val,grad=value_grad(params)
    if np.max(abs(grad))>2e-8:raise RuntimeError("failed to attain predeclared gradient tolerance")
    a=params.reshape(d+1,10)
    w=np.sqrt(n)*solve_triangular(factor.T,a[:-1],lower=False)
    b=a[-1]-mean@w;raw=x@w+b
    orig=np.mean(logsumexp(raw,axis=1)-raw[np.arange(n),y])+lam/(2*n)*np.sum(w*w)
    return w,b,dict(penalty=lam,lbfgs_iterations=int(out.nit),lbfgs_message=out.message,lbfgs_residual=float(abs(out.jac).max()),
                    polish_steps=steps,final_gradient_inf=float(abs(grad).max()),objective=float(val),
                    original_objective=float(orig),reparam_error=float(abs(val-orig)))


def run(cache,precision,outdir):
    outdir.mkdir(exist_ok=True,parents=True)
    bits=None if precision=="float" else int(precision)
    labels=np.repeat(np.arange(10),660);targets=np.repeat(np.arange(10),220);rng=np.random.default_rng(734)
    val=np.concatenate([rng.choice(np.flatnonzero(labels==k),132,replace=False) for k in range(10)])
    train=np.ones(6600,dtype=bool);train[val]=False
    with np.load(cache) as f:
        x=f["x"];test=f["test"];feature_s=float(f["source_feature_s"]);mean=f["mean"];sd=f["sd"]
    if bits is not None:
        t=perf_counter();np.multiply(x,2**bits-1,out=x);np.rint(x,out=x);x/=2**bits-1
        feature_s+=perf_counter()-t
        test=np.rint(test*(2**bits-1))/(2**bits-1)
    for method in ("ridge","logistic"):
        name=f'{precision}-{method}'
        selected=[]; start=perf_counter()
        for lam in (.01,1.,100.):
            w,b,info=fit(x[train],labels[train],lam,method);s=x[val]@w+b;a=calibration(s,labels[val]);m=metrics(s,labels[val],a)
            selected.append(dict(lam=lam,solver=info,scale=a,validation=m))
            (outdir/(name+"-partial.json")).write_text(json.dumps(selected,indent=2)+"\n")
        best=min(selected,key=lambda r:(r["validation"]["ce"],r["lam"]))
        tuning_s=perf_counter()-start;start=perf_counter()
        w,b,info=fit(x,labels,best["lam"],method);refit_s=perf_counter()-start
        result=metrics(test@w+b,targets,best["scale"])
        wt=outdir/(name+".npz");np.savez_compressed(wt,w=w,b=b,scale=best["scale"],mean=mean,sd=sd)
        obj=dict(precision=precision,method=method,selected=selected,lambda_selected=best["lam"],scale=best["scale"],
           final_solver=info,held=result,feature_s=feature_s,selection_s=tuning_s,final_fit_s=refit_s,total_s=feature_s+tuning_s+refit_s,
           source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),weights_sha256=sha256(wt.read_bytes()).hexdigest())
        (outdir/(name+".json")).write_text(json.dumps(obj,indent=2)+"\n")
        (outdir/(name+"-partial.json")).unlink()
        print(name,result['correct'],result['ce'],obj['total_s'],flush=True)


def main():
    p=argparse.ArgumentParser();p.add_argument("operation",choices=["cache","float","2","8"]);p.add_argument("cache",type=Path)
    p.add_argument("--archive",type=Path);p.add_argument("--out",type=Path,default=Path("results"));a=p.parse_args()
    with threadpool_limits(limits=1):
        if a.operation=="cache":prepare(a.archive,a.cache)
        else:run(a.cache,a.operation,a.out)


if __name__=="__main__":main()
