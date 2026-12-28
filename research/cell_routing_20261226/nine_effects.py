"""Necessary counts conditional on observed effect ceilings, never a power guarantee."""
from collections import Counter
from fractions import Fraction as F
from math import ceil
import sys

from massive_panel import body
from nine_budget import load,need,verify,PINS,METRICS
from nine_capacity import capacity,reference,original

LIMIT=1<<20


def necessary(effect,toll):
    need(isinstance(effect,F) and isinstance(toll,F) and toll>0,"rational input")
    if effect<=0:
        return None
    n=1+ceil(toll/effect)
    need(effect*(n-2)<toll<=effect*(n-1),"minimal")
    return n


def ceilings(rows,key):
    c,l,a,p=key
    result={}
    for k in METRICS:
        upper=rows[c,l,a][k][1]
        parent=F(0) if p=="e6" else rows[c,l,p][k][0]
        result[k]=upper-parent
    return result


def grid_widths(m,e,c):
    u=e.upper[c]
    eta=F(m.COHORT_ETA_TEXT[c])
    width=[20*(u-eta+max(0,u-t)) for t in e.grid[c]]
    want=width+[2*(1+u),F(12)]
    need(tuple(want)*len(m.GROUPS)==tuple(e.widths[c]),"original widths")
    return dict(mean=want[-2],risk=min(width),calls=want[-1])


def pooled_intervals(b):
    rows={}
    for r in b["all_pooled_arms"]:
        k=r["law"],r["label"]
        need(k not in rows and r["cohort"]=="pooled" and r["worlds"]==1024 and
             r["semantics"]=="Bounds for CVaR of the complete world mixture; not average world CVaR.",
             "mixture scope")
        rows[k]=list(map(F,r["risk"]))
    need(len(rows)==18,"pooled coverage")
    return rows


def audit():
    m=reference()
    e,s=original(m)
    public=load("NINE_RESULT_SUMMARY.public")
    source=verify(public,load("NINE_HOLDOUT_DESIGN"),s)
    pooled=pooled_intervals(public)
    need(e.core.MomentBounds.maximum_count==LIMIT,"engine limit")
    endpoints={c:capacity(m,e,c)["necessary"] for c in m.COHORTS}
    widths={c:grid_widths(m,e,c) for c in m.COHORTS}
    fee=F(7*m.LOG_UPPER,3)
    counts=Counter()
    selected={}
    metrics={k:Counter() for k in METRICS}
    groups=[]
    for r in s["summaries"]:
        c,l,a,p=(r[x] for x in ("cohort","law","candidate","parent"))
        row=ceilings(source,(c,l,a,p))
        w=widths[c].copy()
        loose=necessary(row["risk"],fee*w["risk"])
        if c=="pooled":
            # Optional tighter scenario also caps the parent's empirical CVaR.
            parent=pooled[l,p][1]
            need(pooled[l,p][0]-pooled[l,a][1]<=row["risk"],"pooled intervals")
            w["risk"]+=20*max(F(0),e.upper[c]-parent-m.GRID_PENALTY)
        ns={k:necessary(row[k],fee*w[k]) for k in METRICS}
        simple={**ns,"risk":loose}
        for k,v in simple.items():
            metrics[k]["nonpositive" if v is None else "exceeds" if v>LIMIT else "within"]+=1
        if any(v is None for v in simple.values()):
            status="nonpositive"
        elif max(simple.values())>LIMIT:
            status="exceeds"
        else:
            status="within"
        counts[c,status]+=1
        name=" ".join((c,l,a,p))
        if status=="within":
            selected[name]=max(endpoints[c],*simple.values())
        groups.append([name,*[simple[k] for k in METRICS],ns["risk"] if c=="pooled" else None])
    need(len({x[0] for x in groups})==216 and e.verify_inputs_unchanged(),"coverage")
    floor={c:{k:str(fee*w/(LIMIT-1)) for k,w in v.items()} for c,v in widths.items()}
    return dict(source=PINS["NINE_RESULT_SUMMARY.public"],conditional=True,limit=LIMIT,
                minimum_effect_at_limit=floor,
                columns=["cohort law candidate parent","mean","risk","calls","risk_with_pooled_parent_cap"],
                groups=groups,metrics=metrics,within_only=selected,
                totals={c:{k:counts[c,k] for k in ("nonpositive","exceeds","within")} for c in m.COHORTS})


if __name__=="__main__":
    sys.stdout.buffer.write(body(audit())+b"\n")
