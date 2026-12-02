"""Small arithmetic/process controls, no checkpoint or model backend."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json
import math
import os
import resource
import tempfile
import time

CPU0=time.process_time()
WALL0=time.monotonic()

import numpy as np
import inputs as inp
import plan_math as pm
import planning
import execution_io as runio
import value_audit

results=[]
def check(name,function):
    function();results.append({"name":name,"pass":True})


def directed_brackets():
    for value in [F(k,3) for k in range(-7,8)]+[F(1,2**1075),-F(1,2**1075)]:
        upper=pm.directed(value,True);lower=pm.directed(value,False)
        assert F(lower)<=value<=F(upper)
        assert F(math.nextafter(upper,-math.inf))<value
        assert F(math.nextafter(lower,math.inf))>value


def influence_choice_and_actual_violation():
    net={"w1":[[0.0]*85 for _ in range(48)],"b1":[0.0]*48,
         "w2":[[0.0]*48 for _ in range(4)],"b2":[0.0]*4}
    net["w2"][0][0]=1.0
    h=np.zeros((2,49));h[:,48]=1
    legal=np.asarray([[True,True,False,False,True,True]]*2)
    row,record=pm.row_interference(h,np.asarray([0.5,-0.25]),legal,net,lambda:None)
    assert row==1 and record["interference_upper_f64_le_hex"]
    data={"legal":legal,"scores":np.zeros((2,6)),"keys":[{"s":0},{"s":1}]}
    candidate=np.zeros((2,6));candidate[0,1]=0.25
    report=planning.actual_beta_zero_influence(data,candidate,{"selected_interference_upper":0.125},type("Budget",(),{"check":lambda self:None})())
    assert not report["pass"] and report["violations"]==1


def proposal_sides():
    net={"b2":[0.0]*4}
    legal=np.asarray([[True,True,False,False,True,True]])
    old=np.asarray([[0.0,0.625,0.,0.,0.5,-0.5]])
    term=np.asarray([[0.0,0.4375,0.,0.,0.5,-0.5]])
    safe=np.asarray([[False,True,False,False,False,False]])
    plan,possible=pm.propose_bias(np.asarray([[0.4375,0.,0.]]),term,old,legal,safe,safe,np.asarray([1]),[{"s":0}],net,lambda:None)
    assert plan["status"]=="ONE_REPRESENTED_BIAS_PROPOSED" and plan["chosen_interval"]=="inner_sufficient"
    assert F(plan["candidate_beta"])>F(1,16)
    actual=term.copy();actual[0,1]=0.4375+float(plan["candidate_beta"])
    actions,report=pm.verify_actual_point(plan,actual,old,legal,safe,safe,possible,1,term)
    assert actions.tolist()==[1] and not report["mathematical_consistency_failure"]
    old=np.asarray([[0.0,0.375,0.,0.,0.5,-0.5]])
    term=np.asarray([[0.0,0.5625,0.,0.,0.5,-0.5]])
    safe=np.asarray([[False,False,False,False,True,False]])
    plan,possible=pm.propose_bias(np.asarray([[0.5625,0.,0.]]),term,old,legal,safe,safe,np.asarray([4]),[{"s":0}],net,lambda:None)
    assert plan["chosen_interval"]=="inner_sufficient" and F(plan["candidate_beta"])<-F(1,16)
    actual=term.copy();actual[0,1]=0.5625+float(plan["candidate_beta"])
    actions,report=pm.verify_actual_point(plan,actual,old,legal,safe,safe,possible,1,term)
    assert actions.tolist()==[4] and not report["mathematical_consistency_failure"]


def compensated_delta():
    rows=[{"state":{"tick":0},"baseline_action":5,"candidate_action":1},
          {"state":{"tick":1},"baseline_action":4,"candidate_action":5}]
    posterior=[(F(7,10),F(7,10)),(F(4,5),F(4,5))]
    branches=[[[[1,(F(1),F(1)),F(1,10)]],[],[]],[[],[],[]]]
    old,new,delta,_,_,_=value_audit.full_values(rows,posterior,branches,lambda:None)
    assert old[0]==(F(2,5),F(2,5)) and new[0]==(F(1,2),F(1,2))
    assert delta==[(F(1,10),F(1,10)),(F(6,5),F(6,5))]
    local=inp.sub(inp.action_value(1,posterior[0],branches[0],old),old[0])
    assert local[1]<0 and delta[0][0]>0


def shared_identity_and_terminal_dependence():
    rows=[{"state":{"tick":0},"baseline_action":5,"candidate_action":5}]
    data=value_audit.full_values(rows,[(F(1,4),F(3,4))],[[[],[],[]]],lambda:None)
    assert data[2]==[(F(0),F(0))]
    rows=[{"state":{"tick":0},"baseline_action":4,"candidate_action":5}]
    data=value_audit.full_values(rows,[(F(3,4),F(7,8))],[[[],[],[]]],lambda:None)
    assert data[2]==[(F(1),F(3,2))]


def signed_zero_and_duplicate_json():
    assert inp.state_key({"x":0.0})!=inp.state_key({"x":-0.0})
    try:inp.loads('{"x":1,"x":2}')
    except AssertionError:pass
    else:raise AssertionError("duplicate key admitted")


def durable_failed_process_cleanup():
    import sys
    with tempfile.TemporaryDirectory() as directory:
        root=Path(directory)
        child0=resource.getrusage(resource.RUSAGE_CHILDREN)
        budget=runio.Budget(time.process_time(),child0,time.monotonic(),10,10)
        invoker=runio.Invoker(root,budget,{},1)
        binary={"path":sys.executable,"sha256":runio.file_hash(sys.executable)}
        try:invoker.invoke("FAIL",binary,["-c","raise SystemExit(7)"],{},{"neural_calls":0},2,4096)
        except RuntimeError:pass
        else:raise AssertionError("nonzero child accepted")
        record=invoker.attempts[0]
        assert record["returncode"]==7 and record["cleanup"]["leader_reaped"]
        assert record["cleanup"]["group_absent"] and not budget.cleanup_unresolved
        assert (root/"native/FAIL.REQUESTED.json").exists() and (root/"native/FAIL.RECEIPT.json").exists()


for name,function in [
    ("directed_exact_brackets_and_subnormal_half",directed_brackets),
    ("influence_choice_and_independent_actual_bound_rejection",influence_choice_and_actual_violation),
    ("both_strict_bias_boundary_directions",proposal_sides),
    ("negative_local_advantage_positive_full_delta",compensated_delta),
    ("shared_posterior_identity_and_signed_terminal_difference",shared_identity_and_terminal_dependence),
    ("signed_zero_state_identity_and_duplicate_keys",signed_zero_and_duplicate_json),
    ("durable_nonzero_process_cleanup",durable_failed_process_cleanup)]:
    check(name,function)
result={"status":"SYNTHETIC_CONTROLS_PASS","controls":results,"model_backend_calls":0,
    "private_checkpoint_reads":0,"private_or_environment_worlds":0,"synthetic_graph_fixtures":3,
    "cpu_seconds":time.process_time()-CPU0,"wall_seconds":time.monotonic()-WALL0,
    "scope":"local source controls only; does not qualify ROG FP/backend or native candidate"}
print(json.dumps(result,indent=2))

