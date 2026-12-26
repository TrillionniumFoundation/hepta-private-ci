"""Independent evaluation of conditional stopping certificates."""
import multiprocessing as mp
import sys
from certificate import create, NAMES
from policy import (HERE, np, context, worlds, codec, OWN, Counter, sha256, json, time)
from experiment import E6
from assessment import likelihoods, cvar, hash_file, TOL

PIN="eb23fc59f1f4887a9751b0f4395db9886a930c156d431e084759e1adec8e627e"
SEED,BOOT=4928857291,4928857292


def bootstrap(row,refs,boot):
    means,calls,fees,prob,success,ids=row
    n=boot.shape[1]
    loss=np.r_[1+fees,-1+fees]
    vals,ix=np.unique(loss,return_inverse=True)
    dist=np.zeros((n,len(vals)))
    np.add.at(dist,(np.tile(ids,2),ix),np.r_[prob*(1-success),prob*success])
    assert np.max(abs(dist.sum(1)-1))<1.e-12
    def run(b):
        # Ascending losses. Integrate the upper 5% survival curve.
        tail=np.minimum(.05,np.cumsum(b@dist[:,::-1],axis=1))
        return b@(means-.01*calls)-5*(tail[:,-1]*vals[0]+tail[:,:-1]@np.diff(vals)[::-1])
    assert abs(run(np.full((1,n),1/n))[0]-refs["J"])<1.e-11
    return np.concatenate([run(b) for b in np.array_split(boot,16)])


def scoring(records,law,boot):
    n=len(records)
    ids,rows,weights,targets=[],[],[],[]
    for i,rec in enumerate(records):
        assert i==rec["idx"]
        values=likelihoods(law,rec["public"],rec["keys"])
        a=np.asarray(rec["rows"])
        ids.extend([i]*len(a))
        rows.extend(a[:,1:])
        prob=values[:,0]*a[:,0]
        assert abs(prob.sum()-1)<1.e-11
        weights.extend(prob/prob.sum())
        targets.extend(values[:,1])
    ids=np.array(ids)
    a=np.asarray(rows).reshape(len(ids),len(NAMES),3)
    m=np.array(weights)
    w=m/n
    target=np.array(targets)
    summary={}
    draws={}
    for j,key in enumerate(NAMES):
        count,fee,p=a[:,j].T
        assert min(p)>=0 and max(p)<=1
        success=target*p+(1-target)*(1-p)
        mean=np.bincount(ids,m*(2*success-1-fee),minlength=n)
        calls=np.bincount(ids,m*count,minlength=n)
        loss=np.r_[1+fee,-1+fee]
        expected=cvar(loss,np.r_[w*(1-success),w*success])
        metrics=dict(mean=float(mean.mean()),calls=float(calls.mean()),
            accuracy=float(w@success),fee=float(w@fee),CVaR95=expected,
            J=float(mean.mean()-.25*expected-.01*calls.mean()),submit=1.)
        if j==0:
            ref=metrics
            ref_mean=mean
            ref_calls=calls
        if key in ("e6","mix","positive","bias"):
            draws[key]=bootstrap((mean,calls,fee,m,success,ids),metrics,boot)
        delta={k:v-ref[k] for k,v in metrics.items()}
        assert np.all(calls<=ref_calls+TOL) and np.all(mean>=ref_mean-TOL)
        assert delta["CVaR95"]<=TOL and delta["J"]>=-TOL
        summary[key]=dict(metrics=metrics,delta=delta,
            worlds_mean_gain=int(np.sum(mean>ref_mean+TOL)),
            worlds_calls_drop=int(np.sum(calls<ref_calls-TOL)),
            early_stop_mass=float(w@(count<a[:,0,0])),
            beyond_positive_mass=float(w@(count<a[:,NAMES.index("positive"),0])),
            changed_label_mass=float(w@abs(p-a[:,0,2])),
            randomized_mass=float(w@((p>0)&(p<1))))
    for key,ref in (("mix","positive"),("bias","e6")):
        line=summary[key]
        line["contrast"]=ref
        line["contrast_J"]=line["metrics"]["J"]-summary[ref]["metrics"]["J"]
        line["paired_95_J"]=np.quantile(draws[key]-draws[ref],[.025,.975]).tolist()
    return summary


def run(smoke=False):
    pins={x:hash_file(HERE/x) for x in ("TRANSFER.md","policy.py","assessment.py",
                                        "certificate.py","transfer.py")}
    assert pins["TRANSFER.md"]==PIN
    t=time.monotonic()
    n=19 if smoke else 2048
    base=worlds.sample(8140111 if smoke else SEED,n,"act_transfer")
    with mp.get_context("fork").Pool(2) as pool:
        plans={key:pool.map(create,[(i,p,stress) for i,p in enumerate(base)])
               for key,stress in (("iid",False),("stress",True))}
    hashes={key:sha256(codec.canonical([r["sha"] for r in records])).hexdigest()
            for key,records in plans.items()}
    seal=sha256(codec.canonical([pins,hashes])).hexdigest()
    print("Sealed",seal,file=sys.stderr,flush=True)
    frozen=time.monotonic()
    independent=context.load_independent(codec.decode(E6)["nominal_raw"],31)
    boot=np.random.default_rng(BOOT).multinomial(n,np.full(n,1./n),size=32 if smoke else 1024)/n
    panels={}
    for key,records in plans.items():
        stats=Counter()
        witnesses={}
        for rec in records:
            stats.update(rec["stats"])
            for label,example in rec["witness"].items():
                witnesses.setdefault(label,example)
        stats["max_loss_gap"]=max(r["stats"]["max_loss_gap"] for r in records)
        panels[key]=dict(worlds=n,leaves=sum(len(rec["rows"]) for rec in records),
            counts=stats,first_witness=witnesses,
            learned=scoring(records,OWN,boot),
            independent=scoring(records,independent,boot))
    return dict(seal=seal,source_pins=pins,hashes=hashes,panels=panels,
                elapsed_s=dict(planning=round(frozen-t,3),evaluation=round(time.monotonic()-frozen,3)))


if __name__=="__main__":
    print(json.dumps(run("--smoke" in sys.argv),indent=1,allow_nan=False))
