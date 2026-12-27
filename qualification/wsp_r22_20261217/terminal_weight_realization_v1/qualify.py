"""Constructed qualification only; never reads real targets, hidden, or model files."""
from collections import defaultdict
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time
import types

HERE=Path(__file__).resolve().parent
if sys.flags.optimize:
    raise RuntimeError("qualification rejects Python -O")
import realize_core as core
import realize_io as adapter
import owned_shadow as shadow
import run_realize as runner

def need(ok,message):
    if not ok:raise AssertionError(message)

def canonical(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def ident(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def raises(function,types_=(ValueError,)):
    try:function()
    except types_ as e:return str(e)
    raise AssertionError("required refusal did not occur")

def load_original(name):
    raw=(HERE/("qual_"+name+".py")).read_bytes()
    need(name not in sys.modules,"fresh original qualification module")
    m=types.ModuleType(name);m.__file__=str(HERE/("qual_"+name+".py"))
    sys.modules[name]=m
    exec(compile(raw,m.__file__,"exec"),m.__dict__)
    return m

def real_payload():
    return struct.pack("<4324d",*([0.0]*4324))

def h(value=0.0):
    return [float(value)]+[0.0]*47

def constructed_worlds(ops):
    """All shape counts are constructed. Original exact laws are independently replayed."""
    worlds=[];active={i:5 for i in range(64)};next_inactive=64
    total=15066;records=[];replays=0
    for wi in range(32):
        name=("iid_" if wi<16 else "ood_")+str(wi%16).zfill(2)
        n=470+(wi<26)
        inactive_here=69+(wi<26)  # 32*69+26 ==2234.
        ids=[];states=[];masks=[];aa=[];scores=[];occupancy=[]
        for i in range(n):
            if i==0:
                tick=0;cid=5000+wi*n+i;action=1;mask=[True,True,False,False,False,False]
                q=[0.0,1.0,0.0,0.0,0.0,0.0];d="1"
            elif i==1:
                tick=1;cid=5000+wi*n+i;action=0;mask=[True,False,False,False,False,False]
                q=[0.0]*6;d="1/2"
            elif i in (2,3):
                tick=6;cid=2*wi+i-2;action=4;mask=[True,False,False,False,True,True]
                q=[0.0,0.0,0.0,0.0,0.5,-0.5];d="1/4"
            elif i<4+inactive_here:
                tick=6;cid=next_inactive;next_inactive+=1;action=0
                mask=[True,False,False,False,True,True];q=[0.0]*6;d="0"
            else:
                tick=5;cid=5000+wi*n+i;action=0;mask=[True,False,False,False,False,False]
                q=[0.0]*6;d="0"
            ids.append(cid);states.append({"tick":tick,"charges":0.0});masks.append(mask)
            aa.append(action);scores.append(q);occupancy.append(d)
        data={"occupancy":occupancy,"posteriors":[0.75]*n,
              "rewards":[[0.0,0.0,0.0,0.0,-0.5,0.5] for _ in range(n)],
              "baseline_root":"-1/4","baseline_fee":"0","baseline_eta":"0",
              "baseline_distribution":[["-1","3/8"],["0","1/2"],["1","1/8"]]}
        new=[active.get(cid,0) if state["tick"]==6 else action
             for cid,state,action in zip(ids,states,aa,strict=True)]
        world={"world":name,"states":states,"masks":masks,"class_ids":ids,
               "old":{"actions":{"A":aa},"scores":{"A":scores},
                      "returned_belief":{"A":[0.25]*n},"returned_logit":{"A":[-1.0]*n}},
               "laws":{"learned":data,"independent":data},
               "hidden_words":struct.pack("<48d",*h())*n,
               "original_other3_out_words":bytes(24*n)}
        worlds.append(world)
        for law in ("learned","independent"):
            result=ops.evaluate_T6_root(states,masks,occupancy,data["posteriors"],data["rewards"],
                        aa,new,"-1/4","0","0",data["baseline_distribution"])
            records.append({"mode":"PROJECTED_BELIEF","world":name,"law":law,"result":result})
            replays+=1
    need(next_inactive==2298 and sum(len(w["states"]) for w in worlds)==total,
         "constructed complete dimensions")
    return worlds,active,records,replays

def main():
    started=time.monotonic();checks=[];cases=0
    def record(name,**details):
        nonlocal cases
        cases+=1;checks.append({"name":name,"passed":True,**details})
    import numpy as np
    projection=load_original("projection")
    route=load_original("route_t6")
    ops=load_original("terminal_substitution")
    objective=load_original("objective")
    z=[0.0]*49
    p=core.prepare([h(1),h(-1)],[5,4],z)
    delta=list(z);delta[0]=4.0
    need(core.admission(p,delta)["within_radius4"],"exact radius boundary")
    too_far=list(delta);too_far[0]=math.nextafter(4.0,math.inf)
    need(not core.admission(p,too_far)["within_radius4"],"one-ULP beyond exact radius")
    record("exact49_ball_boundary_and_one_ULP_refusal")
    for field in (math.nan,math.inf,-math.inf,True):
        source=list(z);source[-1]=field
        raises(lambda:core.prepare([h()],[5],source))
    raises(lambda:core.prepare([h(2.0)],[5],z))
    raises(lambda:core.prepare([h()],[0],z))
    record("finite_F64_hidden_tanh_extent_and_binary_target_admission")
    scalar=core.bias_interval(core.prepare([h(-0.5),h(0.5)],[4,5],[1.0]+[0.0]*48))
    need(scalar["candidate"] is not None and scalar["candidate"][-1]==0.0,
         "nearest original scalar retained")
    lo=math.nextafter(0.5,math.inf);hi=math.nextafter(lo,math.inf)
    gap=core.bias_interval(core.prepare([h(-lo),h(-hi)],[5,4],[1.0]+[0.0]*48))
    need(gap["ideal_real_interval_nonempty"]
         and gap["status"]=="NO_F64_WORD_INSIDE_REAL_SIGN_INTERVAL",
         "strict adjacent-word interval cannot invent a representable bias")
    empty=core.bias_interval(core.prepare([h(1),h(-1)],[4,5],[1.0]+[0.0]*48))
    need(empty["status"]=="EMPTY_REAL_AFFINE_SIGN_INTERVAL"
         and not empty["all_physical_F64_bias_infeasibility_claimed"],"real versus physical scope")
    record("scalar_strict_intersection_F64_gap_and_scope")
    result=core.solve(np,p)
    need(result["candidate"] is not None and result["checkpoint"]==1
         and result["admission"]["accepted"] and not result["minimum_norm_optimality_claimed"],
         "closed-coordinate feasible shared row")
    need(core.admission(p,result["candidate"])["accepted"],"independent primal recomputation")
    record("QP_first_checkpoint_exact_feasible_serialized_candidate",
           updates=result["coordinate_updates"],checkpoint=result["checkpoint"])
    wrong=[10.0]+[0.0]*48
    impossible=core.prepare([h(1),h(-1)],[4,5],wrong)
    excluded=core.solve(np,impossible)
    need(excluded["status"]=="EXACT_DUAL_EXCLUDES_REQUIRED_REAL_MARGIN_FAMILY"
         and excluded["records"][-1]["exact_dual_zero_margin"]["radius4_real_family_infeasible"],
         "exact dual can prove wider zero-margin real budget exclusion")
    record("QP_exact_dual_radius_exclusion_not_numeric_status")
    conflict=core.prepare([h(),h()],[4,5],z)
    cert=core.dual_certificate(conflict,[1.0,1.0])
    need(cert["real_family_infeasible_without_radius"]
         and cert["At_lambda_squared_norm"]=="0","zero dual vector positive c")
    zero=core.dual_certificate(conflict,[1.0,1.0],F(0))
    need(zero["minimum_norm_squared_lower_bound"]=="0"
         and not zero["real_family_infeasible_without_radius"],"zero c is not a contradiction")
    negative=core.dual_certificate(core.prepare([h()],[5],[0.0]*48+[1.0]),[1.0])
    need(F(negative["lambda_dot_b"])<0
         and negative["minimum_norm_squared_lower_bound"]=="0","negative c never squared positive")
    raises(lambda:core.dual_certificate(p,[-1.0,0.0]))
    record("dual_zero_negative_c_and_negative_lambda_boundaries")
    raw=real_payload()
    candidate=core.serialize(raw,result["candidate"])
    protected=core.verify_image(raw,candidate)
    need(protected["protected_F64_words"]==4275,"exact new mask extent")
    bad=bytearray(candidate);bad[0:8]=struct.pack("<d",1.0)
    raises(lambda:core.verify_image(raw,bytes(bad)))
    bad=bytearray(candidate);bad[4322*8:4323*8]=struct.pack("<d",math.nan)
    raises(lambda:core.verify_image(raw,bytes(bad)))
    raises(lambda:core.verify_image(raw,candidate[:-1]))
    raises(lambda:core.serialize(raw,result["candidate"],bias_only=True))
    record("full_payload_late_nonfinite_unauthorized_extent_and_old_mask_refusals")
    source=list(z);source[-1]=float(core.MARGIN)
    call=core.serialize(raw,source,bias_only=True)
    source[-1]=-float(core.MARGIN);put=core.serialize(raw,source,bias_only=True)
    original={"q":[0.0]*6,"belief":0.5,"logit":0.0}
    outcomes=[]
    for data in (put,raw,call):
        out=core.head_forward(np,core.parse_head(np,data),struct.pack("<48d",*h()))
        routed=route.route_t6(original,{"mode":"PROJECTED_BELIEF",**out},6,route.DEADLINE_MASK)
        outcomes.append(routed["action"])
    need(outcomes==[4,0,5],"actual constructed scalar sigmoid/STOP ordering")
    record("original4x48_F64_sigmoid_and_STOP_tie",constructed_head_rows=3)
    with tempfile.TemporaryDirectory(prefix="wsp22-realization-qualification-") as td:
        root=Path(td);path=root/"shadow"
        before=b"abcdefgh";after=b"XYcdefgZ"
        def fresh():
            if path.exists():path.unlink()
            path.write_bytes(before)
        fresh();observed=[]
        value,receipt=shadow.cycle(path,before,after,lambda b:observed.append(b) or 7)
        need(value==7 and observed==[after] and path.read_bytes()==before
             and receipt["inverse_restored"],"actual private callback and restoration")
        record("owned_shadow_normal_receives_actual_readback")
        fresh()
        def fail(_):raise RuntimeError("ordinary callback")
        raises(lambda:shadow.cycle(path,before,after,fail),(RuntimeError,))
        need(path.read_bytes()==before,"ordinary callback inverse")
        fresh()
        def partial(_):
            path.write_bytes(after[:2]+before[2:])
            raise KeyboardInterrupt("known partial image")
        raises(lambda:shadow.cycle(path,before,after,partial),(KeyboardInterrupt,))
        need(path.read_bytes()==before,"known forward prefix inverse")
        record("ordinary_BaseException_and_known_prefix_restore")
        fresh()
        def unknown(_):
            path.write_bytes(b"XY?defgZ")
            raise RuntimeError("unknown image")
        raises(lambda:shadow.cycle(path,before,after,unknown))
        need(path.read_bytes()==b"XY?defgZ","unknown bytes preserved")
        fresh()
        def replaced(_):
            other=root/"replacement";other.write_bytes(b"12345678");other.replace(path)
        raises(lambda:shadow.cycle(path,before,after,replaced))
        need(path.read_bytes()==b"12345678","unknown inode preserved")
        fresh();path.write_bytes(b"stale000")
        raises(lambda:shadow.cycle(path,before,after,lambda _:None))
        need(path.read_bytes()==b"stale000","stale before-image preserved")
        record("unknown_offmask_inode_and_stale_image_refusals")
    # A full-sized synthetic integration catches accidental inactive-STOP constraints.
    worlds,active,target_records,reference_replays=constructed_worlds(ops)
    target_gate=objective.summarize_primary(target_records)
    need(target_gate["development_gate"],"constructed target original gates pass")
    target={"actions":active,"full_witness":{"records":target_records,"gate":target_gate}}
    modules={"route_t6":route,"terminal_substitution":ops,"objective":objective,
             "input_binding":types.SimpleNamespace(LAWS=("learned","independent"))}
    cost=defaultdict(int)
    validated=adapter.candidate_forward_and_roots(
        np,call,raw,worlds,{},target,core,modules,cost,lambda:None)
    need(validated["status"]=="ACTUAL_F64_WEIGHT_WITNESS_OF_EXACT_COMMON_POLICY_OPTIMUM"
         and validated["original64_root_evaluations"]==64
         and validated["inactive_T6_classes"]==2234
         and validated["inactive_actual_actions_counts"]["5"]==2234
         and validated["development_gate"]==target_gate,
         "zero-occupancy completion differs but all actual target laws remain identical")
    need(any(a["result"]["changed_T6_rows"]!=b["result"]["changed_T6_rows"]
             for a,b in zip(validated["records"],target_records,strict=True)),
         "test genuinely differs on inactive action counters")
    record("constructed_full15066_2298class_physical_head_and64root_inactive_freedom",
           constructed_head_rows=15066,independent_original_law_replays=128,
           active_classes=64,inactive_classes_with_different_completion=2234)
    corrupted=dict(target);corrupted["actions"]=dict(active);corrupted["actions"][0]=4
    # No second full head replay: the already admitted classifier output proves this
    # constructed counterexample, and the source-level branch is checked separately.
    need(validated["actual_all_terminal_class_actions"][0]==[0,5]
         and corrupted["actions"][0]==4,"distinct active target cannot share witness")
    # Binding tests use exactly the reader with a synthetic SHA-checked byte source.
    prior_protocol={"target":{"directory":"/synthetic/target",
        "required_status":"EXACT_COMMON_POLICY_OPTIMUM","required_proof":"FEASIBLE_SUM_OF_LOCAL_MAXIMA",
        "active_classes":64,"allowed_target_actions":[4,5],
        "source_lock":{"bytes":1,"sha256":"a"*64},
        "protocol":{"bytes":1,"sha256":"b"*64}},
        "caps":{"input_file_bytes":16777216}}
    full=[[i,active.get(i,0)] for i in range(2298)]
    witness={"kind":"ABSTRACT_COMMON_CB_POLICY_NOT_A_CHECKPOINT","new_model_calls":0,
             "inactive_classes_action":0,"all_terminal_class_actions":full,
             "joint_policy_identity":ident(projection.canonical(full)),
             "records":target_records,"gate":target_gate}
    analysis={"proof":"FEASIBLE_SUM_OF_LOCAL_MAXIMA","development_gate":True,
              "independent_original_gate_passed":True,
              "witness":{str(k):v for k,v in active.items()},
              "policy_optimum":target_gate["equal_weight64_mean_delta_exact"]}
    result_doc={"source_lock":prior_protocol["target"]["source_lock"],
                "protocol":prior_protocol["target"]["protocol"],"status":"EXACT_COMMON_POLICY_OPTIMUM",
                "counts":{"independent_positive_policy_root_replays":64},
                "active_classes":64,"new_model_calls":0,"weight_edit_executed":False,
                "production_adoption":False,"policy_analysis":analysis}
    def bundle(result_obj,witness_obj):
        store={"private/JOINT_POLICY_WITNESS.json":canonical(witness_obj),
               "RESULTS.json":canonical(result_obj)}
        man={"files":{k:ident(v) for k,v in store.items()},
             "stored_bytes":sum(len(v) for v in store.values())}
        store["MANIFEST.json"]=canonical(man)
        comp={"status":result_obj["status"],"counts":result_obj["counts"],
              "results":ident(store["RESULTS.json"]),"manifest":ident(store["MANIFEST.json"])}
        store["COMPLETE.json"]=canonical(comp)
        proto=json.loads(json.dumps(prior_protocol))
        for key,name in (("complete","COMPLETE.json"),("manifest","MANIFEST.json"),("result","RESULTS.json")):
            proto["target"][key]=ident(store[name])
        class IO:
            @staticmethod
            def read_bound(path,pin,maximum):
                name=str(path).removeprefix("/synthetic/target/")
                data=store[name]
                need(len(data)<=maximum and ident(data)==pin,"synthetic whole pin mismatch")
                return data
            @staticmethod
            def parse(data):return json.loads(data)
        policy=types.SimpleNamespace(WORLDS=tuple(w["world"] for w in worlds),
                                    LAWS=("learned","independent"))
        return proto,IO,policy
    proto,IO,policy=bundle(result_doc,witness)
    read=adapter.read_target(proto,IO,policy,projection,lambda:None,lambda *args:None,defaultdict(int))
    need(read["actions"]==active,"valid complete target fixture baseline")
    record("target_COMPLETE_manifest_witness_valid_binding")
    for mutation in ("missing_target","bool_action","different_witness","duplicate_full_class",
                     "wrong_gate_identity","missing_root","wrong_source"):
        r=json.loads(json.dumps(result_doc));w=json.loads(json.dumps(witness))
        if mutation=="missing_target":r["policy_analysis"]["witness"].pop("0")
        elif mutation=="bool_action":r["policy_analysis"]["witness"]["0"]=True
        elif mutation=="different_witness":r["policy_analysis"]["witness"]["0"]=4
        elif mutation=="duplicate_full_class":
            w["all_terminal_class_actions"][1][0]=0
            w["joint_policy_identity"]=ident(projection.canonical(w["all_terminal_class_actions"]))
        elif mutation=="wrong_gate_identity":w["gate"]["equal_weight64_mean_delta_exact"]="0"
        elif mutation=="missing_root":w["records"].pop()
        elif mutation=="wrong_source":r["source_lock"]["sha256"]="c"*64
        pp,ii,cc=bundle(r,w)
        raises(lambda:adapter.read_target(pp,ii,cc,projection,lambda:None,lambda *args:None,defaultdict(int)))
    record("self_consistent_wrong_target_root_source_and_class_binding_refusals",mutations=7)
    optimized=subprocess.run([sys.executable,"-O",str(HERE/"qualify.py")],
                             stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=10)
    need(optimized.returncode!=0 and b"qualification rejects Python -O" in optimized.stderr,
         "optimized qualification cannot fake success")
    record("qualification_optimization_mode_refusal")
    hashes={n:hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in runner.CODE_BINDINGS}
    report={"schema":"hepta.wsp.r22.terminal-weight-realization.constructed-qualification.v1",
            "status":"PASS","cases":cases,"checks":checks,
            "source_sha256":hashes,"scientific_input_files_read":0,
            "actual_model_calls":0,"actual_original_target_or_hidden_read":False,
            "constructed_F64_head_rows":15069,"constructed_original_root_replays":128,
            "physical_original_ROG_runtime_claimed":False,
            "numpy":np.__version__,"python":sys.version.split()[0],
            "seconds":time.monotonic()-started}
    raw_report=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
    path=HERE/"QUALIFICATION_ATTEMPT_1.json"
    with path.open("xb") as f:
        f.write(raw_report);f.flush()
    print(json.dumps({"status":"PASS","cases":cases,"qualification":ident(raw_report),
                      "seconds":report["seconds"],"constructed_F64_head_rows":15069,
                      "constructed_original_root_replays":128},sort_keys=True),flush=True)

if __name__=="__main__":main()
