"""Closed moments and direct path simulation with frozen physical lexical preactivations."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from . import alias_field as a, joint_clock as c, scale_replay as r

HERE=a.HERE
N=131072
CLOCK=(.4,1.3,2.7,.6,1.9,.75,3.1,1.1)


def digest(s):
    return sha256(s).hexdigest()


def lock():
    top=HERE/"JOINT_FROZEN.sha256"
    for name in [top,HERE/"ALIAS_FROZEN.sha256"]:
        for row in name.read_text().splitlines():
            h,f=row.split()
            r.require(digest((HERE/f).read_bytes())==h,"source "+f)
    return digest(top.read_bytes())


def inputs(root):
    d=json.loads((HERE/"alias_results.json").read_bytes())["training"][-1]
    f=a.Field(root)
    rec=f.install(d["weights"]["row_ids"])
    r.require(rec["full_sha256"]==d["exchange"]["full_sha256"],"wrong physical version")
    x=f.inputs[0].astype(float)@f.P.T
    pre=f.w[a.DRIVE][a.SRC].astype(float)@(x/np.sqrt(np.mean(x**2)+f.cfg.rms_eps))
    count=d["names"]
    reject=np.flatnonzero(~f.hits[0,:count])
    near=int(reject[np.argmax(f.values[0,reject])])
    far=int(reject[np.argmin(f.values[0,reject])])
    r.require(np.max(abs(f.values[0]-a.response(pre[None])[0]))<1.e-13,"wrong coupling source")
    u,v,w=map(float,pre[[0,near,far]])
    plans={"one":[(u,v)],"repeat":[(u,v)]*8,"reverse":[(v,u)]*4+[(u,v)]*4,
           "interfere":[(w,u),(u,w),(v,v),(w,w),(u,w),(v,u),(v,u),(u,v)]}
    return dict(parent=rec["full_sha256"],indices=[0,near,far],drives=[u,v,w]),{
        k:[(row,.525,CLOCK[i]) for i,row in enumerate(seq)] for k,seq in plans.items()}


def pair_stats(b,expected):
    x=b[:,0]-b[:,1]
    order={}
    for size in [1,4,16,64]:
        values=x.reshape(-1,size).mean(1)
        order[size]=dict(count=len(values),positive=int((values>0).sum()),
                         zero=int((values==0).sum()),variance=float(values.var()))
    err=float(x.mean()-expected["mean"])
    se=float(np.sqrt(expected["variance"]/len(x)))
    return dict(mean_delta=err,mean_se=se,z=err/se,
                variance_error=float(x.var()-expected["variance"]),order=order)


def experiment(seq,seed):
    x=np.array([v[0] for v in seq])[None]
    ref=r.flow(x,np.zeros_like(x))[0,-1]
    result={}
    for i,kind in enumerate(c.KINDS):
        v,writes=c.flow(seq,kind)
        transformed,_=c.flow(seq,kind,clock="augmented")
        wrong,_=c.flow(seq,kind,clock="wrong")
        mean,C=c.mean_cov(v)
        d=c.statistic(v)
        population,counts=c.simulated(seq,kind,N,seed+i)
        result[kind]=dict(shared_rates=writes,difference=d,average=c.statistic(v,(.5,.5)),
                covariance=C.tolist(), mean=mean.tolist(),mean_error=float(max(abs(mean-ref))),
                clock_error=float(max(abs(v-transformed))),
                wrong_clock_mean_error=float(max(abs(c.mean_cov(wrong)[0]-ref))),
                draws=N,seed=seed+i,events=counts,
                monte_carlo=pair_stats(population,d),sha256=digest(population.astype("<f8")))
    return result


def run(root):
    frozen=lock()
    pin,plans=inputs(root)
    results={name:experiment(seq,2291801+j*100) for j,(name,seq) in enumerate(plans.items())}
    gates=[]
    for name,res in results.items():
        var=lambda k,out:res[k][out]["variance"]
        lowest=lambda k,out:all(var(k,out)<=var(t,out)+1e-13 for t in res)
        highest=lambda k,out:all(var(k,out)>=var(t,out)-1e-13 for t in res)
        gates.append(dict(name=name,mean=all(v["mean_error"]<1e-12 for v in res.values()),
                clock=all(v["clock_error"]<1e-12 for v in res.values()),
                wrong_clock=any(v["wrong_clock_mean_error"]>1e-5 for v in res.values()),
                differences=lowest("together","difference") and highest("opposite","difference"),
                averages=lowest("opposite","average") and highest("together","average"),
                simulated=all(abs(v["monte_carlo"]["z"])<=5 for v in res.values())))
    r.require(lock()==frozen,"changed program")
    return dict(freeze=frozen,input=pin,plans=plans,gates=gates,results=results,
                total_independent_population_draws=N*len(plans)*len(c.KINDS),
                physical_model_modified=False,device_actions=0)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("weights",type=Path)
    print(json.dumps(run(p.parse_args().weights),indent=2,sort_keys=True,allow_nan=False))
