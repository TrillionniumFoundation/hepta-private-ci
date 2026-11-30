"""Continuous-margin validation for the projected nonlinear two-layer boundary network."""
from pathlib import Path
import argparse
from hashlib import sha256
import json,sys
import numpy as np
from scipy.special import ndtr
from threadpoolctl import threadpool_limits

S=.23;DT=.12;W=S*np.sqrt(DT);M=.08-.02-S*S/2;A=.18
VARIANTS={"native":(1,.56),"half_old_cap":(2,.56),"half_wide":(2,1.16),"quarter_wide":(4,2.06)}
def grid(k,last):
    h=.075/k
    return .26+np.arange(int(np.ceil(-.26/h)),int(np.round((last-.26)/h))+1)*h

def step_matrices(grid,mu,dw):
    edge=np.r_[0.,(grid[1:]+grid[:-1])/2,np.inf]
    x=grid-dw;active=x>0;x=np.maximum(x,0.)
    c=np.exp(-2*mu*x/S**2)
    a=ndtr((edge-x[:,None]-mu*DT)/W)
    b=ndtr((edge+x[:,None]-mu*DT)/W)
    k=np.maximum(np.diff(a,axis=1)-c[:,None]*np.diff(b,axis=1),0.)*active[:,None]
    hit=np.where(active,ndtr((-x-mu*DT)/W)+c*ndtr((-x+mu*DT)/W),1.)
    return k,hit

def constant():
    out={};n=80;times=DT*np.arange(1,n+1)
    for mu in [-.16,-.04,M,.15,.24]:
        x=.26;z=S*np.sqrt(times)
        F=ndtr((-x-mu*times)/z)+np.exp(-2*mu*x/S**2)*ndtr((-x+mu*times)/z)
        f=np.diff(np.r_[0.,F])
        rate=f.copy()
        # First hit at tick i consumes the following tick before activity resumes.
        for k in range(2,n):
            rate[k]+=np.dot(f[:k-1],rate[k-2::-1])
        exact=rate.cumsum()
        row={"exact_count_at_20_80":exact[[19,79]].tolist(),"variants":{}}
        for tag,(k,cap) in VARIANTS.items():
            g=grid(k,cap);ix=np.argmin(abs(g-.26));p=np.zeros(len(g));p[ix]=1.;r=0.
            K,h=step_matrices(g,mu,0.);counts=[];noreset=p.copy();Fs=[]
            for t in range(n):
                new=p@K;new[ix]+=r;r=p@h;p=new;counts.append(r)
                noreset=noreset@K;Fs.append(1-noreset.sum())
            count=np.cumsum(counts)
            row["variants"][tag]=dict(bins=len(g),count_at_20_80=count[[19,79]].tolist(),
                  max_count_error=float(abs(count-exact).max()),max_first_hit_error=float(abs(np.array(Fs)-F).max()))
        out[str(mu)]=row
    return out

class Basis:
    def __init__(self,curve):
        p=curve.ref
        self.e0=curve.equity(.56);self.q0=curve.put(.035,p.boundary,p.gamma)
        self.x=np.linspace(0,4.,20001)
        self.e=curve.equity(self.x)/self.e0;self.q=curve.put(self.x,p.boundary,p.gamma)/self.q0
        self.e26=float(curve.equity(.26)/self.e0);self.q26=float(curve.put(.26,p.boundary,p.gamma)/self.q0)
        v=(self.x[1:]+self.x[:-1])/2
        self.err=float(max(abs(np.interp(v,self.x,self.e)-curve.equity(v)/self.e0).max(),
                         abs(np.interp(v,self.x,self.q)-curve.put(v,p.boundary,p.gamma)/self.q0).max()))
    def values(self,x):
        if x.max()>self.x[-1]+1e-12:raise ValueError("price lookup exhausted")
        return np.interp(x,self.x,self.e),np.interp(x,self.x,self.q)

def drift(d,oldE,oldQ,basis):
    return M+.20*d-.14*(oldE-basis.e26)-.14*(oldQ-basis.q26)

class Mesh:
    def __init__(self,b,refine,cap):
        self.b=b;self.g=grid(refine,cap);self.ix=np.argmin(abs(self.g-.26))
        self.p=np.zeros(len(self.g));self.p[self.ix]=1.;self.r=0.;self.l=0.
        self.e,self.q=b.values(self.g)
        self.E=b.e26;self.Q=b.q26
    def step(self,d,w):
        k,f=step_matrices(self.g,drift(d,self.E,self.Q,self.b),w-self.l)
        hit=self.p@f;p=self.p@k;p[self.ix]+=self.r;self.p=p;self.r=hit;self.l=w
        self.E=p@self.e*np.exp(w);self.Q=p@self.q*np.exp(w)
        return np.array([hit,p@self.g/.56,(w/A+1)/2,self.E/np.exp(A),self.Q/np.exp(A)])

