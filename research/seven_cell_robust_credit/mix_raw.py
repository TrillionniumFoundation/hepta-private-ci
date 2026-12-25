"""Hold all actions fixed. Rescore them against uncapped decimal outcomes."""
from collections import Counter
import csv
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from coupled_int import DELAYS,Q,exact
from mix_credit import MODES, decode, quantize, series, exact as refresh
from mix_study import source, raw, contrast
from replay import digest, read, same


def obs(path,a):
    with path.open() as inp:
        rows=list(csv.reader(inp))
    v=[F(row[-1]) for row in rows[1:]]
    low,high=min(v[:a]),max(v[:a])
    return [(y-low)/(high-low) for y in v]


def replay(seq,item,chosen,meta,truth):
    b=meta["b"]
    predictions=raw(seq,b,item,exact)
    seg=seq[b:]
    actual=Counter()
    capped=Counter()
    for j,d in enumerate(DELAYS):
        forecast=predictions[j]
        results={}
        for method,(r,slot,keep) in chosen.items():
            if not keep:
                values=seg[:-d]
            elif method=="static":
                k=slot-len(MODES)
                values=[decode(quantize(row[k]-u,r),u,r)
                        for u,row in zip(seg[:-d],forecast[:-d],strict=True)]
            else:
                *_,streams=series(seg,forecast,d,r,refresh)
                values=[a[slot] for a in streams]
            results[method]=values
        for key,k in (("initial_program","0"),("grid","3")):
            slot=item["chosen"][k]+1
            results[key]=[p[slot] for p in forecast[:-d]]
        results["capped_parent"]=[min(4*Q,max(-4*Q,t)) for t in results["initial_program"]]
        results["hold"]=seg[:-d]
        for key,stream in results.items():
            actual[key]+=sum((F(x,Q)-y)**2 for x,y in zip(stream,truth[b+d:],strict=True))/(4*len(stream))
            capped[key]+=F(sum((x-y)**2 for x,y in zip(stream,seg[d:],strict=True)),4*Q*Q*len(stream))
    return actual,capped


def main(root,path):
    same(digest(path),read("mix_lock.json")["jobs"],"frozen")
    origin=read("mix_scores.json")["details"]
    report={}
    scores=[[],[]]
    clean=[[],[]]
    for name,rows in json.loads(path.read_bytes()).items():
        seq,meta=source(root,name)
        values=obs(root/(name+".csv"),meta["a"])
        b=meta["b"]
        count=sum(abs(y)>4 for y in values[b:])
        sample=[]
        for i,(item,choice) in enumerate(rows):
            actual,reference=replay(seq,item,choice,meta,values)
            for key,loss in origin[name][i]["loss"].items():
                same(float(reference[key]),loss,key)
            sample.append({k:float(v) for k,v in actual.items()})
            scores[i].append(actual)
            if not count:
                clean[i].append(actual)
        report[name]=dict(rows=len(values)-b,clipped=count,
                          by_delay=[sum(abs(y)>4 for y in values[b+h:]) for h in DELAYS],losses=sample)
    def tab(sets):
        # Six-source subset is descriptive. Do not re-use the eight-source pass rule.
        return [{k:{a:z for a,z in v.items() if a!="passed"} for k,v in contrast(x).items()} for x in sets]
    return dict(per_source=report,full=tab(scores),uncensored_only=tab(clean),unchanged_actions=True)


if __name__=="__main__":
    print(json.dumps(main(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
