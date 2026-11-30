"""A categorical first-spike race built from all-original smooth-pasting price cells."""
import argparse
import json
from pathlib import Path
import sys
import time
import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.interpolate import PchipInterpolator
from scipy.special import log_ndtr,ndtr
from scipy.integrate import quad

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
sys.path.insert(0,str(here.parent/'target_inverse'))
from native_credit import NativeReceiver

class Race:
    def __init__(self,tab,order=192):
        self.cell=NativeReceiver(tab,'native');self.V=1.38*tab['boundary']
        limit=float(tab['knots'][-1]);x=np.linspace(0.,limit,int(round(8192*limit))+1)
        self.inverse_z=PchipInterpolator(self.cell.z(x),x,extrapolate=False)
        self.nodes,self.weights=leggauss(order)

    def rates(self,u):
        # U is the first hitting time from 1 for a Brownian motion with drift -1.
        # Work in log physical time. Beyond both limits the omitted mass is negligible.
        u=np.asarray(u,dtype=float)
        low=-12.-u.max();high=5.-u.min()
        l=.5*(high+low)+.5*(high-low)*self.nodes
        wt=.5*(high-low)*self.weights
        lt=l[:,None]+u;t=np.exp(lt);s=np.sqrt(t)
        lh=-.5*np.log(2*np.pi)-.5*lt-(1-t)**2/(2*t)
        a=log_ndtr((1-t)/s);b=2+log_ndtr((-1-t)/s)
        logS=a+np.log(-np.expm1(np.minimum(b-a,-1.e-14)))
        base=logS.sum(1);loghazard=lh-logS
        integrand=np.exp(base[:,None]+loghazard)
        q=wt@integrand
        H0=np.exp(loghazard)
        pair=(integrand*wt[:,None]).T@H0
        np.fill_diagonal(pair,0.);H=np.diag(pair.sum(1))-pair
        mx=wt@(np.exp(l)[:,None]*integrand)
        # Include the elementary integral of survival before the finite lower integration cut.
        mean=np.exp(low)+np.dot(wt,np.exp(l+base))
        return q,H,mean,mx

    def invert(self,p):
        p=np.asarray(p);k=len(p)
        if np.any(p<=0) or abs(p.sum()-1)>1e-11:raise ValueError('interior probability vector required')
        u=np.zeros(k);history=[]
        for j in range(60):
            q,h,_,_=self.rates(u);error=np.max(abs(q-p));history.append(float(error))
            if error<2e-12:return u,history
            change=np.linalg.solve(h[:-1,:-1],(q-p)[:-1])
            delta=np.r_[change,0.]
            largest=np.max(abs(delta))
            if largest>2.:delta*=2./largest
            for a in 2.**(-np.arange(23)):
                next_u=u-a*delta
                if np.linalg.norm(self.rates(next_u)[0]-p)<np.linalg.norm(q-p):
                    u=next_u;break
            else:raise ArithmeticError(('no decreasing Newton step',history,p.tolist()))
        raise ArithmeticError('inverse did not converge')

    def compile(self,p,delay):
        u,path=self.invert(p);mu=self.rates(u)[2]
        z=np.exp(-.5*u)*np.sqrt(delay/mu);x=self.inverse_z(z)
        if not np.all(np.isfinite(x)):raise ValueError('requested latency exceeds the certified price grid')
        wall=self.V/(1+x)
        return wall,path

    def decode(self,wall):
        z=self.cell.z(self.V/np.asarray(wall)-1)
        return self.rates(-2*np.log(z)),z

def sanity(race):
    rng=np.random.default_rng(81306);res={}
    for k in [2,6,20]:
        p=rng.dirichlet(np.ones(k)*1.2);walls,path=race.compile(p,.1)
        (q,H,mean,mx),z=race.decode(walls);u=-2*np.log(z);v=rng.normal(size=k);v/=np.linalg.norm(v);eps=1e-5
        qp,_,mp,_=race.rates(u+eps*v);qm,_,mm,_=race.rates(u-eps*v)
        tau=z*z*rng.wald(1,1,size=(262144,k))
        win=tau.argmin(1);wait=tau.min(1)
        sampled=np.bincount(win,minlength=k)/len(win)
        res[k]=dict(probability_error=float(abs(q-p).max()),mean_delay=mean,minimum_hessian_eigenvalue_on_contrast_space=float(np.linalg.eigvalsh(H)[1]),
            jacobian_error=float(abs((qp-qm)/(2*eps)-H@v).max()),delay_gradient_error=float(abs((mp-mm)/(2*eps)+mx@v)),
            euler_time_error=float(abs(mx.sum()-mean)),mc_winner_std_residual=float(np.max(abs(sampled-q)/np.sqrt(q*(1-q)/len(win)))),
            mc_mean_time=float(wait.mean()),mc_mean_time_SE=float(wait.std()/np.sqrt(len(win))),iterations=len(path)-1)
        assert abs(q-p).max()<1e-9 and abs(mean-.1)<1e-9 and np.max(abs((qp-qm)/(2*eps)-H@v))<1e-7
    pair=[]
    for ratio in [.1,.5,1.,2.,10.]:
        direct=2/np.pi*np.arctan(ratio)
        independent=quad(lambda x:np.sqrt(2/np.pi)*np.exp(-x*x/2)*(2*ndtr(ratio*x)-1),0,np.inf)[0]
        pair.append(dict(z2_over_z1=ratio,drift_zero_arctan=direct,integral=independent))
    return dict(dimensions=res,zero_drift_two_choice=pair)

