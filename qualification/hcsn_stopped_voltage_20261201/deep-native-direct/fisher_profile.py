"""Output-only Fisher pseudo-targets plus derivative-free hidden search. No gradient through hidden stages."""
from pathlib import Path
import itertools,json,sys,time
import numpy as np
from scipy.optimize import minimize,lsq_linear
from scipy.special import expit
from native_graph import prices,terminal,graph,K
from study import affine,BOUNDS,S,metrics

def train_loss(theta,y,n):
    lp=graph(theta,S);return -float(np.mean((y*lp+(n-y)*np.log(-np.expm1(lp)))/n))

def step(theta,y,n):
    h=affine(prices(theta[0]*(S-theta[1])));eta=h@theta[2:];sig=expit(eta);z=.04+.76*sig
    d,dg=terminal(z,True);lp=-d[:,None]*K;prob=np.exp(lp);fl=-np.expm1(lp)
    dl=-K[None,:]*(dg*.76*sig*(1-sig))[:,None]
    score=((y-n*prob)*dl/fl).sum(axis=1);information=(n*prob*dl**2/fl).sum(axis=1)
    target=eta+score/information;w=np.sqrt(information/information.mean());cache={}
    def evaluate(pair):
        a,t=map(float,pair);key=(a,t)
        if key not in cache:
            feature=affine(prices(a*(S-t)))*w[:,None];out=np.linalg.lstsq(feature,target*w,rcond=None)[0]
            if np.any(out<BOUNDS[2:,0]) or np.any(out>BOUNDS[2:,1]):out=lsq_linear(feature,target*w,bounds=BOUNDS[2:].T,method='bvls',tol=1e-10).x
            cache[key]=(float(np.mean((feature@out-target*w)**2)),np.r_[a,t,out])
        return cache[key]
    evaluate(theta[:2])
    for k in itertools.product(np.linspace(*BOUNDS[0],11),np.linspace(*BOUNDS[1],17)):evaluate(k)
    starts=[]
    for _,p in sorted(cache.values(),key=lambda v:v[0]):
        if all(np.linalg.norm((p[:2]-q)/[.85,.75])>.12 for q in starts):starts.append(p[:2])
        if len(starts)==2:break
    for k in starts:minimize(lambda x:evaluate(x)[0],k,method='Nelder-Mead',bounds=BOUNDS[:2],options={'maxiter':120,'fatol':1e-10,'xatol':2e-6})
    return min(cache.values(),key=lambda v:v[0])[1],len(cache)


def main():
    root=Path(__file__).resolve().parent;raw=json.loads((root/'results.json').read_bytes());out={}
    for key,old in raw['rows'].items():
        seed,n=old['seed'],old['repeats'];truth=np.array(old['unknown_truth_for_evaluation_only']);rng=np.random.default_rng(seed);rng.random(5);sh=np.linspace(-1,1,194)[:-1]+rng.uniform(.001,.009);lph=graph(truth,sh)
        yh=rng.binomial(256,np.exp(lph));y=np.random.default_rng(np.random.SeedSequence([seed,n])).binomial(n,np.exp(graph(truth,S)))
        t=time.perf_counter();theta=np.array(old['methods']['direct']['parameters']);curve=[train_loss(theta,y,n)];neval=0
        for _ in range(5):
            candidate,count=step(theta,y,n);neval+=count;accepted=False
            for size in (1.,.5,.25,.125,.0625,.03125,.015625):
                trial=theta+size*(candidate-theta);nll=train_loss(trial,y,n)
                if nll<curve[-1]-1e-12:theta=trial;curve.append(nll);accepted=True;break
            if not accepted or curve[-2]-curve[-1]<1e-10:break
        secs=time.perf_counter()-t;res=metrics(lph,graph(theta,sh),yh,256);res.update(seconds_refinement=secs,seconds_including_original_direct=secs+old['methods']['direct']['seconds'],hidden_search_candidate_evaluations=neval,training_losses=curve,parameters=theta.tolist(),hidden_threshold_error=float(theta[1]-truth[1]),hidden_slope_error=float(theta[0]-truth[0]))
        out[key]=res;print(key,res['probability_rmse'],res['seconds_including_original_direct'],flush=True)
    (root/'fisher_results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
