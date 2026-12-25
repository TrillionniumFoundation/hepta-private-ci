"""Post-hoc only. Characterize the complete proposal language and all positive priors."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations,permutations
import json
from math import lcm
from pathlib import Path
import sys

from offspring_core import INPUTS,WAVES
from offspring_rules import load_table,PRIOR
from order_grid import menu,ordinals
from replay import read,same


def ranking(scores,h):
    return tuple(sorted(range(8),key=lambda i:(scores[i][1]/(scores[i][0]+h),i)))


def regions(past):
    scores=[[F(0),F(0)] for _ in range(8)]
    for items in past:
        for row in items.values():
            n=row["observations"] or 1
            for j,(count,v,_) in enumerate(row["votes"]):
                scores[j][0]+=F(count,n)
                scores[j][1]+=F(v,n)
    cuts=set()
    for (n,v),(m,w) in combinations(scores,2):
        if v!=w:
            root=(w*n-v*m)/(v-w)
            if root>0:
                cuts.add(root)
    knots=sorted(cuts)
    representatives=[]
    left=F(0)
    for h in knots:
        representatives.extend([(left+h)/2,h])
        left=h
    representatives.append(left+1)
    return knots,{h:ranking(scores,h) for h in representatives},[ranking(scores,v) for v in PRIOR]


def compute(cache):
    indices=list(permutations(range(8)))
    position={v:i for i,v in enumerate(indices)}
    masks=[menu(k) for k in indices]
    choices={k:bytes(min(subset,key=row.__getitem__) for subset in masks)
                  for k,row in zip(INPUTS,ordinals(cache),strict=True)}
    same(sha256(b"".join(choices.values())).hexdigest(),read("order_grid_cpu.json")["result"]["output"],
         "vector ordinal comparison")
    past=[read("offspring_D.json")["sources"]]
    waves={}
    common=set(range(len(indices)))
    all_calls=Counter()
    for wave in WAVES:
        sealed=read("offspring_"+wave+"_lock.json")
        scored=read("offspring_"+wave+"_score.json")
        keys=list(sealed["sources"])
        history,frequency={},{}
        aim=["event","fixed","early"]
        controls=[k for k,v in scored["comparisons"].items() if v["required"]]
        upper={}
        for k in keys:
            cachefile=load_table(cache,k,"all")
            all_calls.update(dict(enumerate(cachefile["counts"])))
            before=load_table(cache,k,"masks")["candidates"]
            records=cachefile["candidates"]
            b=[F(t["bill"]) for t in before]
            c=[F(t["bill"]) for t in records]
            for j,original in scored["sources"][k]["masks"].items():
                same(original,records[int(j)],"registered run")
            history[k]=c
            frequency[k]=len(set(choices[k]))
            upper[k]=dict(b_improve=sum(y<b[0] for y in b),c_improve=sum(y<c[0] for y in c),
               both=sum(y<b[0] and z<c[0] for y,z in zip(b,c,strict=True)),
               best_possible=float(min(c)-c[0]),
               any_order=sum(c[j]<c[0] for j in choices[k]),
               distinct_actual_choices=frequency[k],
               distinct_behaviors=len({(r["actions"],r["prediction"]) for r in records}))
        den=lcm(*(x.denominator for col in history.values() for x in col))
        bills=[[int(x*den) for x in history[k]] for k in keys]
        reference={q:[row[sealed["sources"][key]["masks"].get(q,0)] for key,row in zip(keys,bills,strict=True)] for q in controls}
        classes=Counter(zip(*(choices[k] for k in keys),strict=True))
        def assess(config):
            values=[row[ix] for row,ix in zip(bills,config,strict=True)]
            passed=[]
            for k,base in reference.items():
                if sum(v<w for v,w in zip(values,base,strict=True))>=4 and sum(values)<sum(base):
                    passed.append(k)
            wins=sum(v<w for v,w in zip(values,reference["event"],strict=True))
            return (wins,tuple(passed),all(k in passed for k in aim),len(passed)==len(controls))
        outcomes={row:assess(row) for row in classes}
        def aggregate(counts):
            wins=Counter()
            versus=Counter()
            first=all_pass=0
            for row,multiplicity in counts.items():
                count,single,joint,every=outcomes[row]
                wins[count]+=multiplicity
                for k in single:
                    versus[k]+=multiplicity
                first+=joint*multiplicity
                all_pass+=every*multiplicity
            return dict(n=sum(counts.values()),wins=dict(wins),single={k:versus[k] for k in controls},
                        primary=first,all_required=all_pass)
        def choice(order):
            return tuple(choices[k][position[order]] for k in keys)
        inherited=tuple(sealed["rules"]["inherit"]["order"])
        same(choice(inherited),tuple(sealed["sources"][k]["masks"]["inherit"] for k in keys),"recorded order")
        same(outcomes[choice(inherited)][3],scored["passed"],"earlier decision")
        boundaries,rep,original=regions(past)
        for ix in sealed["candidates"]:
            same(original[ix],tuple(sealed["rules"]["prior"+str(ix)]["order"]),"actual prior")
        observed=[choice(v) for v in original]
        variants={choice(v) for v in rep.values()}
        common={j for j in common if outcomes[choice(indices[j])][2]}
        waves[wave]=dict(sources=upper,aggregate=aggregate(classes),
                         selection_vectors=aggregate(dict.fromkeys(classes,1)),
                         shrinkage=dict(crossings=list(map(str,boundaries)),distinct_orders=len(set(rep.values())),
                              sampled_distinct_orders=len(set(original)),sampled_selections=len(set(observed)),
                              intervals=aggregate(Counter(choice(p) for p in rep.values())),
                              selections=aggregate(dict.fromkeys(variants,1))))
        past.append(scored["feedback"])
    return dict(waves=waves,common_primary=len(common),posthoc_only=True,
                calls=dict(register=all_calls[2],step=all_calls[4]))


if __name__=="__main__":
    print(json.dumps(compute(Path(sys.argv[1]).resolve()),indent=2,sort_keys=True))
