"""Confirmation on precommitted fresh, paired public worlds."""
import multiprocessing as mp
import sys
from sparse_action import create,NAMES,SIZES
from policy import HERE, np, context, worlds, codec, OWN, Counter, sha256, json, time
from experiment import E6
from assessment import likelihoods, cvar, hash_file,TOL
from transfer import bootstrap

PIN="71b90346706f6181b9f2379932b837656cad4f40f12369cc9b918240c645f3e8"
SEED,BOOT=4928857301,4928857302


def scoring(records,law,boot):
    n=len(records)
    ids,rows,weights,targets=[],[],[],[]
    for i,rec in enumerate(records):
        assert i==rec["i"]
        values=likelihoods(law,rec["public"],rec["keys"])
        a=np.asarray(rec["rows"])
        ids.extend([i]*len(a))
        rows.extend(a[:,1:])
        prob=values[:,0]*a[:,0]
        assert abs(prob.sum()-1)<1.e-11
        weights.extend(prob/prob.sum())
        targets.extend(values[:,1])
    ids=np.array(ids)
    a=np.asarray(rows).reshape(len(ids),len(NAMES),4)
    m=np.array(weights)
    w=m/n
    target=np.array(targets)
    summary={}
    draws={}
    mix=a[:,NAMES.index("mix"),:]
    for k in SIZES:
        assert np.all(a[:,NAMES.index(f"direct_{k}"),0]>=mix[:,0])
    for j,key in enumerate(NAMES):
        count,fee,p,budget=a[:,j].T
        assert min(p)>=0 and max(p)<=1 and max(count-a[:,0,0])<=0
        if "_" in key:
            assert max(budget)<=int(key[-1])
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
        if key in ("e6","mix","direct_2"):
            draws[key]=bootstrap((mean,calls,fee,m,success,ids),metrics,boot)
        delta={k:v-ref[k] for k,v in metrics.items()}
        assert np.all(calls<=ref_calls+TOL) and np.all(mean>=ref_mean-TOL)
        assert delta["CVaR95"]<=TOL and delta["J"]>=-TOL
        mismatch=(p!=mix[:,2])|(count!=mix[:,0])|(fee!=mix[:,1])
        summary[key]=dict(metrics=metrics,delta=delta,
            worlds_mean_gain=int(np.sum(mean>ref_mean+TOL)),
            worlds_calls_drop=int(np.sum(calls<ref_calls-TOL)),
            early_stop_mass=float(w@(count<a[:,0,0])),
            unmatched_leaves=int(np.sum(mismatch)),unmatched_mass=float(w@mismatch),
            randomized_mass=float(w@((p>0)&(p<1))),
            worst_words=int(max(budget)),expected_upper_words=float(w@budget))
    summary["direct_2"]["contrasts"]={k:dict(delta_J=summary["direct_2"]["metrics"]["J"]-
              summary[k]["metrics"]["J"],paired_95_J=np.quantile(draws["direct_2"]-draws[k],
              [.025,.975]).tolist()) for k in ("mix","e6")}
    return summary


def run(smoke=False):
    pins={f:hash_file(HERE/f) for f in ("SPARSE.md","policy.py","assessment.py","certificate.py",
                                        "transfer.py","sparse_action.py","sparse_testset.py")}
    assert pins["SPARSE.md"]==PIN
    t=time.monotonic()
    n=37 if smoke else 2048
    base=worlds.sample(80838095 if smoke else SEED,n,"act_sparse")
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
        for rec in records:
            stats.update(rec["stats"])
        stats["largest_cost_gap"]=max(r["stats"]["largest_cost_gap"] for r in records)
        panels[key]=dict(worlds=n,leaves=sum(len(rec["rows"]) for rec in records),
            counts=stats,learned=scoring(records,OWN,boot),
            independent=scoring(records,independent,boot))
    return dict(seal=seal,source_pins=pins,hashes=hashes,panels=panels,
                elapsed_s=dict(planning=round(frozen-t,3),evaluation=round(time.monotonic()-frozen,3)))


if __name__=="__main__":
    print(json.dumps(run("--smoke" in sys.argv),indent=1,allow_nan=False))
