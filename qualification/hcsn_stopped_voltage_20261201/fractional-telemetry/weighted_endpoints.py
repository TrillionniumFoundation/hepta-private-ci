"""Fit the expectation over random survivor-endpoint measurements."""
from dataclasses import fields
import argparse
import json
from pathlib import Path
import numpy as np
from stopped_voltage import FILES, Likelihood, Windows, coordinates, read, scoring

GRID=(0.,.001,.003,.01,.03,.1,1.)

def subset(w,indices):
    items={f.name:getattr(w,f.name)[indices] for f in fields(w)}
    items["weights"]=items["weights"]/items["weights"].sum()
    return Windows(**items)

class Weighted(Likelihood):
    def __init__(self,w,geo,fraction):
        super().__init__(w,geo,1.)
        self.times=Likelihood(w,geo,0.)
        self.fraction=fraction

    def objective(self,p):
        if self.fraction==0: return self.times.objective(p)
        full=super().objective(p)
        if self.fraction==1: return full
        timing=self.times.objective(p)
        return tuple((1-self.fraction)*a+self.fraction*b for a,b in zip(timing,full))

def compare(old,new,k):
    keys=sorted(old)
    d=np.array([new[i][k]-old[i][k] for i in keys])
    ci=np.quantile(np.random.default_rng(20261201).choice(d,(10000,len(d)),replace=True).mean(1),[.025,.975])
    return dict(mean=float(d.mean()),percentile_95=ci.tolist(),donors_lower=int((d<0).sum()),n=len(d))

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("data",type=Path)
    ap.add_argument("output",type=Path)
    args=ap.parse_args()
    data={k:read(args.data/n,s) for k,(n,s) in FILES.items()}
    w=data["train"]
    out={}
    for geom in ("flat","native_prices"):
        geo=coordinates(geom)
        folds={}
        for donor in np.unique(w.donor):
            learn=subset(w,w.donor!=donor)
            valid=subset(w,w.donor==donor)
            test=Likelihood(valid,geo,0.)
            scores={}
            for weight in GRID:
                par,_=Weighted(learn,geo,weight).fit()
                scores[weight]=test.objective(par)[0]
            folds[donor]=scores
        cv={weight:float(np.mean([row[weight] for row in folds.values()])) for weight in GRID}
        chosen=max(p for p,v in cv.items() if v<=min(cv.values())+.01)
        held={}
        for p in sorted({0.,chosen,1.}):
            par,fit=Weighted(w,geo,p).fit()
            held[p]={key:scoring(x,geo,par) for key,x in data.items() if key!="train"}
        diffs={key:{'timing':compare(held[0.][key]['donors'],held[chosen][key]['donors'],1),
                    'joint':compare(held[0.][key]['donors'],held[chosen][key]['donors'],0)} for key in ("fifth","sixth")}
        out[geom]=dict(folds=folds,cv=cv,selected=chosen,held=held,paired_difference_vs_time_only=diffs)
        print(geom,cv,chosen,[(k,h['time_nll'],h['joint_nll'],h['expected']) for k,h in held[chosen].items()],flush=True)
    args.output.write_text(json.dumps(out,allow_nan=False,indent=2)+'\n')
if __name__=="__main__":
    main()
