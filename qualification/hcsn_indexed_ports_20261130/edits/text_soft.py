"""Repair absent argmax class support using only pre-existing old anchor scores."""
from pathlib import Path
import gzip,json,time
import numpy as np
from scipy.linalg import cho_factor,cho_solve,solve_triangular
from scipy.special import softmax
from news import corpus,text_projection,gaussian_test,K,LABELS
from cpu_replay import EYE,SEEDS,bias,channels,ridge

def weighted(x,wgt,rho):
    mass=wgt.sum(0)
    assert np.all(mass>0)
    means=wgt.T@x/mass[:,None]
    # The aggregate within covariance equals sum x x.T minus class sums.
    pooled=x.T@x/len(x)-(means.T*mass)@means/len(x)
    pooled=(pooled+pooled.T)/2
    common=(1-rho)*pooled+.25*np.eye(x.shape[1])
    solver=cho_factor(common)
    w=cho_solve(solver,means.T)
    b=-.5*(w.T*means).sum(1)
    raws=[];dirs=[]
    for c in range(K):
        selected=wgt[:,c]>0
        weighted=(x[selected]-means[c])*np.sqrt(wgt[selected,c]/mass[c])[:,None]
        _,sv,vt=np.linalg.svd(weighted,full_matrices=False)
        keep=sv>max(sv[0],1)*1e-11
        u=np.sqrt(rho)*sv[keep,None]*vt[keep];raws.append(u)
        if rho:
            h=cho_solve(solver,u.T).T;l=np.linalg.cholesky(np.eye(len(u))+h@u.T)
            b[c]-=np.log(np.diag(l)).sum()
            dirs.append(solve_triangular(l,h,lower=True))
    return (common,means,w,b,raws,dirs),mass

def run(tr,te,seed,rev):
    counts,y=tr;tcount,yt=te
    old=np.arange(10)+(10 if rev else 0);new=np.setdiff1d(np.arange(K),old)
    rng=np.random.default_rng(seed);allidx=np.arange(len(y))
    def sample(labels,n,idx):
        return np.concatenate([rng.choice(idx[y[idx]==k],min(n,np.sum(y[idx]==k)),False) for k in labels])
    ids=sample(old,400,allidx);inc=sample(new,16,allidx);anc=sample(old,8,ids)
    raw,tt=text_projection(counts,tcount,ids,seed)
    mu=raw[ids].mean(0);scale=np.sqrt(((raw[ids]-mu)**2).mean())
    x=bias((raw-mu)/scale);xt=(tt-mu)/scale
    bank=rng.normal(size=(65,64))/8
    w0=ridge(channels(x[ids],bank,"prices"),LABELS[y[ids]])
    old_scores=channels(x[anc],bank,"prices")@w0
    post=np.zeros_like(old_scores)
    post[:,old]=softmax(old_scores[:,old]/.2,axis=1)
    hard=LABELS[old[old_scores[:,old].argmax(1)]]
    mask=np.isin(yt,old);fitinputs=x[np.r_[inc,anc],:-1]
    rec={}
    for factor in (.01,1.):
        wgt=np.vstack((LABELS[y[inc]],(1-factor)*hard+factor*post))
        for rho in (0.,.5):
            t=time.perf_counter_ns();model,mass=weighted(fitinputs,wgt,rho);ms=(time.perf_counter_ns()-t)/1e6
            log,err=gaussian_test(xt,model)
            ok=log.argmax(1)==yt
            rec[f"mix{factor}_rho{rho}"]=dict(new=float(ok[~mask].mean()),old=float(ok[mask].mean()),
                smallest_old_mass=float(mass[old].min()),oracle_error=err,fit_ms=ms,quadratic_rank=sum(len(a) for a in model[-1]))
    return {"seed":seed,"rev":rev,"methods":rec}

def main():
    (tr,te),names,census=corpus()
    out=[run(tr,te,s,v) for s in SEEDS for v in (0,1)]
    summ={}
    for k in out[0]["methods"]:
        a=[r["methods"][k] for r in out]
        summ[k]={z:float(np.mean([v[z] for v in a])) for z in ("new","old")}
        summ[k].update(defined=len(a),minimum_old_mass=min(v["smallest_old_mass"] for v in a),
                       max_oracle_error=max(v["oracle_error"] for v in a),max_quadratic_rank=max(v["quadratic_rank"] for v in a),
                       median_fit_ms=float(np.median([v["fit_ms"] for v in a])))
    Path("text_soft_trials.json.gz").write_bytes(gzip.compress(json.dumps(out,separators=(",",":")).encode(),mtime=0))
    Path("text_soft_summary.json").write_text(json.dumps(summ,indent=2)+"\n");print(json.dumps(summ))
if __name__=="__main__":main()
