from dataclasses import replace
from hashlib import sha256
import argparse
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
from threadpoolctl import threadpool_limits

from dual import load,Equity,matrix


def main():
    ap=argparse.ArgumentParser();ap.add_argument("convex",type=Path);ap.add_argument("archive",type=Path)
    ap.add_argument("pricing",type=Path);ap.add_argument("put",type=Path)
    a=ap.parse_args();sys.path.insert(0,str(a.convex.resolve()));from compare import metrics,load_rows
    pricing=load(a.pricing);put=load(a.put).common_wall_put;curve=Equity(pricing,put)
    y=np.repeat(np.arange(10),220)
    with ZipFile(a.archive) as src:raw=load_rows(src,"Test_Arabic_Digit.txt",2200)
    rng=np.random.default_rng(426);errors=[]
    for s,x in zip(rng.uniform(.75,1.25,128),rng.uniform(.01,.56,128)):
        p=pricing.Contract();model=pricing.Prices(replace(p,coupon=p.coupon*s,principal=p.principal*s))
        err=[model.boundary-s*curve.ref.boundary,model.equity(x)-s*curve.equity(x),
             put(x,model.boundary,model.gamma)-s*put(x,curve.ref.boundary,curve.ref.gamma)]
        errors.append(list(map(float,err)))
    shape={};summaries={}
    with threadpool_limits(limits=1):
        for jf in sorted(Path('results').glob('*.json')):
            j=json.loads(jf.read_text());wp=jf.with_suffix('.npz')
            if sha256(wp.read_bytes()).hexdigest()!=j['weight_hash'] or sha256(Path(__file__).with_name("dual.py").read_bytes()).hexdigest()!=j['source_hash']:raise ValueError(jf)
            with np.load(wp) as w:
                x=matrix(raw,w['mean'],w['sd'],j['kind'],curve)
                for name in ("direct","finite"):
                    logits=x@w[name+'_w']+w[name+'_b'];scale=float(w[name+'_scale']);res=metrics(logits,y,scale)
                    if res['prediction_digest']!=j['results'][name]['held']['prediction_digest']:raise ValueError(name)
                pred=w['finite_held_predictions'];e=w['finite_held_true_log_probability']
                shape[j['kind']]=(pred==y,-e)
            summaries[j['kind']]=dict(direct=j['results']['direct']['held'],finite=j['results']['finite']['held'],
                    budget=j['results']['finite']['selection']['t'],feature_s=j['source_feature_s'],total_s=j['finite_total_s'])
    pairs=[]
    for name,control in [('cdf3_prices','cdf5'),('cdf3_prices','cdf3_zero'),('cdf3_prices','cdf3_power'),
                         ('cdf3_prices','chebyshev5'),('scaled_prices','scaled_raw'),('scaled_prices','scaled_poly'),
                         ('scaled_prices','scaled_wall_put'),('scaled_prices','cdf3_prices')]:
        aa,ea=shape[name];bb,eb=shape[control]
        pairs.append(dict(candidate=name,control=control,candidate_only_correct=int(sum(aa&~bb)),control_only_correct=int(sum(bb&~aa)),
                          mean_paired_ce_difference=float((ea-eb).mean())))
    report=dict(scaled_comparison_count=128,max_abs_scaled_boundary_equity_put=np.max(np.abs(errors),axis=0).tolist(),
                replayed=2*len(summaries),results=summaries,paired=pairs)
    Path('verification.json').write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":main()