class Population:
    def __init__(self,b,n,rng):
        self.b=b;self.rng=rng;self.x=np.full(n,.26);self.r=np.zeros(n,bool);self.l=0.
        self.E=b.e26;self.Q=b.q26;self.max_observed=.26
    def step(self,d,w):
        mu=drift(d,self.E,self.Q,self.b);x=self.x-(w-self.l);self.l=w
        y=x+mu*DT+W*self.rng.normal(size=len(x));u=self.rng.uniform(size=len(x))
        healthy=(x>0)&(y>0)&(~self.r)
        hit=(~self.r)&(~healthy);hit[healthy]=np.log(u[healthy])<(-2.*x[healthy]*y[healthy]/(W*W))
        y[self.r]=.26;y[hit]=0.;self.r=hit;self.x=y
        self.max_observed=max(self.max_observed,y.max())
        e,q=self.b.values(y);e[hit]=0.;q[hit]=0.
        self.E=e.mean()*np.exp(w);self.Q=q.mean()*np.exp(w)
        return np.array([hit.mean(),y.mean()/.56,(w/A+1)/2,self.E/np.exp(A),self.Q/np.exp(A)])

def run_pair(layers,drives,walls):
    a,b=layers;p=[];active=[]
    for d,w in zip(drives,walls):
        h=a.step(d,w)
        u=np.tanh(2*(h[0]-.10)+h[1]-.45+h[3]-h[4])
        w2=A*np.tanh(.75*(2*h[2]-1)+h[0]-.10)
        h2=b.step(u,w2);p.append(np.r_[h,h2])
    return np.array(p)

def main():
    p=argparse.ArgumentParser()
    for key in ["data","stack","dual","pricing","put"]:p.add_argument(key,type=Path)
    p.add_argument("dataset");p.add_argument("--out",type=Path,default=Path("results"));a=p.parse_args()
    for d in [a.stack,a.dual]:sys.path.insert(0,str(d.resolve()))
    from run import read_ts
    from dual import Equity,load
    curve=Equity(load(a.pricing),load(a.put).common_wall_put);prices=Basis(curve)
    a.out.mkdir(exist_ok=True,parents=True)
    if a.dataset=="constant":
        (a.out/"constant.json").write_text(json.dumps(constant(),indent=2)+"\n");return
    path=a.data/(a.dataset+"_TRAIN.ts")
    x,y=read_ts(path);raw=(x[0]-x.mean(axis=(0,1)))/np.maximum(x.std(axis=(0,1)),1e-8)
    d=np.tanh(raw[:,0]);w=A*(np.tanh(raw[:,1]) if raw.shape[1]>1 else np.r_[0.,d[:-1]])
    grids={name:run_pair([Mesh(prices,*v),Mesh(prices,*v)],d,w) for name,v in VARIANTS.items()}
    reps=[];max_x=0.;n=16384
    for seq in np.random.SeedSequence(47558).spawn(8):
        layers=[Population(prices,n,np.random.default_rng(s)) for s in seq.spawn(2)]
        reps.append(run_pair(layers,d,w));max_x=max(max_x,*(v.max_observed for v in layers))
    reps=np.array(reps);mean=reps.mean(axis=0)
    se=reps.std(axis=0,ddof=1)/np.sqrt(len(reps))
    summary={};counts=reps[:,:,[0,5]].sum(axis=1)
    for name,h in grids.items():
        summary[name]=dict(mean_abs_ports=float(abs(h-mean).mean()),
            max_abs_ports=float(abs(h-mean).max()),cum_hit_bias=(h[:,[0,5]].sum(axis=0)-counts.mean(axis=0)).tolist())
    result=dict(dataset=a.dataset,source_sha256=sha256(path.read_bytes()).hexdigest(),
            source_case_index=0,coordinate_index=0,population_replicates=8,particles_per_rep=n,
            input_dims=raw.shape[1],max_sampled_margin=float(max_x),price_interpolation_midpoint_error=prices.err,
            max_port_mc_se=float(se.max()),mc_mean_counts=counts.mean(axis=0).tolist(),
            mc_count_se=(counts.std(axis=0,ddof=1)/np.sqrt(len(reps))).tolist(),variants=summary)
    fp=a.out/(a.dataset+".npz");np.savez_compressed(fp,mc=reps,drive=d,wall=w,**grids)
    result["arrays_sha256"]=sha256(fp.read_bytes()).hexdigest()
    (a.out/(a.dataset+".json")).write_text(json.dumps(result,indent=2)+"\n")
    print(a.dataset,summary["native"]["cum_hit_bias"],summary["quarter_wide"]["cum_hit_bias"],flush=True)

if __name__=="__main__":
    with threadpool_limits(limits=1):main()
