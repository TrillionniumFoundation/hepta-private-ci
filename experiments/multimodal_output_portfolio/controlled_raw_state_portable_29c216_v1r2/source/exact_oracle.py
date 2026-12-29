"""Exact rational, fixed-depth same-cost optimal-control reference.

No exp/log or new quality model. The learned actor is separately binary64;
these reference intervals are not an IEEE error envelope for that actor.
"""
from fractions import Fraction
import protocol as P
import model

RHO=Fraction(1,20)
KAPPA=Fraction(1,32)
PRICE=Fraction(1,2000)

def polynomial(y):
    return (1+RHO)*y+KAPPA*y*y*y

def inverse_endpoint(s):
    if type(s) is not Fraction or not 0<=s<=1:
        raise ValueError("Exact public oracle inverse input domain")
    lo,hi=Fraction(0),Fraction(1)
    for _ in range(P.BISECTIONS):
        mid=(lo+hi)/2
        if polynomial(mid)<=s:
            lo=mid
        else:
            hi=mid
    return {"input":s,"lo":lo,"hi":hi,"F_lo":polynomial(lo),"F_hi":polynomial(hi),
            "bisections":P.BISECTIONS}

def row_oracle(row):
    nodes=[]
    inverse_returns=[]
    x=row["input"].values
    def visit(raw,remaining,path):
        i=len(nodes)
        nodes.append(None)
        gross,payload=model.hard_quality(raw,x)
        if remaining==0:
            out={"path":path,"remaining":0,"gross":gross,"payload":payload,
                 "raw":tuple(Fraction.from_float(z) for z in raw),"value":(gross,gross),"actions":()}
            nodes[i]=out
            return gross,gross
        actions=[(gross,gross)]
        for mode in range(4):
            clo,chi=visit(model.refine(raw,x,mode),remaining-1,path+str(mode))
            lower=inverse_endpoint(clo)
            upper=inverse_endpoint(chi)
            inverse_returns.append({"path":path,"mode":mode,"endpoint":"lower","return":lower})
            inverse_returns.append({"path":path,"mode":mode,"endpoint":"upper","return":upper})
            actions.append((lower["lo"]-PRICE,upper["hi"]-PRICE))
        best_lo=max(q[0] for q in actions)
        best_hi=max(q[1] for q in actions)
        possible=tuple(a for a,q in enumerate(actions) if q[1]>=best_lo)
        unique=tuple(a for a,q in enumerate(actions) if all(q[0]>r[1] for b,r in enumerate(actions) if a!=b))
        out={"path":path,"remaining":remaining,"gross":gross,"payload":payload,
             "raw":tuple(Fraction.from_float(z) for z in raw),"actions":tuple(actions),
             "value":(best_lo-PRICE,best_hi-PRICE),"possible_actions":possible,
             "strict_unique_actions":unique}
        nodes[i]=out
        return out["value"]
    lo,hi=visit(row["raw"].values,2,"")
    fee=PRICE*row["warmup_n"]
    return {"row_id":row["row_id"],"nodes":nodes,"inverse_returns":inverse_returns,
            "root_interval":(lo-fee,hi-fee),"root_action_intervals":nodes[0]["actions"],
            "counts":{"oracle_rows":1,"oracle_refinement_edges":20,"oracle_inverse_endpoints":40},
            "scope":"normalized exact-real nominal-price full-state reference; not a deployed actor"}

def validate_original(result):
    errors=[]
    for k,item in enumerate(result["inverse_returns"]):
        out=item["return"]
        s,lo,hi=out["input"],out["lo"],out["hi"]
        if not (0<=lo<=hi<=1 and out["F_lo"]<=s<=out["F_hi"] and hi-lo==Fraction(1,2**P.BISECTIONS)):
            errors.append({"inverse":k,"reason":"Exact bracket, width or F inequalities"})
        if polynomial(lo)!=out["F_lo"] or polynomial(hi)!=out["F_hi"]:
            errors.append({"inverse":k,"reason":"Returned F words"})
    if len(result["nodes"])!=21 or len(result["inverse_returns"])!=40:
        errors.append({"reason":"Fixed finite geometry"})
    return {"row_id":result["row_id"],"brackets_checked":len(result["inverse_returns"]),
            "errors":errors,"passed":not errors}

def alias_report(rows,oracles):
    by_id={r["row_id"]:r for r in rows}
    by_oracle={r["row_id"]:r for r in oracles}
    groups=[]
    for pattern in range(16):
        ids=tuple(f"x{pattern:02d}.p{prefix}" for prefix in range(1,5))
        selected=[by_id[i] for i in ids]
        obs=[model.features(r,r["raw"].values,2,"coarse") for r in selected]
        raw_obs=[model.features(r,r["raw"].values,2,"raw_aware") for r in selected]
        roots=[by_oracle[i]["nodes"][0] for i in ids]
        winners=[r["strict_unique_actions"] for r in roots]
        distinct=all(len(w)==1 and w[0]>0 for w in winners) and len({w[0] for w in winners})==4
        equal=all(o==obs[0] for o in obs)
        gaps=[]
        if distinct:
            for root,win in zip(roots,winners):
                a=win[0]
                gaps.append(root["actions"][a][0]-max(q[1] for b,q in enumerate(root["actions"]) if b!=a))
        gate=equal and distinct and all(g>0 for g in gaps)
        groups.append({"pattern":pattern,"row_ids":ids,"coarse_observation":obs[0],
                       "coarse_observations_equal":equal,"raw_observations_distinct":len(set(raw_obs))==4,
                       "strict_winners":tuple(winners),"gaps":tuple(gaps),"alias_gate_passed":gate,
                       "some_row_regret_lower":Fraction(3,4)*min(gaps) if gate else None})
    return {"groups":groups,"passed_groups":sum(g["alias_gate_passed"] for g in groups),
            "theorem_scope":"fixed exact-reference Q tables and common coarse root law; no empirical generalization",
            "failure_of_gate_is_a_retained_result":True}