def parent_api():
    try:import train as t
    except ImportError:import target_inversion as t
    return t
def parent_scores(archive,weights,table,seed,held):
    t=parent_api();data=t.load_panel(archive,held)
    if held:x,y,subject=data
    else:_,_,_,x,y,subject=data
    params=np.load(weights/f'{seed}.npz');w=[params[f'finance_direct_{j}'] for j in range(8)]
    scores=t.outputs(x,w,t.Chart(table,'finance'));order=np.argsort(-scores,axis=1,kind='stable')[:,:2]
    return order,y,subject

def fit(a,r,table):
    start=time.perf_counter();order,y,subjects=parent_scores(a.archive,a.checkpoints,table,a.seed,False)
    rows=[];bank=np.empty((36,6));delays=np.empty((36,2,6));errors=[];rng=np.random.default_rng(a.seed+5138)
    for i in range(6):
        for j in range(6):
            key=6*i+j
            idx=(order[:,0]==i)&(order[:,1]==j)
            if not idx.any():idx=(order[:,0]==i)
            if not idx.any():idx=np.ones(len(y),dtype=bool)
            c=np.bincount(y[idx],minlength=6)+.5;p=c/c.sum();bank[key]=p
            fast,path=r.compile(p,.05);slow,_=r.compile(p,.10);delays[key]=[fast,slow]
            (q,_,m,_),z=r.decode(fast);(q2,_,m2,_),z2=r.decode(slow)
            clocks=rng.wald(1,1,size=(262144,6));fastclock=clocks*z**2
            win=np.argmin(fastclock,axis=1);wait=fastclock.min(1)
            count=np.bincount(win,minlength=6);freq=count/len(win)
            assert count.min()>0 and np.array_equal(win,np.argmin(clocks*z2**2,axis=1))
            err=float(abs(q-p).max());errors.append(err)
            rows.append(dict(group=key,calibration_examples=int(idx.sum()),newton_steps=len(path)-1,
                probability_error=err,slow_probability_error=float(abs(q2-p).max()),
                fast_mean=m,slow_mean=m2,common_scale_max_error=float(np.max(abs(z2/z-np.sqrt(2)))),
                mc_counts=count.tolist(),mc_fast_mean=float(wait.mean()),mc_fast_SE=float(wait.std()/np.sqrt(len(win))),
                mc_max_standardized_error=float(np.max(abs(freq-p)/np.sqrt(p*(1-p)/len(win))))))
    f=a.out/f'{a.seed}.walls.npz';np.savez_compressed(f,wall=delays,calibration_probability=bank)
    import hashlib
    dev=dict(seed=a.seed,samples=len(y),subjects=np.unique(subjects).tolist(),groups=rows,sanity=sanity(r),
        largest_reconstruction_error=max(errors),seconds=time.perf_counter()-start,wall_sha256=hashlib.sha256(f.read_bytes()).hexdigest())
    (a.out/f'{a.seed}.dev.json').write_text(json.dumps(dev,indent=2)+'\n')

def test(a,r,table):
    import hashlib
    order,y,subjects=parent_scores(a.archive,a.checkpoints,table,a.seed,True)
    file=a.out/f'{a.seed}.walls.npz';record=json.loads((a.out/f'{a.seed}.dev.json').read_bytes())
    assert record['wall_sha256']==hashlib.sha256(file.read_bytes()).hexdigest()
    bank=np.load(file);ids=6*order[:,0]+order[:,1]
    out={};pbank=bank['calibration_probability'];baseline=pbank[ids];vecs={'labels':y,'subjects':subjects,'probability_table':baseline}
    for j,name in enumerate(['fast','slow']):
        qs=np.array([r.decode(w)[0][0] for w in bank['wall'][:,j]])
        q=qs[ids];vecs[name]=q;ridx=np.arange(len(y))
        # Equal-probability ties are exact in the data table, and perturbed by numerical quadrature.
        tied=np.isclose(q,q.max(1,keepdims=True),rtol=0,atol=3e-11)
        classes=tied.argmax(1)
        out[name]=dict(n=len(y),conditional_NLL=float(-np.log(q[ridx,y]).mean()),
            comparison_NLL=float(-np.log(baseline[ridx,y]).mean()),accuracy=float((classes==y).mean()),
            ordinary_accuracy=float((baseline.argmax(1)==y).mean()),max_probability_error=float(abs(baseline-q).max()),
            uncalibrated_parent_accuracy=float(np.mean(order[:,0]==y)),used_groups=len(np.unique(ids)))
    np.savez_compressed(a.out/f'{a.seed}.predictions.npz',**vecs)
    (a.out/f'{a.seed}.test.json').write_text(json.dumps(out,indent=2)+'\n')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ['archive','checkpoints','table','out']:parser.add_argument(name,type=Path)
    parser.add_argument('seed',type=int);parser.add_argument('stage',choices=['fit','test'])
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    table=json.loads(args.table.read_bytes());race=Race(table)
    (fit if args.stage=='fit' else test)(args,race,table)