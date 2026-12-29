"""Label-dependent offline impossibility and existence bounds. No fitted table is emitted."""
from fractions import Fraction
from pathlib import Path
import json
import struct
from limits import U,R,COST,ENC,MODES,Panel,rc,frozen,active,sign,interval,support,val,need
from existence import possible
from offline import INPUT_PIN,REPORT_PIN,ROOT


def half(parent,fmt,mask,s,n):
    lo_code,hi_code=interval(fmt,mask)
    lo,hi=val(lo_code,fmt),val(hi_code,fmt)
    def evaluate(j):
        if fmt=="fp32":
            raw=struct.pack("<f",(parent/U+val(j,fmt)/U)*.5)
            d=val(int.from_bytes(raw,"little"),fmt)
        else:
            d=((parent//(U//R)+j+1)//2)*(U//R)
        return min(hi,max(lo,d))
    a,b=0,support(fmt)
    # Positive interior for *all* admissible experts, not just the two tested baselines.
    need(0<evaluate(a)<=parent<=evaluate(b)<U,"half range")
    while a<b:
        mid=(a+b)//2
        if n*evaluate(mid)>=s*U:
            b=mid
        else:
            a=mid+1
    out=[evaluate(i) for i in sorted(set((a,max(0,a-1))))]
    return min(out,key=lambda t:abs(n*t-s*U))


def upper_bound(panel,raw,value):
    change=raw-value
    return dict(minimum=value/panel.V,minimum_exact=str(Fraction(value,panel.V)),
        max_parent_improvement=change/panel.V,strict_point_01_possible=100*change>panel.V)


def pointwise(panel,size,fmt,c):
    refs=panel.cols[size,fmt,c]
    p=refs["parent"]
    f32=panel.cols[size,"fp32",c]["parent"]
    before=panel.squared(p)
    parent,price=panel.decision(p,p,c)
    values={k:panel.decision(refs[k],p,c)[1] for k in rc.CONTROLS}
    goal=min(values.values())
    need(goal<price,"price separation")
    base=panel.squared(refs["sma4"])
    perfect=sum(v==0 for v in panel.losses(refs["sma4"]))
    mask=lambda x:panel.mask(x,p,[c],"fixed")
    q={x:half(p[x],fmt,mask(x),panel.pos[x],panel.total[x]) for x in panel.keys}
    need(panel.decision(q,p,c)[0]["flips"]==0,"half guard")
    need(all(panel.squared(q)<=panel.squared(refs[k]) for k in rc.CAND),"half bound")
    h=upper_bound(panel,before,panel.squared(q))
    h.update(sma4_perfect_repos=perfect,forced_losses=perfect,max_wins=panel.m-perfect,
             sign_p_floor=float(sign(panel.m-perfect,perfect)),holm_impossible=sign(panel.m-perfect,perfect)>Fraction(1,20))
    body={}
    for mode in MODES:
        best=panel.best(p,fmt,[c],mode)
        loss=panel.squared(best)
        real=panel.continuous_infimum(p,[c],mode)
        need(Fraction(loss,panel.V)>=real,"discrete lower bound")
        selected,_=panel.decision(best,p,c)
        cross,_=panel.decision(best,f32,c)
        if mode!="free":
            need(selected["added"]==cross["added"]==0,"new miss")
        fee=panel.attainable_fee(p,c,mode,goal)
        if mode=="fixed":
            need(not fee["matches"] and selected==parent,"fixed feasibility")
        row=upper_bound(panel,before,loss)
        row.update(continuous_infimum=float(real),rounding_excess=float(Fraction(loss,panel.V)-real),
            nearest_decisions=selected,new_misses_against_fp32=cross["added"],fees=fee)
        body[mode]=row
    need(h["minimum"]>=body["fixed"]["minimum"],"class inclusion")
    return dict(parent_brier=before/panel.V,parent_decisions=parent,best_strong_price=goal/panel.D,
            price_difference_from_parent=(price-goal)/panel.D,
            price_winners=[b for b in rc.CONTROLS if values[b]==goal],
            half_family=h,any_deterministic=body)


def joint(panel,fmt):
    p=panel.cols["0.1B",fmt,5]["parent"]
    bounds={}
    for mode in MODES:
        q=panel.best(p,fmt,COST,mode)
        score=panel.squared(q)
        price={}
        for c in COST:
            price[str(c)]=panel.decision(q,p,c)[0]
        gains=[panel.squared(cols["parent"])-score for cols in panel.cols.values()]
        bounds[mode]=dict(minimum=score/panel.V,exact=str(Fraction(score,panel.V)),
                  least_parent_gain=min(gains)/panel.V,all_01_possible=100*min(gains)>panel.V,
                  decisions_for_minimizer=price)
    return bounds


def analysis():
    rows,book,proof=frozen()
    m=Panel(rows,book)
    for cost in COST:
        alarms={tuple(active(cols["parent"][x],cost) for x in m.keys)
                 for (s,k,c),cols in book.items() if c==cost}
        need(len(alarms)==1,"different decisions on evaluated support")
    cells={f"{s}_{c}_{k}":pointwise(m,s,k,c) for s,k,c in book}
    need(all(v["half_family"]["holm_impossible"] for v in cells.values()),"certificate")
    primary={fmt:joint(m,fmt) for fmt in ENC}
    return dict(scope="label-dependent empirical optimization only; no predictive or inferential claim",
                input_pin=INPUT_PIN,results_pin=REPORT_PIN,report_bytes_rechecked=proof["exact_bytes"],
                coverage=proof["coverage"],patterns=len(m.keys),same_parent_decisions_on_observed_support=True,
                pointwise=cells,one_score_for_both_costs=primary,
                existential_on_observed_support={mode:possible(m,mode) for mode in ("fixed","zero_added_empirical")},
                proposed_parameter_tables=0,changes_to_official_results=0,authority="DENY_ALL")


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("--create",action="store_true")
    a=p.parse_args()
    data=analysis()
    raw=(json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(",",":"))+"\n").encode()
    dest=ROOT/"BOUNDS.json"
    if a.create:
        with dest.open("xb") as f:
            f.write(raw)
    need(raw==dest.read_bytes(),"reproduction")
    print(len(raw),rc.digest(raw))
    for k,v in data["pointwise"].items():
        h=v["half_family"]
        print(k,h["minimum"],h["max_parent_improvement"],h["sign_p_floor"])
    print(data["existential_on_observed_support"])
    print(data["one_score_for_both_costs"]["q24"]["fixed"])
