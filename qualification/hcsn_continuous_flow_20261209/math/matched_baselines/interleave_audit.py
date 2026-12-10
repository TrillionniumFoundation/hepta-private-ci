"""Verify the scheduling log, scores and one-second checkpoints independently."""
from pathlib import Path
import hashlib
import sys
import json
import argparse
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.special import ndtr
import audit

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from hx_exact_reference import Parameters,boundary,equity

NAMES = ("Transformer","LIF","GRU","MLP","Flow","Gate","NoWait")
SEEDS = [123,456,789]


class ScalarReference:
    """Reprice from quadrature, then solve in log threshold by secant updates."""
    def __init__(self):
        cases = audit.read(HERE.parent/"hx_cost_boundary/cases.json")
        cfg = next(k for k in cases["configurations"] if k["name"]=="baseline")
        p = Parameters(**dict(cases["base_parameters"],r=.09375,delta=.078125,sigma=.25,
                              recovery=.1,maturity=cfg["maturity"],liquidity=cfg["liquidity"]))
        self.g,self.e = p.gamma,p.eta
        self.b = boundary(p)
        self.C = (self.b*p.recovery/p.maturity-(1-p.tax)*p.coupon-p.p)/p.r
        self.A = ((1-self.e)*self.b-self.e*self.C)/(self.g+self.e)
        self.D = (-(1+self.g)*self.b-self.g*self.C)/(self.g+self.e)
        self.disc = np.exp(-p.r*.1)
        self.ea = equity(.2,p,self.b)
        grid = np.linspace(.03,.13,513)
        self.E = CubicSpline(grid,[equity(x,p,self.b) for x in grid])
        test = grid[1::13]-.5*(grid[1]-grid[0])
        self.spline_error = float(abs(self.E(test)-[equity(x,p,self.b) for x in test]).max())
        assert self.spline_error<1.e-9
        self.low = self.fields(-.004)[0]
        self.span = self.fields(-.016)[0]-self.low
        q = (1+self.g)*self.b*np.exp(-.018)/2.
        rmin = self.fields(-.002)[2]
        nmax = 2*np.exp(-self.g*(.03+.002))/rmin
        mmax = 2*self.g**2*nmax/(q*rmin**2)
        self.se,self.sn = 3./self.span/nmax,3./self.span/mmax
        self.residual = 0.
        self.total_roots = 0

    def fields(self,c):
        b = self.b*np.exp(c)
        m = self.A*np.exp(-self.g*c)
        p = self.D*np.exp(self.e*c)
        ext = b+m+p+self.C
        derivative = b-self.g*m+self.e*p
        rho = 1.-self.disc*np.exp(self.g*(c-.2))
        return self.disc*self.ea-ext-rho*derivative/self.g,derivative,rho

    def cell(self,z,v,ue,un):
        x = .03+.1*v
        base = self.E(x)

        def error(c):
            k,ec,rho = self.fields(c)
            h = np.exp(-self.g*(x-c))
            logit = z+ue*self.se*(base+h*ec/self.g)-un*self.sn*h/rho
            return k-self.low-self.span/(1.+np.exp(-logit))

        lower,upper = -.016,-.004
        q0,q1 = error(lower),error(upper)
        for _ in range(12):
            done = abs(q1)<3.e-12
            if np.all(done):
                break
            nxt = np.where(done,upper,upper-q1*(upper-lower)/np.where(done,1.,q1-q0))
            lower,upper,q0,q1 = upper,nxt,q1,error(nxt)
        err = float(np.max(np.abs(q1)))
        assert err<3e-11 and -.016001<np.min(upper)<=np.max(upper)<-.003999
        self.residual=max(self.residual,err)
        self.total_roots+=q1.size
        d = x-upper
        vol = .25*np.sqrt(.1)
        return (-.010-upper)/.006,ndtr((.1/64-d)/vol)+np.exp(.5*d)*ndtr((-.1/64-d)/vol)

    def forward(self,name,p,x):
        if name in audit.MODELS:
            return audit.forward(name,p,x)[0]
        if name!="Gate":
            ue,un = [.0625+.375/(1.+np.exp(-p[k])) for k in ("ug","wg")]
        h = np.zeros((len(x),26))
        available = 1.
        outputs = []
        for a in x.transpose(1,0,2):
            z,raw = np.split(a@p["w"]+h@p["rec"]+p["b"],2,axis=1)
            v = 1./(1.+np.exp(-raw))
            if name=="Gate":
                candidate,prob = np.tanh(.5*z),1.-v
            else:
                candidate,prob = self.cell(z,v,ue,un)
            gate = prob*available
            h = (1.-gate)*h+gate*candidate
            outputs.append(h)
            available = (1.-gate) if name!="NoWait" else 1.
        return np.hstack(outputs)@p["out"]+p["intercept"]


