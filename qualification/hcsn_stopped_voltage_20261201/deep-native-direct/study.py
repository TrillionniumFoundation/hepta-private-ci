"""Prospective paired two-native-price-stage study. All five parameters are unknown to each learner."""
import hashlib
import itertools
import json
import os
from pathlib import Path
import sys
import time

for _key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_key]='1'
import numpy as np
from scipy.optimize import minimize,lsq_linear
from scipy.special import expit
from native_graph import C,BASE_LOSS,K,graph,prices,terminal

SEEDS=(5503,5701,5869,6113)
BOUNDS=np.array([[.4,1.25],[-.4,.35],[-3.,-.3],[-2.,3.],[-4.,5.]])
S=np.linspace(-1,1,49)
STARTS=([.48,-.22,-1.45,.65,1.2],[.88,.20,-1.45,.65,1.2],[1.16,-.04,-1.45,.65,1.2])


def affine(z):
    return np.column_stack((np.ones(len(z[0])),z[0],z[1]-BASE_LOSS))


def empirical(s,y,n):
    pp=(y+.5)/(n+1.)
    variance=(1-pp)/(n*pp*(K[None,:]**2))
    d=np.sum((-np.log(pp)/K[None,:])/variance,axis=1)/np.sum(1/variance,axis=1)
    lo=np.full(len(s),.0405);hi=np.full(len(s),.7995)
    low=terminal(lo);high=terminal(hi);clipped=int(((d<low)|(d>high)).sum());d=np.clip(d,low,high)
    for _ in range(40):
        mid=(lo+hi)/2;below=terminal(mid)<d;lo=np.where(below,mid,lo);hi=np.where(below,hi,mid)
    z=(lo+hi)/2;eta=np.log((z-.04)/(.80-z))
    _,slope=terminal(z,True);dz=(z-.04)*(.80-z)/.76
    weight=np.sum(1/variance,axis=1)*(slope*dz)**2
    return eta,np.sqrt(weight/weight.mean()),clipped


def fit_direct(s,y,n,oracle=None):
    start=time.perf_counter();eta,w,clipped=empirical(s,y,n);calls=0;box=BOUNDS[2:].T;memo={}
    def fit(x):
        nonlocal calls
        a,t=map(float,x);key=(a,t)
        if key in memo:return memo[key]
        h=affine(prices(a*(s-t)));design=h*w[:,None];response=eta*w
        c=np.linalg.lstsq(design,response,rcond=None)[0]
        if np.any(c<box[0]) or np.any(c>box[1]):c=lsq_linear(design,response,bounds=(box[0],box[1]),method='bvls',tol=1e-10).x
        calls+=1;score=np.mean((design@c-response)**2)
        memo[key]=(float(score),np.r_[a,t,c]);return memo[key]
    if oracle is not None:fit(oracle)
    else:
        candidates=[fit(pair) for pair in itertools.product(np.linspace(*BOUNDS[0],15),np.linspace(*BOUNDS[1],21))]
        starts=[]
        for _,v in sorted(candidates,key=lambda z:z[0]):
            if all(np.linalg.norm((v[:2]-a)/[.85,.75])>.10 for a in starts):starts.append(v[:2])
            if len(starts)==3:break
        for a in starts:minimize(lambda x:fit(x)[0],a,method='Nelder-Mead',bounds=BOUNDS[:2].tolist(),options={'maxiter':160,'xatol':2e-6,'fatol':1e-10})
    best=min(memo.values(),key=lambda x:x[0]);return best[1],dict(seconds=time.perf_counter()-start,unique_hidden_candidates=calls,inverse_clipped_stimuli=clipped,wls=float(best[0]))


def object_(theta,s,y,n):
    lp,j=graph(theta,s,True);left=-np.expm1(lp);prob=np.exp(lp)
    loss=-np.mean((y*lp+(n-y)*np.log(left))/n)
    g=np.einsum('ij,ijk->k',(prob-y/n)/left,j)/lp.size
    return float(loss),g


def fit_bp(s,y,n,starts):
    start=time.perf_counter();tot=0;sol=[]
    for init in starts:
        res=minimize(object_,init,args=(s,y,n),jac=True,bounds=BOUNDS.tolist(),method='L-BFGS-B',options=dict(ftol=2e-13,gtol=2e-8,maxiter=350,maxls=32))
        sol.append(res);tot+=res.nfev
    best=min(sol,key=lambda x:x.fun);return best.x,dict(seconds=time.perf_counter()-start,evaluations=tot,per_start_status=[int(x.status) for x in sol],function=float(best.fun))


def affine_baseline(s,y,n):
    def pred(w,x):
        z=.04+.76*expit(w[0]+w[1]*x);return -terminal(z)[:,None]*K
    def objective(w):
        lp=pred(w,s);return -np.mean((y*lp+(n-y)*np.log(-np.expm1(lp)))/n)
    begin=time.perf_counter();res=minimize(objective,[-1.4,0.],method='L-BFGS-B',bounds=[(-3.,-.3),(-4.,4.)])
    return lambda x:pred(res.x,x),dict(seconds=time.perf_counter()-begin,evaluations=int(res.nfev))


