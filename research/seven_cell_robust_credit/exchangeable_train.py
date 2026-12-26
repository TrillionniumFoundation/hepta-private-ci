"""Offline 3 x 2 x 2 London refits and 28-position integer regret certificates."""
from collections import Counter
from datetime import timedelta
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import sys

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

from coverage_index import sample
from london_index import from_time
from memory_dev import matrix
from meter_rules import fit
from meter_source import HERE,check,packed
from quarter_bare import mapped
from weekly_data import examples
from weekly_dev import score
from weekly_enrich import values
from weekly_frozen import encode
from weekly_swap import LOCK,UNIT,select

WEIGHT = "447532290560361cabdf6378c447063d80ead904202c6823c25e652a355800eb"
FITS = "1f0ac6a1bedd5c62a3a9de8c01dcf2997fd1472b3428a2b434767cb94ca36d6e"
LEVELS = ("original","weight","center","both")
PROFILES = ("G","H","flat")


def check_kernel(fn):
    n = 0
    for q,k in product(range(29),range(17)):
        check(fn(q,k)==1+k*min(q,28-q),"weight")
        n += 1
    maximum = 2**64-1
    rejected = [(29,0),(0,17),(maximum,0),(28,maximum),(maximum,maximum)]
    check(all(fn(*row)==maximum for row in rejected),"range")
    return [n,len(rejected)]


def verify(pred,bits,x,y,p,center):
    q = sum(bits)
    m = min(q,28-q)
    d = [abs(u-v) for u,v in zip(x,y,strict=True)]
    den = sum(d)+28*p
    top = sorted(d,reverse=True)[:q]
    gap = sum(top)-sum(v*b for v,b in zip(d,bits,strict=True))
    error = [UNIT*v-den*(1+int(center))*s for v,s in zip(d,pred,strict=True)]
    norm = 28*sum(e*e for e in error)-sum(error)**2
    check(gap>=0 and 28*(UNIT*gap)**2<=2*m*norm,"regret certificate")
    fee,hits = score(x,y,p,bits)
    best = (p*q+sum(d)-sum(top))*UNIT//den
    check(fee>=best and abs((fee-best)*den-gap*UNIT)<den,"quantization")
    return fee,hits


def prepare(folder,w,g,fn):
    first = from_time(w).date()
    a,b = [sample(folder,w,g,part) for part in "AB"]
    terms = {col:fit(rows) for col,rows in a.items()}
    data = matrix([(a,7),(b,42)],terms,first)
    targets = np.vstack([examples(bank,terms,first+timedelta(days=day))[1]
                         for bank,day in [(a,7),(b,42)]])
    weekly = []
    for block in (a,b):
        for col,rows in block.items():
            cut = terms[col]["shared"]["cut"]
            for j in range(0,len(rows),28):
                count = sum(x>cut for _,x,_ in rows[j:j+28])
                item = fn(count,1)
                check(item==1+min(count,28-count),"weekly weight")
                weekly.append(item)
    check(len(weekly)==259 and targets.shape==(7252,4),"fit shape")
    return terms,data,targets,np.repeat(np.array(weekly,dtype=float),28),Counter(weekly)


def views(names,matrices,blocks):
    start = 0
    rows = []
    for n in blocks:
        for i,name in enumerate(names):
            rows.append(matrices[name][start+n*i:start+n*(i+1)])
        start += 37*n
    return np.vstack(rows)


def run_group(folder,w,g,rank,weight,previous,source):
    terms,data,targets,weights,counts = prepare(folder,w,g,weight)
    choices = dict(G=[source["gepa"]]*37,H=source["chosen"],flat=["flat"]*37)
    trees = {}
    images = {}
    for profile in PROFILES:
        design = views(choices[profile],data,[112,84])
        check(design.shape==(7252,35),"rows")
        for method in LEVELS:
            center = method in ("center","both")
            weighted = method in ("weight","both")
            reg = ExtraTreesRegressor(n_estimators=48,max_features=0.75,min_samples_leaf=12,
                                      random_state=32150+g,n_jobs=1)
            reg.fit(design,targets[:,int(center)],sample_weight=weights if weighted else None)
            tag = profile+"_"+method
            image = sha256(encode(reg)).hexdigest()
            if method=="original":
                expected = source[profile] if profile!="flat" else previous["files"]["flat"]["sha256"]
                check(image==expected,"unmodified model")
            images[tag] = image
            trees[tag] = reg
    c = sample(folder,w,g,"C")
    features = matrix([(c,70)],terms,from_time(w).date())
    prediction = {}
    for profile in PROFILES:
        test = views(choices[profile],features,[140])
        for method in LEVELS:
            tag = profile+"_"+method
            prediction[tag] = values("extra_direct",trees[tag],test).tolist()
    rows = []
    for col,queries in c.items():
        p = terms[col]["p"]
        threshold = terms[col]["shared"]["cut"]
        for j in range(0,len(queries),28):
            block = queries[j:j+28]
            x = [v for _,v,_ in block]
            b = [int(v>threshold) for v in x]
            rows.append((x,[y for _,_,y in block],p,b))
    outputs = {}
    trace = sha256()
    for name,values_by_week in prediction.items():
        summary = Counter()
        for (x,y,p,base),pred in zip(rows,values_by_week,strict=True):
            bits,_ = select(rank,pred,[0]*28,base)
            check(sum(bits)==sum(base),"fixed reads")
            fee,hits = verify(pred,bits,x,y,p,name.endswith(("_center","_both")))
            summary.update(loss=fee,hits=hits,reads=sum(bits))
            trace.update(bytes(bits))
        outputs[name] = summary
    return dict(wave=w,group=g,results=outputs,images=sha256(packed(images)).hexdigest(),
                actions=trace.hexdigest(),weight_counts=sorted(counts.items()))


def run(folder,native,weekly):
    freeze = (HERE/"household_fits.json").read_bytes()
    check(sha256(freeze).hexdigest()==FITS,"households")
    prior = json.loads((HERE/"household_check.json").read_bytes())
    rows = []
    fds = []
    try:
        weight = mapped(native,WEIGHT,"exchangeable",fds)["exchangeable_weight"]
        rank = mapped(weekly,LOCK,"weekly",fds)["weekly_key"]
        tests = check_kernel(weight)
        for w in range(3):
            models = json.loads((HERE/f"coverage_fit{w}.json").read_bytes())
            old = json.loads((HERE/f"coverage_results{w}.json").read_bytes())
            for g,item in enumerate(json.loads(freeze)[str(w)]["records"]):
                record = run_group(folder,w,g,rank,weight,models["training"][g],item)
                for profile in PROFILES:
                    baseline = old["groups"][g][profile] if profile=="flat" else prior["waves"][w][profile][g]
                    check(record["results"][profile+"_original"]==baseline,"original score")
                rows.append(record)
    finally:
        while fds:
            os.close(fds.pop())
    check(len(rows)==30,"coverage")
    return dict(fits=FITS,groups=rows,refits=len(rows)*12,test=tests,weights=len(rows)*259,
                weeks=len(rows)*12*185,native_ranks=len(rows)*12*185*28)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
