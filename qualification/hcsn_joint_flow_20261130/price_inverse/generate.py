"""Generate observed first-hit counts and measured log put quotes. No hidden matrix is exported."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from kernel import X,SIZES,WIDTHS,PROTOCOL
from native import load

HERE=Path(__file__).resolve().parent


def generate(sources,out):
    assert hashlib.sha256((HERE/"PROTOCOL.md").read_bytes()).hexdigest()==PROTOCOL
    pricing,put=load(sources)
    contract=pricing.Contract()
    p=pricing.Prices(contract)
    a=p.mu/p.var
    v=p.var*contract.maturity
    drift=a*v
    curves={}
    for x2 in (.50,.12):
        loc=np.array([.10,x2])
        curves[str(x2)]=np.log(put.common_wall_put(loc,p.boundary,p.gamma))
    all_rows=[]
    cdf_checks=[]
    for rep in range(96):
        rng=np.random.default_rng(np.random.SeedSequence([20261130,714,rep]))
        paths=[]
        for x in X:
            # A path hits with probability exp(-2 a x) for outward drift. Conditional
            # duration has the same law as the always-hitting process with inward drift.
            u=rng.random(max(SIZES))
            if drift:
                sample=rng.wald(x/abs(drift),x*x/v,size=max(SIZES))
            else:
                sample=(x/(np.sqrt(v)*rng.standard_normal(max(SIZES))))**2
            sample[u>np.exp(-2*max(a,0)*x)]=np.inf
            paths.append(sample)
            cdf_checks.append(float(np.mean(sample<=1))-p.hit(float(x)))
        errors=.01*rng.normal(size=2)
        quote={key:(y+errors).tolist() for key,y in curves.items()}
        for n in SIZES:
            for width in WIDTHS:
                counts=[]
                for durations in paths:
                    before=int(np.count_nonzero(durations[:n] < 1-width/2))
                    center=int(np.count_nonzero(durations[:n] <= 1+width/2))-before
                    counts.append([before,center,n-before-center])
                all_rows.append({"replicate":rep,"n":n,"width":width,"counts":counts,"measured_log_quotes":quote})
    bundle={"seed_root":[20261130,714],"starts":X.tolist(),"quote_x1":.10,"quote_x2s":[.50,.12],
            "categories":["before","center","right_censored_at_end"],
            "records":all_rows}
    out.write_text(json.dumps(bundle,separators=(",",":"))+"\n")
    print("replicate x start median abs empirical vs native probability:",np.median(np.abs(cdf_checks)))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("native",type=Path)
    p.add_argument("--out",type=Path,default=HERE/"measurements.json")
    args=p.parse_args()
    generate(args.native,args.out)
