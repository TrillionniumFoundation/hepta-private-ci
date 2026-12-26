"""Freeze separate label calibration from the original NLU++ training targets only."""
import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import cho_factor,cho_solve,solve
from scipy.optimize import minimize
from scipy.special import expit

from nlu_fit import UNIT,features,read
from nlu_source import HERE,check,digest,dump,pin,put

PLAN="463756c7804fc525f08d552d490f8678ba332b632a30f0325fcd374187983c7d"
LOCK="4f795f50afa8061a97b9854e1f04f8f2c931905e546e79b088128534066b3069"
SCALE=1<<20
SHRINK=(64,16,4,1)


def logistic(x,y,lam,center):
    def evaluate(w):
        z=w[0]*x+w[1]
        err=expit(z)-y
        r=w-center
        loss=(np.logaddexp(0,z)-y*z).sum()+lam*.5*(r@r)
        grad=np.array([err@x,err.sum()])+lam*r
        return loss,grad
    result=minimize(evaluate,center,jac=True,bounds=[(0.,128.),(-128.,128.)],method="L-BFGS-B",
                    options={"gtol":1e-10,"ftol":1e-15,"maxiter":500,"maxls":60})
    w=result.x
    g=evaluate(w)[1]
    if w[0]==0 and g[0]>0:
        g[0]=0
    check(w[0]<128 and -128<w[1]<128,"inactive other bounds")
    gap=float(np.linalg.norm(g)/lam)
    check(gap<1e-4,"distance certificate")
    return w,gap


def fit(root,d,folder):
    check(digest(HERE/"LABEL_PLAN.md")==PLAN and digest(HERE/"label_kernel.json")==LOCK,"plan")
    source=HERE/f"nlu_{d}_a.json"
    a=json.loads(source.read_bytes())
    check(all(digest(HERE/k)==v for k,v in a["code"].items()),"frozen NLU")
    text,meta=read(root,d,"fit","free")
    labels=meta["labels"]
    values,_=read(root,d,"fit","judge")
    y=np.array([[int(k in row) for k in labels] for row in values],dtype=np.float64)
    n=len(y)
    gram=.5*sum((x@x.T).toarray() for _,x in features(text))
    reg=gram+.25*np.eye(n)
    h=cho_solve(cho_factor(reg),np.eye(n))
    ref=root/(d+"_model")/"weights"
    check(digest(ref)==a["weights"],"original fit")
    w=np.fromfile(ref,dtype="<f8").reshape(y.shape)
    inv_res=float(np.max(np.abs(reg@h-np.eye(n))))
    norm=float(np.min(np.diag(h)))
    check(inv_res<1e-10 and norm>0,"inverse")
    score=y-w/np.diag(h)[:,None]
    gaps=[]
    for i in [0,n//2,n-1]:
        other=np.arange(n)!=i
        small=solve(reg[other][:,other],y[other],assume_a="pos")
        gaps.append(float(np.max(np.abs(gram[i,other]@small-score[i]))))
    check(max(gaps)<1e-10,"deletion")
    ticks=np.rint(np.clip(score,0,1)*UNIT).astype("<u4")
    x=ticks.astype(np.float64)/UNIT
    common,distance=logistic(x.ravel(),y.ravel(),1,np.zeros(2))
    check(common[0]>0,"strict common order")
    fits={}
    details={}
    for penalty in SHRINK:
        raw=[]
        fixed=[]
        bounds=[]
        for j in range(y.shape[1]):
            beta,gap=logistic(x[:,j],y[:,j],penalty,common)
            raw.append(beta.tolist())
            a0,b0=np.rint(beta*SCALE).astype(np.int64).tolist()
            fixed.append([a0,b0+128*SCALE])
            bounds.append(gap)
        fits[str(penalty)]=dict(raw=raw,fixed=fixed)
        details[penalty]=dict(max_distance=max(bounds),zero_slopes=sum(a0==0 for a0,_ in fixed))
    folder.mkdir(mode=0o700)
    put(folder/"calibration",dump(fits))
    return dict(code=digest(Path(__file__)),prior=digest(source),domain=d,plan=PLAN,library=LOCK,
                text=meta["free"],training=meta["judge"],shape=list(y.shape),scores=pin(ticks.tobytes()),
                inverse_error=inv_res,min_diagonal=norm,refit_error=gaps,common=common.tolist(),
                common_distance=distance,local=details,parameters=digest(folder/"calibration"))


if __name__=="__main__":
    print(json.dumps(fit(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3])),sort_keys=True,indent=2))
