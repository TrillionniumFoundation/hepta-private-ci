"""All-context credit on completed tasks. Pure replay diagnostics, no C selection."""
from fractions import Fraction as F
import json
from math import comb
from pathlib import Path
import sys

from offspring_rules import load_table
from offspring_core import INPUTS
from replay import read,same

UNSEEN=(2,3,6,7)


def effects(loss):
    if len(loss)!=256:
        raise ValueError("complete control table required")
    result=[]
    attribution=[]
    for bit in range(8):
        where=1<<bit
        sub=[(j,loss[j+where]-loss[j]) for j in range(256) if j&where==0]
        marginal=sum(effect*F(1,8*comb(7,j.bit_count())) for j,effect in sub)
        attribution.append(marginal)
        result.append(dict(single=str(sub[0][1]),shapley=str(marginal),uniform=str(sum(v for j,v in sub)/128),
                           positive=sum(v>0 for j,v in sub),negative=sum(v<0 for j,v in sub)))
    same(sum(attribution),loss[-1]-loss[0],"telescoping")
    # Independent inclusion-exclusion calculation, sharing every joint term equally.
    mixed=list(loss)
    for bit in range(8):
        where=1<<bit
        for i in range(256):
            if i&where:
                mixed[i]-=mixed[i^where]
    alternate=[sum(v/F(i.bit_count()) for i,v in enumerate(mixed) if (i>>bit)&1) for bit in range(8)]
    same(attribution,alternate,"all-order interaction allocation")
    return dict(by_bit=result,interaction_counts=[sum(v!=0 for i,v in enumerate(mixed) if i.bit_count()==k)
                      for k in range(1,9)],nonadditive=sum(mixed[1:])!=sum(mixed[1<<j] for j in range(8)))


def analyze(cache):
    data={}
    zero=0
    for name in INPUTS:
        rows=load_table(cache,name,"all")["candidates"]
        record=effects([F(r["bill"]) for r in rows])
        votes=read("offspring_"+INPUTS[name]["batch"]+"_score.json")["feedback"][name]
        for i in UNSEEN:
            same(votes["votes"][i],[0,0,0],"no natural observations")
            same(rows[1<<i],rows[0],"inert single veto")
            same(record["by_bit"][i]["single"],"0","zero parent contrast")
            zero+=1
        data[name]=record
    values=[r["by_bit"][k] for r in data.values() for k in UNSEEN]
    return dict(natural_zeros=zero,shapley_nonzero=sum(F(v["shapley"])!=0 for v in values),
                nonzero_context=sum(v["positive"]+v["negative"]>0 for v in values),
                opposite_contexts=sum(v["positive"]*v["negative"]>0 for v in values),
                nonadditive_sources=sum(r["nonadditive"] for r in data.values()),sources=data)


if __name__=="__main__":
    print(json.dumps(analyze(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
