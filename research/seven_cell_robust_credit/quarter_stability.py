"""Deterministic sensitivity and decision regret on the fixed quarterly evaluation."""
from fractions import Fraction as Q
from itertools import product
from pathlib import Path
import json
import sys
from quarter_replay import ROOT,RESULT,DETAIL,FIT,FROZEN,digest,need

TARGETS=(("inherited","fixed"),("inherited","strength"),("inherited","always"),
         ("combined","four"),("combined","inherited"),("combined","free"))


def by_source(differences):
    total=sum(differences)
    ordered=sorted(differences,reverse=True)
    left=total
    drop=0
    for change in ordered:
        if left<=0:
            break
        left-=change
        drop+=1
    need(total>0 and left<=0 and left+ordered[drop-1]>0)
    groups=[sum(differences[i:i+3000]) for i in range(0,len(differences),3000)]
    signs=[sum(x*y for x,y in zip(groups,row,strict=True)) for row in product((-1,1),repeat=8)]
    return dict(net=total,groups=groups,worst_omit_one_group=total-max(groups),best_omit_one_group=total-min(groups),
                flips_as_large=sum(v>=total for v in signs),positive=sum(v for v in differences if v>0),
                negative=sum(v for v in differences if v<0),worst=min(ordered),best=max(ordered),
                strict_median=[ordered[11999],ordered[12000]],min_removals=drop,at_removal=left,
                trim={k:sum(ordered[k:-k]) for k in (1,12,24,120,240,480,1200)},
                cap={k:sum(min(k,max(-k,v)) for v in ordered) for k in (64,128,256,512,1024,2048,4096)})


def inspect(trained,folder):
    true=ROOT/"quarter_score.json"
    lock=ROOT/"quarter_lock.json"
    need(digest(true.read_bytes())==RESULT and digest(lock.read_bytes())==FROZEN)
    ref=json.loads(true.read_bytes())
    models=(trained/"heads.bin").read_bytes()
    need(digest(models)==json.loads(lock.read_bytes())["records"])
    cases=list(FIT.iter_unpack(models))
    tables={}
    for k in set(sum(TARGETS,())):
        raw=(folder/(k+".bin")).read_bytes()
        need(digest(raw)==ref["records"][k])
        tables[k]=list(DETAIL.iter_unpack(raw))
    comparisons={}
    for a,b in TARGETS:
        pairs=list(zip(tables[a],tables[b],strict=True))
        gap=[u[0]-v[0] for u,v in pairs]
        report=by_source(gap)
        gross=sum(v[1]-u[1] for u,v in pairs)
        reads=sum(u[2]-v[2] for u,v in pairs)
        need(gross-64*reads==report["net"])
        report.update(gross=gross,reads=reads,break_even=str(Q(gross,reads)) if reads else None)
        comparisons[a+"-"+b]=report
    rows={"adopt":[],"keep":[]}
    for i,entry in enumerate(cases):
        action=entry[-1]
        take=tables["inherited"][i][0]
        stay=tables["free"][i][0]
        need(tables["combined"][i][0]==(take if action else stay))
        rows["adopt" if action else "keep"].append(take-stay)
    split={key:dict(total=len(v),gain=sum(v),positive=sum(x>0 for x in v),negative=sum(x<0 for x in v),
                    null=v.count(0),benefit=sum(max(0,x) for x in v),harm=sum(min(0,x) for x in v))
           for key,v in rows.items()}
    regret=split["keep"]["benefit"]-split["adopt"]["harm"]
    upper=sum(max(i[0],j[0]) for i,j in zip(tables["inherited"],tables["free"],strict=True))
    need(ref["arms"]["combined"]["net"]+regret==upper)
    return dict(contrasts=comparisons,splits=split,regret=regret,oracle=upper,
                source=digest(Path(__file__).read_bytes()),evaluation=RESULT)


if __name__=="__main__":
    print(json.dumps(inspect(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
