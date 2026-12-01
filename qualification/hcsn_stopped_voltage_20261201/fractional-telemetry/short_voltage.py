"""Read additional waveform samples and score the conditional one-step survivor integral."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np
from scipy.special import expit
import midpoints
from path_law import RAT
from rolling_scores import map_inverse,log_odds
from stopped_voltage import FILES,coordinates,read
STEPS=(.25,.5,1.,2.)
START=10.
AGES=(START,)+tuple(START+h for h in STEPS)

def extract(data,output):
    midpoints.AGES=AGES
    sys.argv=[sys.argv[0],str(data),str(output)]
    midpoints.main()

def summarize(values):
    low=(values<.05).mean()
    high=(values>.95).mean()
    return [float(low),float(high),float(1-low-high),float(values.mean()),float(((values-.5)**2).mean())]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("data",type=Path)
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    path=args.data/"short-voltage.json"
    extract(args.data,path)
    mid=json.loads(path.read_text())
    fits=json.loads(Path(__file__).with_name("results.json").read_text())
    output={}
    for geom in ("flat","native_prices"):
        trans,_=coordinates(geom);out={}
        b,e=(np.array(fits[geom]["fits"][r]["parameters"]) for r in ("0.0","1.0"))
        for name,(fn,sha) in {"sixth":FILES["sixth"],"rat":RAT}.items():
            w=read(args.data/fn,sha)
            vals=np.array([line for d in sorted(mid[name]) for line in mid[name][d]["mid"]],dtype=float)
            mu=w.design@b[1:];me=w.design@e[1:]
            origin=trans(w.x)
            ds={}
            for j,h in enumerate(STEPS,1):
                alive=w.t>START+h
                z=trans(vals[alive,0]);y=trans(vals[alive,j])
                mb=mu[alive];mue=me[alive];a=b[0]*origin[alive];ae=e[0]*origin[alive]
                zstar,err=map_inverse(a,mb,ae,mue,START,e[0]*z)
                ystar,err2=map_inverse(a,mb,ae,mue,START+h,e[0]*y)
                pit=expit(log_odds(zstar,mb,h,ystar))
                by={}; donors=w.donor[alive]
                for donor in np.unique(donors):
                    by[donor]=summarize(pit[donors==donor])
                arr=np.array(list(by.values()));rng=np.random.default_rng(20261201)
                bands=np.quantile(arr[rng.integers(0,len(arr),(10000,len(arr)))].mean(1),[.025,.975],axis=0)
                ds[h]=dict(alive_at_start=int((w.t>START).sum()),alive_at_end=int(alive.sum()),
                    deaths=int(((w.t>START)&(w.t<=START+h)&w.hit).sum()),mean=arr.mean(0).tolist(),donor_ci=bands.tolist(),
                    columns=["lower_5pct","upper_5pct","central_90pct","pit_mean","pit_sq_dev_from_half"],donors=by,
                    max_inverse_logodds_error=max(err,err2))
                print(geom,name,h,ds[h]["alive_at_end"],ds[h]["deaths"],ds[h]["mean"],flush=True)
            out[name]=ds
        output[geom]=out
    args.out.write_text(json.dumps(output,indent=2,allow_nan=False)+"\n")
if __name__=="__main__":
    main()
