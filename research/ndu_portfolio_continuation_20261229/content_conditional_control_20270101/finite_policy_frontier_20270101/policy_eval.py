"""Evaluate every compatible policy class with full child enclosures."""
from dataclasses import dataclass,asdict
from decimal import Decimal
from fractions import Fraction as F
import math
import time

from exact_law import number,fraction_json
from directed_decimal import I
from unscaled_jvp_v2 import euler_mark_jvp
from interval_node import euler_interval_node
from policy_schema import Leaf
from policy_plan import plan_record


@dataclass(frozen=True)
class Computed:
    plan: object
    value: I
    tangent: I
    exact_value: object
    exact_tangent: object
    record: dict


def fraction_word(value,name,work):
    result=F.from_float(number(value,name))
    work.shadow_word_conversions+=1
    return result


def within(box,value):
    return F(box.lo)<=value<=F(box.hi)


def exact_shadow(plan,chosen,u,z,work):
    started=time.perf_counter()
    work.shadow_attempts+=1
    try:
        action=plan.action
        p={k:fraction_word(v,k,work) for k,v in asdict(action.profile).items()}
        d={k:fraction_word(v,"d"+k,work) for k,v in asdict(action.direction).items()}
        record={"kind":"rational_linear_H_shadow","candidate":plan.identity,
            "child_proofs":[c.plan.identity for c in chosen],
            "from_returned_F64_point":False,"value_proved":False,"tangent_proved":False}
        if p["lam"]!=0 or p["beta"]!=0 or any(c.exact_value is None for c in chosen):
            work.declined_value_shadows+=1
            record["reason"]="outside_declared_linear_rational_shadow_domain"
            return None,None,record
        lookup={c.plan.node:c for c in chosen}
        rates=[];drates=[];fees=[];dfees=[]
        for mark in action.marks:
            rates.append(fraction_word(mark.rate,"rate",work))
            drates.append(fraction_word(mark.rate_jvp,"rate_jvp",work))
            fees.append(fraction_word(mark.fee,"fee",work))
            dfees.append(fraction_word(mark.fee_jvp,"fee_jvp",work))
        event=[p["h"]*q for q in rates]
        devent=[d["h"]*q+p["h"]*dq for q,dq in zip(rates,drates)]
        probabilities=[1-sum(event,F(0)),*event]
        dp=[-sum(devent,F(0)),*devent]
        ids=[action.source_child,*(m.child for m in action.marks)]
        fees=[F(0),*fees];dfees=[F(0),*dfees]
        if min(probabilities)<0 or sum(probabilities,F(0))!=1 or sum(dp,F(0))!=0:
            raise ArithmeticError("shadow normalized law identity")
        mean=F(0);dmean=F(0)
        tangent_known=(d["beta"]==0 and d["lam"]==0
                       and all(c.exact_tangent is not None for c in chosen))
        atoms=[]
        for child,q,dq,fee,df in zip(ids,probabilities,dp,fees,dfees):
            work.shadow_atom_terms+=1
            value=lookup[child].exact_value-fee
            mean+=q*value
            tangent=None if not tangent_known else lookup[child].exact_tangent-df
            if tangent_known:
                dmean+=dq*value+q*tangent
            atoms.append({"child":child,"candidate":lookup[child].plan.identity,
                "probability":fraction_json(q),"probability_jvp":fraction_json(dq),
                "fee":fraction_json(fee),"fee_jvp":fraction_json(df),
                "value":fraction_json(value),
                "tangent":None if tangent is None else fraction_json(tangent)})
        m=1+p["h"]*p["rho"];hc=p["h"]*p["c"]
        value=(mean-hc)/m
        work.exact_shadow_containment_checks+=1
        if not within(u,value):
            raise ArithmeticError("rational value shadow outside certified enclosure")
        work.exact_value_shadows+=1
        tangent=None
        if tangent_known:
            dm=d["h"]*p["rho"]+p["h"]*d["rho"]
            dhc=d["h"]*p["c"]+p["h"]*d["c"]
            tangent=(dmean-dhc-value*dm)/m
            work.exact_shadow_containment_checks+=1
            if not within(z,tangent):
                raise ArithmeticError("rational tangent shadow outside certified enclosure")
            work.exact_tangent_shadows+=1
            record.update(mean_jvp=fraction_json(dmean),dm=fraction_json(dm),
                dhc=fraction_json(dhc),tangent=fraction_json(tangent),tangent_proved=True)
        record.update(value_proved=True,value=fraction_json(value),atoms=atoms,
            mean=fraction_json(mean),m=fraction_json(m),hc=fraction_json(hc),
            source="original_leaf_or_prior_rational_shadow_and_original_action_words")
        return value,tangent,record
    finally:
        work.shadow_seconds+=time.perf_counter()-started


