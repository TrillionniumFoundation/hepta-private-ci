"""Wire-only C1 statistical screening with a known input covariance metric."""
import retention as rt
import json
from pathlib import Path
from argparse import ArgumentParser
import numpy as np
from scipy.stats import chi2
import flow

NOISE = .10
LENGTH = 544
RISK = .001


def transition(x):
    t = np.clip(x,0.,1.)
    return t*t*(3-2*t)


def calibrate(p,train):
    U = p["win"]
    # H is the pseudoinverse of the projected white-noise covariance.
    H = np.linalg.pinv(U.T@U,hermitian=True,rcond=1e-12)
    delta = np.linalg.norm(U@H@U.T-np.eye(len(U)),ord=2)
    if delta>1e-9: raise ArithmeticError("rank condition")
    radius = NOISE*np.sqrt(chi2.isf(RISK/LENGTH,len(U)))
    upper = np.linalg.norm(train,axis=-1).min()
    if upper<=radius: raise ArithmeticError("training and null margins overlap")
    return H, np.linalg.norm(U,2)**2, radius**2, upper**2, delta


class Reader:
    def __init__(self,n,p,cal):
        self.prev, self.mem = rt.init(n),rt.init(n)
        self.w,self.b = p["w"],p["b"]
        self.head,self.base = p["out"],p["bias"]
        self.mass = np.zeros((n,1))
        self.total = np.zeros((n,16))
        self.H,self.energy,self.lo,self.hi,_ = cal

    def push(self,message):
        x,a,m = self.prev
        c,p = rt.force(x)
        regen = .65*(p-flow.P0)
        nx = flow.D+(message-.35*m)/2.6
        v = ((nx-x)/.38+(x-flow.D)+.8*(c-flow.C0)+regen-a)/.45
        v0 = np.tanh(self.b+m@self.w)
        r = rt.inverse(v)-rt.inverse(v0)
        self.prev = nx,a+.152*(regen-a),message
        eps = rt.EPS
        trustworthy = lambda u: np.prod(transition((1-np.abs(u)-2*eps)/(2*eps)),axis=1,keepdims=True)
        cert = trustworthy(v)*trustworthy(v0)
        q = np.sum((r@self.H)*r,axis=1,keepdims=True)
        safe = np.sum(r*r,axis=1,keepdims=True)/self.energy
        e = cert*q+(1-cert)*safe
        alpha = transition((e-self.lo)/(self.hi-self.lo))
        update = rt.step(self.mem,r,self.w,self.b)
        self.mem = tuple(s+alpha*(f-s) for s,f in zip(self.mem,update))
        self.total += alpha*self.mem[2]
        self.mass += alpha
        return alpha[:,0],e[:,0]

    def score(self):
        f = np.column_stack((self.total/(self.mass+rt.PRIOR),self.mem[2]))
        return f@self.head+self.base


def evaluate(name,folder):
    train,_,(data,y,_) = rt.load_data(name,folder)
    with np.load(rt.HERE/"checkpoints"/(name+"_13_hx.npz"),allow_pickle=False) as s:
        p = dict(s)
    cal = calibrate(p,train[0])
    pred = flow.run("hx",p,data)[0].argmax(1)
    out = dict(radius=float(np.sqrt(cal[2])),full_write=float(np.sqrt(cal[3])),
               metric_error=cal[4],norm_U=float(np.sqrt(cal[1])),
               oracle=int((pred==y).sum()),n=len(data),cases=[])
    n,T,d = data.shape
    base_seed = 82171 if name=="audio" else 82172
    for seed,lead,sd in [(base_seed,0,.10),(113,32,.10),(786,32,.10),(5891,32,.10),(113,32,.15)]:
        rng = np.random.default_rng(seed)
        onset = rng.integers(1,lead+1,n) if lead else np.zeros(n,int)
        end = onset+T-1
        receiver = Reader(n,p,cal)
        source = rt.init(n)
        loss,spurious = np.zeros(n),np.zeros(n)
        initial,final = np.full(n,-1),np.full(n,-1)
        tails = np.zeros(n)
        defect = -np.inf
        for t in range(end.max()+513):
            x = rng.normal(size=(n,d))*sd
            signal = (t>=onset)&(t<=end)
            x[signal] = data[signal,t-onset[signal]]
            source = rt.step(source,x@p["win"],p["w"],p["b"])
            g,e = receiver.push(source[2])
            defect = max(defect,float(np.max(e-np.sum(x*x,1))))
            loss[signal] += 1-g[signal]
            noise = (~signal)&(t<=end+512)
            spurious[noise] += g[noise]
            tails[(t>end)&noise] += g[(t>end)&noise]
            first,last = end==t,end+512==t
            if first.any() or last.any():
                k = receiver.score().argmax(1)
                initial[first],final[last] = k[first],k[last]
        if (initial<0).any() or (final<0).any() or not np.isfinite(defect): raise ValueError("invalid")
        if np.any((tails==0)&(initial!=final)): raise ValueError("nonzero drift")
        out["cases"].append(dict(seed=seed,lead=lead,sd=sd,correct=int((final==y).sum()),
            same_oracle=int((final==pred).sum()),same_end=int((final==initial).sum()),
            any_noise_write=int((spurious>0).sum()),any_tail_write=int((tails>0).sum()),
            missed_signal_mass=rt.stats(loss),max_energy_overshoot=defect))
        print(name,seed,lead,sd,out["cases"][-1],flush=True)
    return out


if __name__=="__main__":
    parser = ArgumentParser()
    parser.add_argument("--audio",type=Path,default=rt.HERE.parent/"audio")
    opt = parser.parse_args()
    result = {name:evaluate(name,opt.audio) for name in ("digits","audio")}
    Path("metric_gate.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
