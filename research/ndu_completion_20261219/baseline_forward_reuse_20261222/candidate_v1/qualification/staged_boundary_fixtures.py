"""Additional synthetic stage cases; no model, NPZ, saved input or exp/log evaluation."""
import copy
import hashlib
import math
import struct
from fractions import Fraction as F
from types import SimpleNamespace
from backtrack_math import need,record
from backtrack_state import Search
from staged_decision import assess,validate_decision,CHEAP,EXPENSIVE,CHECKS
from staged_work import Work,FIXED,CE,UNIT,DYNAMIC
from strict_boundary_fixtures import proposal
from hard_mac_actual import FAMILIES,from_tables
from staged_payload_saved import from_saved_tables

CASES=("stage_cheap_rejection_has_None_CE","stage_bool_int_rejected","stage_None_cheap_rejected",
       "stage_skipped_CE_false_rejected","stage_skipped_CE_status_rejected",
       "stage_evaluated_CE_None_rejected","stage_false_cheap_full_CE_rejected",
       "stage_missing_status_rejected","stage_false_cheap_accept_rejected",
       "stage_first_accept_after_cheap_rejections","stage_zero_CE_work_complete",
       "stage_nonzero_exp_after_skip_rejected","stage_nonzero_CE_after_skip_rejected",
       "stage_five_route_payload_orders","stage_payload_short_reward_rejected",
       "stage_payload_bool_count_rejected","stage_payload_missing_mass_rejected",
       "stage_trace_payload_mismatch_rejected")
RAISE=set(CASES)-{"stage_cheap_rejection_has_None_CE","stage_first_accept_after_cheap_rejections",
                 "stage_zero_CE_work_complete","stage_five_route_payload_orders"}


def decision(accept=True):
    checks={k:True for k in CHECKS}
    checks["mean_path_MAC_nonincrease"]=accept
    if not accept:
        checks.update({k:None for k in EXPENSIVE})
    return dict(checks=checks,accepted=accept,
        disposition="accepted" if accept else "cheap_rejected",
        check_evaluation={k:"not_evaluated" if not accept and k in EXPENSIVE else "evaluated" for k in CHECKS},
        actual_root_gain=dict(lo="1",hi="1",denominator_power=160) if accept else None,
        rejected_by=[] if accept else ["mean_path_MAC_nonincrease"],
        real_holdout_qualified=False,production_adopted=False)


def summary(macs=F(0),root=1<<160,quality=F(0),pixel=F(0)):
    cheap=dict(mean_quality_nondecrease=quality>=0,mean_pixel_error_nonincrease=pixel<=0,
               mean_path_MAC_nonincrease=macs<=0)
    enabled=all(cheap.values())
    old=dict(root_net_CE_strict_increase=root>0,mean_quality_nondecrease=quality>=0,
             mean_pixel_error_nonincrease=pixel<=0)
    return dict(schema="hepta.root-law-bias.staged-actual-acceptance.v1",seed=7103,rows=512,
        input_ids=list(range(512)),mean_delta={k:record(v) for k,v in
            dict(quality=quality,reward=F(0),correct=F(0),pixel_error=pixel,macs=macs).items()},
        root_net_CE_gain=dict(lo=str(root),hi=str(root),denominator_power=160) if enabled else None,
        root_moment={} if enabled else None,root_net_CE={} if enabled else None,
        mean_conditional_net_CE_gain={} if enabled else None,
        independent_acceptance_checks=old if enabled else None,
        accepted_for_retained_training_domain=all(old.values()) if enabled else None,
        integer_MAC_identity_verified=True,mean_integer_MAC_delta=record(macs),
        cheap_actual_checks=cheap,CE_evaluation_status="evaluated" if enabled else "not_evaluated",
        CE_rows_completed=512*int(enabled),
        negative_rows={k:[] if enabled else None for k in ("CE_upper_negative","CE_lower_nonpositive")},
        negative_counts={k:0 if enabled else None for k in ("CE_upper_negative","CE_lower_nonpositive")})


def filled_work(enabled=True,change=None):
    work=Work();work.reserve(7103,0)
    for phase,unit in UNIT.items():
        for name in ("attempts","completed"):work.phases[phase][name]=unit["attempts"]
        for name in ("dense_attempted","dense_returned","dense_validated"):work.phases[phase][name]=unit["dense"]
        for name in ("macs_attempted","macs_returned","generator_macs"):work.phases[phase][name]=unit["macs"]
        for name in ("nodes_attempted","nodes_returned"):work.phases[phase][name]=unit["nodes"]
    work.proof.update(FIXED);work.proof.update({k:int(enabled)*v for k,v in CE.items()})
    work.proof[DYNAMIC]=512*int(enabled);work.rows,work.volumes=512,16
    if change is not None:change(work)
    work.finish(summary(macs=F(0) if enabled else F(1)))
    work.check(1)
    return True


def mutated(accept,path,value):
    item=decision(accept);at=item
    for key in path[:-1]:at=at[key]
    at[path[-1]]=value
    return validate_decision(item)


def first_after_rejects():
    search=Search({s:[proposal(s,k) for k in range(8)] for s in (7103,8207,9301)})
    while True:
        item=search.next()
        if item is None:break
        search.launched();search.complete(decision(item["k"]==1),True,True)
    report=search.report()
    return report["completed_trials"]==6 and all(
        v["selected_k"]==1 and [r["state"] for r in v["slots"]]==
        ["cheap_rejected","accepted"]+["not_run_after_first_accept"]*6 for v in report["seeds"].values())


