"""Post-evaluation exact representation ceilings. No new weights are fitted or selected."""
from collections import Counter,defaultdict
from itertools import product
from pathlib import Path
from hashlib import sha256
import sys,json
import numpy as np
from . import intent_cell as c, intent_eval as e
from .scale_replay import require

BUDGET=50
TARGET=2700
HERE=c.HERE


def envelope(groups,budget=BUDGET):
    # One choice per group. All non-reject answers let through the same out-of-scope examples.
    zero=available=0
    costs=[]
    for line in groups.values():
        gain=max((value for label,value in line.items() if label!=-1),default=0)
        cost=line[-1]
        if gain>0:
            available+=gain
            if cost==0:
                zero+=gain
            else:
                costs.append((cost,gain))
    a=[0]*(sum(w for w,_ in costs)+1)
    for w,v in costs:
        for i in range(len(a)-1,w-1,-1):
            a[i]=max(a[i],a[i-w]+v)
    top=[x+zero for x in a]
    return dict(groups=len(groups),mixed=sum(len(z)>1 for z in groups.values()),
                zero=zero,at50=top[min(budget,len(top)-1)],any=available,
                min_false_for_2700=next((i for i,q in enumerate(top) if q>=TARGET),None))


def frontier(ranks,y):
    pairs=sorted({(max(score,1),max(score-runner,1)) for _,score,runner in ranks})
    levels=sorted({u for u,v in pairs}|{1,1+max(u for u,v in pairs)})
    gaps=sorted({v for u,v in pairs}|{1,1+max(v for u,v in pairs)})
    rows=[]
    win=np.array([j for j,_,_ in ranks])
    score=np.array([a for _,a,_ in ranks])
    delta=np.array([a-b for _,a,b in ranks])
    inside=y>=0
    for a,b in product(levels,gaps):
        kept=(score>=a)&(delta>=b)
        good=int((kept&inside&(win==y)).sum())
        false=int((kept&~inside).sum())
        rows.append((false,good))
    top=sorted(set(rows),key=lambda z:(z[0],-z[1]))
    front=[]
    for cost,gain in top:
        if not front or gain>front[-1][1]:
            front.append((cost,gain))
    return dict(grid=len(rows),pairs=len(set(rows)),pareto=front,
                at50=max(g for f,g in rows if f<=BUDGET),
                min_false_for_2700=min((f for f,g in rows if g>=TARGET),default=None))


def run(root):
    e.domains(root)
    raw=json.loads((HERE/"intent_results.json").read_bytes())
    text,gold,h=e.rows(root)
    require(h==raw["inputs"]["data"],"unexpected data")
    names,features,w=c.load()
    idx={label:j for j,label in enumerate(names)}
    y=np.array([idx.get(v,-1) for v in gold])
    m=c.Matcher(features)
    ranks=[]
    groups={k:defaultdict(Counter) for k in ("score_gap","top_two","full","events","tokens")}
    triggered=Counter()
    seal=sha256()
    for q,label in zip(text,y,strict=True):
        active=m.active(q)
        scored=w[active].sum(axis=0)
        blob=scored.astype("<i8").tobytes()
        seal.update(blob)
        row=c.rank(scored)
        u,v,b=row
        ranks.append(row)
        observation=(row[1:],row,blob,tuple(active),tuple(c.tokens(q)))
        for states,key in zip(groups.values(),observation,strict=True):
            states[key][int(label)]+=1
        if not active:
            triggered["empty_oos" if label<0 else "empty_in"]+=1
    require(seal.hexdigest()==raw["seal"]["scores"]["hcsn"],"wrong preactivation")
    out={k:envelope(t) for k,t in groups.items()}
    out["closed_form"]=frontier(ranks,y)
    out["unobserved"]=dict(triggered)
    out["score_sha256"]=seal.hexdigest()
    out["conditional_on_test_labels"]=True
    return out


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))
