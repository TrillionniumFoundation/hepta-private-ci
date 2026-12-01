"""Replay every primary learned function with scipy.stats.invgauss likelihoods."""
import json
from pathlib import Path
import numpy as np
from scipy.stats import invgauss
from hidden_terminal import generate


def main():
    base=Path(__file__).parent
    recorded=json.loads((base/"results.json").read_text())
    checks=[]
    for row in recorded["rows"]:
        _,held,_=generate(row["seed"],row["repeats"])
        for name,fit in row["methods"].items():
            k=np.array(fit["knots"])
            x=held.x
            activation=np.maximum(0,x[:,None]-k[None,:])
            H=np.column_stack((1+np.zeros_like(x),x,activation))
            u,v=np.exp(H @ np.asarray(fit["output_weights"])).T[:,:,None]
            param=1/(u*v)
            scale=u*u
            logpdf=invgauss.logpdf(held.t,param,scale=scale)
            logsf=invgauss.logsf(held.t,param,scale=scale)
            nll=float(-np.where(held.seen,logpdf,logsf).mean())
            checks.append(dict(seed=row["seed"],repeats=row["repeats"],method=name,nll=nll,
                               absolute_difference=abs(nll-fit["test_nll"])))
    report=dict(fits=len(checks),max_abs_diff=max(q["absolute_difference"] for q in checks),checks=checks)
    assert report["max_abs_diff"]<1e-10
    (base/"independent_replay.json").write_text(json.dumps(report,indent=2)+"\n")
    print(report["fits"],report["max_abs_diff"])


if __name__=="__main__":
    main()
