"""Matched cost wall translation fitting with measured stratified gradient and direct root."""
import argparse,json,sys
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile
import numpy as np
from scipy.optimize import brentq
from scipy.special import expit
from study import cdf_grad,sha256

def run(source,archive,out):
    sys.path.insert(0,str(source.resolve()));from compare import load_rows
    if sha256(archive.read_bytes()).hexdigest()!='3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d':raise ValueError('archive')
    with ZipFile(archive) as z:
        original=load_rows(z,'Train_Arabic_Digit.txt',6600);held=load_rows(z,'Test_Arabic_Digit.txt',2200)
    mu=original[:,:,0].mean();sd=original[:,:,0].std()
    x=.01+.55*expit((original[:,7,0]-mu)/sd);h=.01+.55*expit((held[:,7,0]-mu)/sd)
    t0=perf_counter();sort=np.sort(x);index_sec=perf_counter()-t0
    report={}
    for width in (.1,.01,.001):
        for goal in (.2,.5,.8):
            key=f'{width}-{goal}';keyrows=[]
            t0=perf_counter();oracle=brentq(lambda s:cdf_grad(x-s,.25,1,width)[0].mean()-goal,-.249,.33,xtol=1e-12)
            direct_s=perf_counter()-t0
            for mode in ('uniform','stratified'):
                for seed in range(31):
                    rng_rate=np.random.default_rng(49381+seed);rng_grad=np.random.default_rng(88733+seed)
                    s=0.;fit= index_sec if mode=='stratified' else 0.
                    for n in range(1,97):
                        t0=perf_counter(); r=cdf_grad(x[rng_rate.integers(len(x),size=16)]-s,.25,1,width)[0].mean()
                        if mode=='uniform':
                            sample=x[rng_grad.integers(len(x),size=16)];weights=np.ones(16)
                        else:
                            center=.25+s; lo=np.searchsorted(sort,center-3*width);hi=np.searchsorted(sort,center+3*width,side='right')
                            if hi>lo:
                                # Exactly eight uniform and eight conditional samples; deterministic balance weights.
                                sample=np.r_[sort[rng_grad.integers(len(x),size=8)],sort[rng_grad.integers(lo,hi,size=8)]]
                                weights=1/(.5+.5*(abs(sample-center)<=3*width)*(len(x)/(hi-lo)))
                            else:
                                sample=sort[rng_grad.integers(len(x),size=16)];weights=np.ones(16)
                        g=(weights*cdf_grad(sample-s,.25,1,width)[1]).mean()
                        s=float(np.clip(s-.035/(1+n/32)*(r-goal)*g,-.249,.33))
                        fit+=perf_counter()-t0
                        if n in (24,96):
                            keyrows.append(dict(mode=mode,seed=seed,steps=n,s=s,s_error=abs(s-oracle),
                                source_rate=float(cdf_grad(x-s,.25,1,width)[0].mean()),
                                held_rate=float(cdf_grad(h-s,.25,1,width)[0].mean()),fit_seconds=fit))
            report[key]=dict(oracle_s=oracle,oracle_held=float(cdf_grad(h-oracle,.25,1,width)[0].mean()),
                             oracle_seconds=direct_s,rows=keyrows)
    (out/'wall-training.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('archive',type=Path);p.add_argument('out',type=Path);a=p.parse_args();run(a.source,a.archive,a.out)