def evaluate(compiled,budget,progress):
    started=time.perf_counter()
    values={}
    log={"complete":False,"leaves":[],"candidates":[]}
    progress["evaluation"]=log
    try:
        for name in compiled.order:
            node=compiled.nodes[name]
            if type(node) is Leaf:
                plan=compiled.frontiers[name][0]
                u,z=I.rational(node.value),I.rational(node.tangent)
                record={"plan":plan_record(plan),"value_interval":u.json(),
                    "jvp_interval":z.json(),"exact_value":fraction_json(node.value),
                    "exact_tangent":fraction_json(node.tangent),
                    "proof_kind":"original_exact_rational_affine_leaf"}
                log["leaves"].append(record)
                values[plan.identity]=Computed(plan,u,z,node.value,node.tangent,record)
                continue
            for plan in compiled.frontiers[name]:
                action=plan.action
                chosen=[values[child.identity] for child in plan.children]
                indices={child.plan.node:i for i,child in enumerate(chosen)}
                source=indices[action.source_child]
                destinations=[indices[mark.child] for mark in action.marks]
                rates=[m.rate for m in action.marks]
                drates=[m.rate_jvp for m in action.marks]
                fees=[m.fee for m in action.marks]
                dfees=[m.fee_jvp for m in action.marks]
                record={"plan":plan_record(plan),"accepted":False,
                    "children":[{"id":c.plan.identity,"value":c.value.json(),
                        "tangent":c.tangent.json()} for c in chosen],
                    "source_index":source,"destination_indices":destinations,
                    "distinct_child_count":len(chosen),"mark_count":len(action.marks),
                    "point_proposal_only":True,"full_child_intervals_used_for_parent":True}
                log["candidates"].append(record)
                try:
                    point_values=[];point_tangents=[]
                    for child in chosen:
                        a=float(child.value.midpoint())
                        budget.work.child_midpoint_conversions+=1
                        b=float(child.tangent.midpoint())
                        budget.work.child_midpoint_conversions+=1
                        if not math.isfinite(a) or not math.isfinite(b) or a>0:
                            raise ValueError("representable nonpositive midpoint proposal input")
                        point_values.append(a);point_tangents.append(b)
                    record["proposal_input_words"]={"values":point_values,"tangents":point_tangents}
                    budget.proposal()
                    point=euler_mark_jvp(action.profile,action.direction,
                        point_values,point_tangents,source,destinations,rates,drates,
                        fees,dfees,work=budget.point)
                    record["point_result"]=point
                    budget.enclosure()
                    u,z,certificate=euler_interval_node(action.profile,action.direction,
                        [c.value for c in chosen],[c.tangent for c in chosen],
                        source,destinations,rates,drates,fees,dfees,
                        point["value"],point["jvp"],work=budget.chain)
                    record["interval_certificate"]=certificate
                    exact_value,exact_tangent,shadow=exact_shadow(plan,chosen,u,z,budget.work)
                    record.update(accepted=True,value_interval=u.json(),jvp_interval=z.json(),
                        exact_shadow=shadow)
                    values[plan.identity]=Computed(plan,u,z,exact_value,exact_tangent,record)
                    budget.work.accepted_candidates+=1
                except BaseException as error:
                    record.update(error_type=type(error).__name__,error=str(error),
                        reason=getattr(error,"reason",None),
                        partial_interval_record=getattr(error,"record",None),
                        partial_point_guard=getattr(error,"last_guard",None))
                    raise
        log["complete"]=True
        return values,[values[p.identity] for p in compiled.frontiers[compiled.root]]
    finally:
        budget.work.evaluation_seconds+=time.perf_counter()-started
