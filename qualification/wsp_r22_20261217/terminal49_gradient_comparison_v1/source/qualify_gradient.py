"""Constructed boundary qualification for the fixed49 gradient comparison."""
from collections import defaultdict
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import time
import types
import warnings

HERE=Path(__file__).resolve().parent
if sys.flags.optimize:raise RuntimeError("gradient qualification rejects Python -O")
import realize_core as core
import gradient_core as gradient
import gradient_validation as validation
import qualify as fixture
import run_training as runner

def need(ok,message):
    if not ok:raise AssertionError(message)

def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def refused(fn):
    try:fn()
    except (ValueError,OverflowError,FloatingPointError):return
    raise AssertionError("required refusal absent")

def source(theta=None):
    values=[0.0]*4324
    if theta is not None:
        for i,x in zip(core.ALLOWED,theta,strict=True):values[i]=x
    return struct.pack("<4324d",*values)

def h(x=0.0):return [float(x)]+[0.0]*47

def main():
    started=time.monotonic();checks=[]
    def record(name,**x):checks.append({"name":name,"passed":True,**x})
    import numpy as np
    z=[0.0]*49
    boundary=list(z);boundary[0]=4.0
    kept,r=gradient.project(np,core,z,boundary)
    need(kept==boundary and not r["projected"] and r["exact_squared_distance"]=="16",
         "exact radius boundary must remain unchanged")
    outside=list(z);outside[0]=math.nextafter(4.0,math.inf)
    repaired,r=gradient.project(np,core,z,outside)
    need(r["projected"] and gradient.squared_distance(core,z,repaired)<=16,
         "one-ULP outside must be genuinely projected and checked exactly")
    record("exact_ball_identity_and_one_ULP_projection")
    origin=[10.0]+[0.0]*48;outside=[15.0]+[0.0]*48
    chosen,r=gradient.project(np,core,origin,outside)
    need(chosen[0]==14.0 and r["exact_squared_distance"]=="16",
         "projection is centered on original parameters, never zero")
    dense,r=gradient.project(np,core,z,[4.0]*49)
    need(gradient.squared_distance(core,z,dense)<=16
         and r["projected"] and r["adjustments"]<=64,"dense serialized projection")
    record("nonzero_source_center_and_dense49_budget")
    for proposed in ([math.nan]+z[1:],[math.inf]+z[1:],z[:-1]):
        refused(lambda proposed=proposed:gradient.project(np,core,z,proposed))
    with warnings.catch_warnings(record=True) as observed:
        warnings.simplefilter("always")
        refused(lambda:gradient.project(np,core,z,[1e308]+z[1:]))
    record("nonfinite_extent_and_projection_overflow_refused",expected_warnings=len(observed))

    problem=core.prepare([h(1),h(-1)],[5,4],[-0.25]+[0.0]*48)
    A=np.array([[float(x) for x in row] for row in problem["rows"]],dtype="<f8")
    theta=np.array(problem["source"],dtype="<f8")
    loss,g,norm=gradient.loss_gradient(np,A,theta)
    eps=1e-6
    for j in (0,48):
        plus=theta.copy();minus=theta.copy();plus[j]+=eps;minus[j]-=eps
        lp=gradient.loss_gradient(np,A,plus)[0];lm=gradient.loss_gradient(np,A,minus)[0]
        need(abs(float(g[j])-(lp-lm)/(2*eps))<1e-8,"independent central-difference gradient")
    need(loss>0 and norm>0,"nontrivial differentiable active loss")
    record("analytic_gradient_independent_finite_difference")

    problem=core.prepare([h() for _ in range(64)],[5]*64,z);raw=source()
    for method in ("GD","ADAM"):
        trace=[];ck=[];attempt=[]
        out=gradient.fit(np,core,problem,raw,method,emit_step=trace.append,
                         emit_checkpoint=ck.append,emit_attempt=attempt.append)
        need(out["selected_step"]==1 and out["gradient_steps_completed"]==1
             and out["exact_admission"]["accepted"],"first fixed passing checkpoint")
        need(len(trace)==len(ck)==len(attempt)==1
             and out["candidate_sha256"]==hashlib.sha256(core.serialize(raw,out["candidate"])).hexdigest()
             and trace[0]["candidate_sha256"]==out["candidate_sha256"],
             "every committed step binds whole payload and exact selected checkpoint")
        expected=float(core.PROPOSAL_MARGIN)
        if method=="ADAM":expected=(1/32)*expected/(expected+1e-8)
        need(abs(out["candidate"][-1]-expected)<1e-15,"known one-step GD/Adam update")
        need(problem["source"]==z and raw==source(),"each method starts independently from unchanged source")
    record("GD_ADAM_independent_source_and_first_exact_checkpoint",gradient_steps=2)

    problem=core.prepare([h(),h()],[4,5],z)
    for method in ("GD","ADAM"):
        trace=[];ck=[];attempt=[]
        out=gradient.fit(np,core,problem,raw,method,emit_step=trace.append,
                         emit_checkpoint=ck.append,emit_attempt=attempt.append)
        need(out["status"]=="FIXED_STEP_CAP_FINAL_VALID_DIAGNOSTIC"
             and out["selected_step"]==4096 and out["gradient_steps_completed"]==4096,
             "conflicting classes cannot fake a margin success")
        need(len(trace)==len(attempt)==4096 and [x["step"] for x in ck]==list(gradient.CHECKPOINTS),
             "all fixed steps and seven checkpoints retained")
        need(all(x["candidate_sha256"]==hashlib.sha256(raw).hexdigest() for x in trace)
             and not out["exact_admission"]["exact_real_target_pass"],
             "zero-gradient conflict retains true unchanged candidate")
    record("both_methods_fixed4096_cap_no_false_feasibility",gradient_steps=8192,checkpoint_count=14)

    huge=[1e308]*49;problem=core.prepare([[1.0]*48],[4],huge);raw_huge=source(huge)
    trace=[];attempt=[]
    with warnings.catch_warnings(record=True) as observed:
        warnings.simplefilter("always")
        out=gradient.fit(np,core,problem,raw_huge,"GD",emit_step=trace.append,emit_attempt=attempt.append)
    need(out["status"]=="NUMERICAL_TRAINING_FAILURE_LAST_VALID_DIAGNOSTIC"
         and out["gradient_steps_attempted"]==1 and out["gradient_steps_completed"]==0
         and out["candidate"]==huge and len(attempt)==1,
         "nonfinite arithmetic is a retained failure, not restart/retuning")
    record("failed_gradient_attempt_retains_original_valid_iterate",expected_warnings=len(observed))

    projection=fixture.load_original("projection")
    route=fixture.load_original("route_t6")
    ops=fixture.load_original("terminal_substitution")
    objective=fixture.load_original("objective")
    worlds,active,target_records,generated=fixture.constructed_worlds(ops)
    modules={"route_t6":route,"terminal_substitution":ops,"objective":objective,
             "input_binding":types.SimpleNamespace(LAWS=("learned","independent"))}
    target={"actions":active,"full_witness":{"records":target_records,
                                           "gate":objective.summarize_primary(target_records)}}
    for action,bias in ((4,-float(core.MARGIN)),(5,float(core.MARGIN))):
        coordinates=[0.0]*48+[bias];candidate=core.serialize(raw,coordinates)
        cost=defaultdict(int)
        out=validation.evaluate_fixed_candidate(np,candidate,raw,worlds,{},target,core,modules,cost,lambda:None)
        need(out["original64_root_evaluations"]==64
             and cost["candidate_original_root_replays_started"]==64
             and cost["candidate_original_root_replays_completed"]==64,
             "all64 roots run even when target matching fails")
        if action==4:
            need(not out["matches_all_active_targets"]
                 and not out["realizes_common_policy_optimum"]
                 and out["development_gate"]["development_gate"] is False,
                 "mismatched fixed candidate receives honest actual risk/group outcome")
        else:
            need(out["matches_all_active_targets"] and out["realizes_common_policy_optimum"]
                 and out["development_gate"]==target["full_witness"]["gate"],
                 "same target still requires exact original optimum laws")
    record("full15066_physical_rows_and64_roots_on_mismatch_and_match",
           constructed_head_rows=30132,original_law_calls_including_target_fixture=generated+128)

    bad=subprocess.run([sys.executable,"-O",str(HERE/"qualify_gradient.py")],
                       stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=10)
    need(bad.returncode!=0 and b"gradient qualification rejects Python -O" in bad.stderr,
         "optimized assertions cannot fake qualification")
    record("qualification_optimization_mode_refusal")
    hashes={name:hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in runner.CODE_BINDINGS}
    report={"schema":"hepta.wsp.r22.terminal49-gradient.constructed-qualification.v1",
            "status":"PASS","cases":len(checks),"checks":checks,"source_sha256":hashes,
            "scientific_input_files_read":0,"actual_model_calls":0,
            "actual_original_target_or_hidden_read":False,
            "constructed_head_rows":30132,"constructed_original_law_calls":192,
            "constructed_gradient_steps_completed":8194,"gradient_actual_science_started":False,
            "python":sys.version.split()[0],"numpy":np.__version__,
            "original_ROG_binary_profile_claimed":False,"seconds":time.monotonic()-started}
    raw_report=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
    with (HERE/"QUALIFICATION_ATTEMPT_1.json").open("xb") as f:f.write(raw_report);f.flush()
    print(json.dumps({"status":"PASS","cases":len(checks),"qualification":pin(raw_report),
                      "seconds":report["seconds"]},sort_keys=True),flush=True)
if __name__=="__main__":main()
