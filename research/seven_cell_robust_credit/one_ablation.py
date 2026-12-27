"""Recompute observed sizes on full world mixtures. Descriptive, no second population test."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
import gzip
from hashlib import sha256
import json
import multiprocessing
from pathlib import Path
import sys

from fresh_compare import Aggregate,Compare,LABELS,GRID,decode,metrics
from fresh_splice import COHORTS,LAWS,pin,wire
from one_eighth import BATCH,SIZES

ORDER = ('unmixed','interval')
from scale_audit import check


def process(args):
    folder,i = args
    groups = {(j,law):(Aggregate(),Aggregate(),Compare()) for j in COHORTS for law in LAWS}
    raw = gzip.decompress((folder/f"joint{i:04d}.gz").read_bytes())
    signatures = []
    events = Counter()
    for pos,sample in enumerate(json.loads(raw)):
        for j,item in zip(COHORTS,sample,strict=True):
            check(item["split"]==j and item["index"]==BATCH*i+pos)
            signatures.append(item["signature"])
            for law in LAWS:
                arm = item["laws"][law]
                p,c = (decode(arm[key]) for key in ORDER)
                old,new,cmp = groups[j,law]
                old.add(p)
                new.add(c)
                cmp.add(c,p,metrics(*c,F(1)),metrics(*p,F(1)),arm["interval"]==arm["unmixed"])
                check(c[1]==p[1])
                direction = 0
                for x in sorted(p[0].keys()|c[0].keys()):
                    direction += c[0][x]-p[0][x]
                    if direction>0:
                        events[j+"/"+law+"/worse_CDF_somewhere"] += 1
                        break
                events[j+"/"+law+"/different"] += int(c!=p)
    check(len(signatures)==2*BATCH)
    return i,pin(raw),groups,signatures,events


def collect(root,n):
    tasks = [(root,i) for i in range(n//BATCH)]
    result = {(j,law):(Aggregate(),Aggregate(),Compare()) for j in (*COHORTS,"pooled") for law in LAWS}
    events = Counter()
    signatures = set()
    digest = sha256()
    check(n in SIZES)
    prefix = json.loads((root/f"prefix{n}").read_bytes())
    with ProcessPoolExecutor(max_workers=4,mp_context=multiprocessing.get_context("spawn")) as pool:
        for i,sha,groups,keys,freq in pool.map(process,tasks):
            digest.update(wire([i,sha]))
            signatures.update(keys)
            events.update(freq)
            for (split,law),(old,new,cmp) in groups.items():
                for j in (split,"pooled"):
                    ref,cand,score = result[j,law]
                    for target,src in ((ref,old),(cand,new)):
                        target.n += src.n
                        target.r.update(src.r)
                        target.c.update(src.c)
                    score.n += cmp.n
                    score.damage += cmp.damage
                    score.rows.update(cmp.rows)
            if i%32==31:
                print("processed",(i+1)*BATCH,file=sys.stderr,flush=True)
    check(prefix["pairs"]==n and prefix["passed"])
    logged = json.loads(Path(__file__).with_name("one_summary.json").read_bytes())
    check(digest.hexdigest()==logged["raw_digest"] and n==logged["pairs"])
    summary = {}
    for (j,law),(old,new,cmp) in result.items():
        check(old.n==new.n==cmp.n==n*(1+int(j=="pooled")))
        before,after = old.bounds(),new.bounds()
        out = cmp.report(after,before,False)
        def display(pair):
            return [[int(s*(s*t*10**15//1)) for t in row] for row,s in zip(pair,(1,-1),strict=True)]
        check(display(after)==logged["groups"][j+"/"+law]["child"])
        summary[j+"/"+law] = dict(**out,parent=display(before),child=display(after))
    return dict(arms=ORDER,pairs=n,groups=summary,coverage=events,grid=GRID,signatures=len(signatures),
                raw_digest=digest.hexdigest(),delta_labels=list(LABELS),
                arm_labels=["mean","negative_risk","negative_calls","J"])


if __name__=="__main__":
    print(json.dumps(collect(Path(sys.argv[1]),int(sys.argv[2])),indent=2,sort_keys=True))
