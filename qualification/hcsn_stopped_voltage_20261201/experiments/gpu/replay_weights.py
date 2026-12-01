"""CPU float64 replay of every fitted GPU time-distribution weight matrix."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.special import log_ndtr


def heldout(seed,repeats):
    test_seed = np.random.SeedSequence([seed,repeats]).spawn(3)[1]
    rng = np.random.default_rng(test_seed)
    z = rng.uniform(-1,1,size=(512,5))
    x = np.column_stack((np.ones(len(z)),z,z[:,1]*z[:,2],z[:,0]*z[:,4]))
    log_u=x @ np.array([-.10,.34,-.25,.17,.05,-.12,.14,.11])
    log_v=x @ np.array([-.30,-.2,.29,-.11,.13,.22,-.09,.06])
    u,v=np.exp(log_u)[:,None],np.exp(log_v)[:,None]
    event=rng.wald(u/v,u**2,size=(512,96))
    censor=rng.exponential(1/0.6,size=event.shape)
    return x,np.minimum(event,censor),event<=censor


def replay(result):
    checks=[]
    for row in result["rows"]:
        x,t,event = heldout(row["seed"],row["repeats"])
        w=np.asarray(row["weights"])
        if row["method"]=="bp_weibull":
            lograte=(x @ w[:-1])[:,None]
            shape=np.exp(w[-1])
            ls=-np.exp(lograte+shape*np.log(t))
            lf=lograte+w[-1]+(shape-1)*np.log(t)+ls
        else:
            u,v=np.exp(x @ w).T
            un,vn=u[:,None],v[:,None]
            log_hi=log_ndtr((un-vn*t)/np.sqrt(t))
            log_lo=2*un*vn+log_ndtr(-(un+vn*t)/np.sqrt(t))
            ls=log_hi+np.log(-np.expm1(np.minimum(log_lo-log_hi,-1e-15)))
            lf=np.log(un)-.5*np.log(2*np.pi)-1.5*np.log(t)-(un-vn*t)**2/(2*t)
        score=float(-np.where(event,lf,ls).mean())
        checks.append(dict(seed=row["seed"],repeats=row["repeats"],method=row["method"],
                           score=score,abs_difference=abs(score-row["heldout_nll"])))
    return dict(rows=checks,max_abs_diff=max(r["abs_difference"] for r in checks))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parsed=parser.parse_args()
    checked=replay(json.loads(parsed.source.read_text()))
    print(json.dumps({"count":len(checked["rows"]),"max_abs_diff":checked["max_abs_diff"]}))
    assert checked["max_abs_diff"] < 1e-10
    parsed.source.with_name("replay.json").write_text(json.dumps(checked,indent=2)+"\n")