def run(data,folder,base_dir,hx_dir):
    x,y,split = audit.load_data(data)
    record = audit.read(folder/"RESULT.json")
    assert record["passed"]
    pinfile = HERE/"INTERLEAVE_MANIFEST.json"
    assert audit.digest(pinfile)==record["source_sha"]
    for f,h in audit.read(pinfile)["files"].items():
        assert audit.digest(HERE/f)==h
    for f,h in record["evidence"].items():
        assert audit.digest(folder/f)==h
    for path in [base_dir,hx_dir]:
        assert audit.digest(path/"RESULT.json")==record["prior"][path.name]
    clocks = dict(np.load(folder/"CLOCKS.npz",allow_pickle=False))
    weights = dict(np.load(folder/"WEIGHTS.npz",allow_pickle=False))
    logits = dict(np.load(folder/"SCORES.npz",allow_pickle=False))
    rounds = audit.read(folder/"ROUNDS.json")
    checks, summary = {},{}
    ref = ScalarReference()
    for n,seed in enumerate(SEEDS):
        tags = [f"{a}_{seed}" for a in NAMES]
        stops = [len(clocks[k]) for k in tags]
        expected = []
        for i in range((max(stops)+7)//8):
            row = []
            for j in range(7):
                m = (i+n+j)%7
                if i*8<stops[m]:
                    row.append([NAMES[m],i*8,min(8*(i+1),stops[m])])
            expected.append(row)
        assert rounds[str(seed)]==expected
        for tag in tags:
            name = tag.split("_")[0]
            info = record["models"][tag]
            assert info["params_bitwise_same"] and info["max_abs_prior_weight"]==0
            assert info["first_epoch_match"]
            steps = clocks[tag]
            assert (steps>0).all() and len(steps)==info["updates"]+1
            assert steps[:-1].sum(0).tolist()==[info["wall_ns"],info["cpu_ns"]]
            assert info["wall_ns"]<=1_000_000_000<info["next_ns"]==int(steps[:,0].sum())
            rng = np.random.default_rng(seed)
            full,rem = divmod(info["updates"],47)
            slices = [rng.permutation(5995) for _ in range(full)]
            slices.append(rng.permutation(5995)[:rem*128])
            assert hashlib.sha256(np.concatenate(slices).astype("<i8").tobytes()).hexdigest()==info["roster"]
            w = {k[len(tag)+1:]:a for k,a in weights.items() if k.startswith(tag+"_")}
            assert sum(a.size for a in w.values())==info["params"]
            errors = []
            for idx,part in enumerate(("validation","public"),start=1):
                mask = split==idx
                xin = x[mask]
                new = np.vstack([ref.forward(name,w,xin[k:k+400]) for k in range(0,len(xin),400)])
                old = logits[tag+"_"+part]
                assert np.array_equal(new.argmax(1),old.argmax(1))
                err = float(abs(new-old).max())
                assert err < 2.e-6
                errors.append(err)
                audit.metrics(old,y[mask],info[part])
            checks[tag] = max(errors)
    for name in NAMES:
        rows = [record["models"][f"{name}_{s}"] for s in SEEDS]
        values = {k:[d[k] for d in rows] for k in ("wall_ns","cpu_ns","updates")}
        for part in ("validation","public"):
            values[part] = [d[part]["accuracy"] for d in rows]
        summary[name] = {key:dict(values=vals,mean=float(np.mean(vals)),std=float(np.std(vals)))
                         for key,vals in values.items()}
    return dict(verified_result_sha256=audit.digest(folder/"RESULT.json"),
                reviewed=len(checks),top1_rows=len(checks)*4997,top1_errors=0,
                abs_logit_max=max(checks.values()),errors=checks,
                spline_error=ref.spline_error,roots=ref.total_roots,max_secant_residual=ref.residual,
                summary=summary,passed=True)


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    for f in ("data","folder","baseline","hx"):
        ap.add_argument(f,type=Path)
    args=ap.parse_args()
    print(json.dumps(run(args.data,args.folder,args.baseline,args.hx),indent=2,allow_nan=False))