def metrics(lp0,lp,y,n):
    q=np.exp(lp0);p=np.exp(lp)
    ce=-np.mean(q*lp+(1-q)*np.log(-np.expm1(lp)));ent=-np.mean(q*lp0+(1-q)*np.log(-np.expm1(lp0)))
    obs=-np.mean((y*lp+(n-y)*np.log(-np.expm1(lp)))/n)
    return dict(held_true_cross_entropy=float(ce),oracle_entropy=float(ent),excess_nats_per_outcome=float(ce-ent),observed_held_nll=float(obs),probability_rmse=float(np.sqrt(np.mean((q-p)**2))))


def numerical_checks():
    xx=np.linspace(.003,1.75,111);e,l,de,dl=prices(xx,True)
    ev=np.array([C.equity(x)/C.boundary for x in xx]);lv=np.array([(C.amortized+C.terminal-C.bond(x))/C.face for x in xx]);eg=np.array([C.equity_gradient(x)/C.boundary for x in xx])
    h=2e-6;lg=(prices(xx+h)[1]-prices(xx-h)[1])/(2*h);theta=np.array([.86,.071,-1.5,.74,1.45]);cnt=np.broadcast_to(np.array([11,6]),(len(S),2));_,g=object_(theta,S,cnt,32)
    diff=np.array([(object_(theta+v*h,S,cnt,32)[0]-object_(theta-v*h,S,cnt,32)[0])/(2*h) for v in np.eye(5)])
    z=np.linspace(.0405,.7995,127);dist,dd=terminal(z,True)
    results=dict(scalar_equity_max_abs=float(max(abs(e-ev))),scalar_credit_max_abs=float(max(abs(l-lv))),scalar_equity_gradient_max_abs=float(max(abs(de-eg))),credit_derivative_fd_max_abs=float(max(abs(dl-lg))),bp_gradient_fd_max_abs=float(max(abs(g-diff))),terminal_min_derivative=float(dd.min()),baseline_boundary=C.boundary)
    assert max(results[k] for k in results if k.endswith('abs'))<2e-6 and dd.min()>0,results
    return results


def main(dest):
    start=time.perf_counter();checks=numerical_checks();results=dict(protocol_sha256=hashlib.sha256(Path(__file__).with_name('PROTOCOL.md').read_bytes()).hexdigest(),checks=checks,common_setup_seconds=time.perf_counter()-start,timing='one process one thread, training includes native feature evaluation and nonlinear searches',rows={})
    for sid in SEEDS:
        rng=np.random.default_rng(sid);theta=np.array([rng.uniform(.62,1.),rng.uniform(-.16,.16),rng.uniform(-1.58,-1.32),rng.uniform(.59,.89),rng.uniform(1.20,1.90)])
        sh=np.linspace(-1,1,194)[:-1]+rng.uniform(.001,.009);lph=graph(theta,sh);yh=rng.binomial(256,np.exp(lph));lpt,j=graph(theta,S,True);sig=np.linalg.svd(np.exp(lpt)[:,:,None].reshape(-1,1)*j.reshape(-1,5),compute_uv=False)
        for n in (32,2048):
            y=np.random.default_rng(np.random.SeedSequence([sid,n])).binomial(n,np.exp(lpt))
            th,dr=fit_direct(S,y,n);tb,bp=fit_bp(S,y,n,STARTS);tr,hy=fit_bp(S,y,n,[th]);to,oracle=fit_direct(S,y,n,theta[:2]);fn,control=affine_baseline(S,y,n)
            rows={}
            for name,param,result in [('direct',th,dr),('likelihood_bp',tb,bp),('direct_plus_bp',tr,hy),('oracle_hidden_direct',to,oracle)]:
                result.update(metrics(lph,graph(param,sh),yh,256));result.update(parameters=param.tolist(),parameter_signed_error=(param-theta).tolist());rows[name]=result
            rows['direct_plus_bp']['seconds_including_direct']=hy['seconds']+dr['seconds'];control.update(metrics(lph,fn(sh),yh,256));rows['affine_baseline']=control
            results['rows'][f'{sid}/{n}']=dict(seed=sid,repeats=n,unknown_truth_for_evaluation_only=theta.tolist(),probability_jacobian_singular_values=sig.tolist(),jacobian_condition=float(sig[0]/sig[-1]),train_count_sha256=hashlib.sha256(y.astype('<i8').tobytes()).hexdigest(),held_count_sha256=hashlib.sha256(yh.astype('<i8').tobytes()).hexdigest(),methods=rows)
            tmp=dest.with_suffix('.writing');tmp.write_text(json.dumps(results,indent=2,allow_nan=False)+'\n');tmp.replace(dest);print(sid,n,[(n,round(r['probability_rmse'],5),round(r['seconds'],3)) for n,r in rows.items()],flush=True)

if __name__=='__main__':main(Path(sys.argv[1]))
