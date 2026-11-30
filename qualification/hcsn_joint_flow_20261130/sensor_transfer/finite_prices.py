"""Matched recurrence using the audited repository's He-Xiong price implementations.

Run finite_prices.py --pricing-dir <runtime/src/hepta_continuous_spiking>
--speech-data speech.npz --reference benchmark_results.json --out finite_results.json
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

from benchmark import (Encoder, accuracy, bench_time, calibrate, digits, events, evaluate,
                       normal_equations, shuffled, speech, update)
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.linalg import cho_factor, cho_solve


def import_source(directory,name):
    path=directory/(name+".py")
    spec=importlib.util.spec_from_file_location("hcsn_ref_"+name,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    return module,hashlib.sha256(path.read_bytes()).hexdigest()


class Quotes:
    def __init__(self, directory):
        pricing,hs1=import_source(directory,"pricing")
        puts,hs2=import_source(directory,"put_pricing")
        self.hashes={"pricing.py":hs1,"put_pricing.py":hs2}
        self.prices=pricing.Prices(pricing.Contract())
        self.puts=puts
        p=self.prices
        self.B=p.boundary
        self.gamma=puts.decay_exponent(p.p.r,p.p.payout,p.p.sigma)
        self.K=puts.strike_for_boundary(self.B,self.gamma)
        self.bond0=p.c/p.q+p.A
        grid=np.linspace(0,12,3073)
        self.upper=grid[-1]
        self.eq_values=np.array([self.normalized_equity(x) for x in grid])
        self.risk_values=np.array([p.credit_loss(x)/self.bond0 for x in grid])
        # Equity has zero continuation slope at the wall. Credit generally does not.
        self.eq=CubicSpline(grid,self.eq_values,bc_type=((1,0.),"not-a-knot"))
        self.rk=CubicSpline(grid,self.risk_values)
        xx=np.random.default_rng(7642).uniform(0,self.upper,901)
        self.check={
            "B":self.B,"gamma":self.gamma,"K":self.K,
            "max_interpolation_abs_equity":float(np.max(np.abs(self.eq(xx)-[self.normalized_equity(x) for x in xx]))),
            "max_interpolation_abs_credit":float(np.max(np.abs(self.rk(xx)-[p.credit_loss(x)/self.bond0 for x in xx]))),
            "wall_equity":float(self.eq(0)),
            "wall_equity_right_derivative":float(self.eq(0,1)),
            "wall_credit_right_derivative":float(self.rk(0,1)),
            "wall_credit_left_derivative":-p.p.recovery*self.B/(p.p.maturity*self.bond0),
            "wall_normalized_put_derivative":-self.B/self.K
        }

    def normalized_equity(self,x):
        return self.prices.equity(float(x))/(self.B*np.exp(x))

    def response(self,m,kind):
        p=self.prices
        z=np.clip(m,0.,self.upper)
        c=self.eq(z)
        dc=self.eq(z,1)*(m>0)
        # Beyond the grid a C1 exponential continuation tends to E/V=1.
        # The check below compares it to independent exact price evaluations.
        far=np.maximum(m-self.upper,0.)
        a=self.eq_values[-1]-1.
        b=self.eq(self.upper,1)+a
        tail=np.exp(-far)
        c=np.where(m>self.upper,1.+(a+b*far)*tail,c)
        dc=np.where(m>self.upper,(b-a-b*far)*tail,dc)
        if kind=="finite_put":
            risk=self.puts.common_wall_put(m,self.B,self.gamma)/self.K
            drisk=np.where(m<=0.,-self.B/self.K*np.exp(np.minimum(m,0.)),
                           -self.gamma*risk)
        else:
            exercise=1.-p.p.recovery*self.B*np.exp(np.minimum(m,0.))/(p.p.maturity*self.bond0)
            risk=np.where(m<=0.,exercise,self.rk(z))
            drisk=np.where(m<=0.,exercise-1.,self.rk(z,1))
            risk=np.where(m>self.upper,0.,risk)
            drisk=np.where(m>self.upper,0.,drisk)
        return c-risk,dc-drisk


class PricedEncoder(Encoder):
    def __init__(self,kind,t,d,h,k,seed,quotes):
        super().__init__("boundary",t,d,h,k,seed)
        self.quotes=quotes
        self.kind=kind

    def features(self,x):
        p=self.p
        drives=x@p["w"]+p["b"]
        m=np.zeros((len(x),self.h))
        out=np.zeros_like(m)
        histories,factors=[],[]
        for drive in drives.swapaxes(0,1):
            m=drive+.5*m+out@p["recurrent"]
            out,derivative=self.quotes.response(m,self.kind)
            histories.append(out)
            factors.append(derivative)
        return np.stack(histories,1).reshape(len(x),-1),(x,histories,factors)


def main(directory,speech_data,reference,out):
    q=Quotes(directory)
    rng=np.random.default_rng(747)
    m=np.r_[-20.,-4.,-.1,-1.e-6,0.,1e-6,.2,3.,12.,16.,22.]
    xx=np.r_[np.linspace(12.,22.,21),rng.uniform(0,12,121)]
    p=q.prices
    for kind in ("finite_put","finite_credit"):
        _,grad=q.response(m,kind)
        eps=1e-6
        fd=(q.response(m+eps,kind)[0]-q.response(m-eps,kind)[0])/(2*eps)
        eligible=(np.abs(m)>1e-4)
        q.check[kind+"_fd_max_abs"]=float(np.max(np.abs(grad[eligible]-fd[eligible])))
        exact=[]
        for x in xx:
            risk=q.puts.common_wall_put(x,q.B,q.gamma)/q.K if kind=="finite_put" else p.credit_loss(x)/q.bond0
            exact.append(q.normalized_equity(x)-risk)
        q.check[kind+"_tail_and_grid_error"]=float(np.max(np.abs(q.response(xx,kind)[0]-exact)))
    assert q.check["finite_put_fd_max_abs"]<1e-6 and q.check["finite_credit_fd_max_abs"]<1e-6
    assert max(q.check[k+"_tail_and_grid_error"] for k in ["finite_put","finite_credit"])<1e-7
    refs=json.loads(reference.read_text())
    result={"pricing_sha256":q.hashes,"contract":vars(p.p),"pricing_checks":q.check,
            "runs":[],"reference_sha256":hashlib.sha256(reference.read_bytes()).hexdigest()}
    datasets={"digits":digits,"events":events,"speech":lambda seed:speech(seed,speech_data)}
    for row in refs["runs"]:
        task,seed=row["task"],row["seed"]
        (xp,yp),(xa,_),(xe,ye,_),val,test=calibrate(datasets[task](seed))
        t,d=xp.shape[1:];k=int(max(yp)+1)
        rr={"task":task,"seed":seed,"models":{}}
        for kind in ("finite_put","finite_credit"):
            net=PricedEncoder(kind,t,d,20,k,seed,q)
            start=bench_time()
            for _ in update(net,shuffled(xp,yp,refs["epochs"],seed+300),.003): pass
            seconds=bench_time()-start
            W=net.head()
            rowout={"train_s":seconds,"pre_test":evaluate(net,W,test),
                    "pre_val":evaluate(net,W,val),"parameters":net.count()}
            X,A=net.design(xe),net.design(xa)
            target=4.*(np.eye(k)[ye]-1./k)
            gram,rhs=normal_equations(X,target,A,A@W,W,.01)
            revised=W+cho_solve(cho_factor(gram),rhs)
            rowout["edit_test"]=evaluate(net,revised,test)
            rr["models"][kind]=rowout
        result["runs"].append(rr)
        tmp=out.with_suffix(".tmp")
        tmp.write_text(json.dumps(result,indent=2)+"\n")
        tmp.replace(out)
        print(task,seed,{k:v["pre_test"] for k,v in rr["models"].items()},flush=True)


if __name__=="__main__":
    arg=argparse.ArgumentParser()
    for k in ("pricing-dir","speech-data","reference","out"):arg.add_argument("--"+k,required=True,type=Path)
    a=arg.parse_args()
    main(a.pricing_dir,a.speech_data,a.reference,a.out)