def tables(route):
    Q=1<<52
    value={name:[[Q]+[0]*(width-1) for _ in range(length)] for name,(length,width) in FAMILIES.items()}
    value["physical_p0"][0]=[0]*3+[Q]+[0]*6
    if route in ("T","TI"):
        value["actor_0"][3]=[0,Q,0];value["physical_pt"][3]=[0]*4+[Q]+[0]*5
        value["actor_1"][34]=[Q,0,0] if route=="T" else [0,0,Q]
    if route in ("I","IT"):
        value["actor_0"][3]=[0,0,Q]
        value["actor_2"][3]=[Q,0,0] if route=="I" else [0,Q,0]
        value["physical_pit"][3]=[0]*4+[Q]+[0]*5
    return value


def payload_owner():
    owner=SimpleNamespace(boot=SimpleNamespace(need=need),
                          actual=dict(saved_CE_payloads_checked=0,saved_law_integer_products=0))
    def bump(key,amount):
        need(type(amount) is int and amount>=0,"synthetic_payload_count")
        owner.actual[key]+=amount
    owner.bump=bump
    return owner


def payload(kind):
    reward=b"\0"*2560;value=tables("STOP");owner=payload_owner()
    if kind=="stage_payload_short_reward_rejected":reward=reward[:-1]
    if kind=="stage_payload_bool_count_rejected":value["physical_p0"][0][3]=True
    if kind=="stage_payload_missing_mass_rejected":value["physical_p0"][0][3]=0
    if kind!="stage_five_route_payload_orders":
        return from_saved_tables(value,reward,owner)
    for route,index in (("STOP",3),("T",44),("TI",144),("I",213),("IT",254)):
        found=from_saved_tables(tables(route),reward,owner)
        words=[0]*1280;words[4*index+3]=1<<16
        raw=struct.pack("<1280Q",*words)
        need(found==dict(reward=dict(bytes=2560,sha256=hashlib.sha256(reward).hexdigest()),
            numerators=dict(bytes=10240,sha256=hashlib.sha256(raw).hexdigest())),"five_saved_route_word_orders")
    return owner.actual==dict(saved_CE_payloads_checked=5,saved_law_integer_products=2350)


def trace_mismatch():
    from saved_hard_mac_arrays import Checker,CAPS
    from baseline_saved import PHYSICAL
    from baseline_io import Reads
    table=tables("STOP");proof=from_tables(0,7,table,table)
    endpoint=dict(nodes=[dict(family=name,position=i,returned=True,compiled=dict(counts=row))
                        for name,rows in table.items() for i,row in enumerate(rows)])
    expected=dict(tables=dict(baseline=table,candidate=table),proof=proof,CE_payloads={"sentinel":1})
    checker=Checker.__new__(Checker)
    payloads={name:b"\0"*(8*math.prod(shape)) for name,(_,shape) in PHYSICAL.items()}
    pins={name:dict(dtype=dtype,shape=list(shape),bytes=len(payloads[name]),
                   sha256=hashlib.sha256(payloads[name]).hexdigest()) for name,(dtype,shape) in PHYSICAL.items()}
    endpoint["baseline_evaluation"]=dict(physical_arrays=pins)
    checker.reads=Reads(lambda:None,CAPS);checker.actual=checker.reads.actual
    checker.active=dict(seed=7103,start=0,checked=[],rows=[expected],baseline_payloads=payloads);checker.ids=[7]
    return checker.row(dict(seed=7103,input_index=0,identifier=7,
        endpoints=dict(baseline=endpoint,candidate=endpoint),integer_MAC_identity=proof,
        staged_CE_payload={"sentinel":2}))


def action(name):
    if name=="stage_cheap_rejection_has_None_CE":return validate_decision(decision(False)) is False
    changes={
        "stage_bool_int_rejected":(True,["checks","mean_quality_nondecrease"],1),
        "stage_None_cheap_rejected":(False,["checks","mean_quality_nondecrease"],None),
        "stage_skipped_CE_false_rejected":(False,["checks",EXPENSIVE[0]],False),
        "stage_skipped_CE_status_rejected":(False,["check_evaluation",EXPENSIVE[0]],"evaluated"),
        "stage_evaluated_CE_None_rejected":(True,["checks",EXPENSIVE[0]],None),
        "stage_false_cheap_full_CE_rejected":(True,["checks","mean_quality_nondecrease"],False),
        "stage_missing_status_rejected":(True,["check_evaluation"],{}),
        "stage_false_cheap_accept_rejected":(False,["accepted"],True)}
    if name in changes:return mutated(*changes[name])
    if name=="stage_first_accept_after_cheap_rejections":return first_after_rejects()
    if name=="stage_zero_CE_work_complete":return filled_work(False)
    if name=="stage_nonzero_exp_after_skip_rejected":return filled_work(False,lambda w:w.proof.update(new_reward_exp_keys=1))
    if name=="stage_nonzero_CE_after_skip_rejected":return filled_work(False,lambda w:w.proof.update(new_qplus_CE_interval_calls=1))
    if name=="stage_trace_payload_mismatch_rejected":return trace_mismatch()
    if name.startswith("stage_payload_") or name=="stage_five_route_payload_orders":return payload(name)
    raise ValueError("unknown_fixed_stage_boundary")
