"""One pure qualification OR one frozen four-mode actual evaluation; never both in one child."""
from pathlib import Path
from collections import defaultdict
from fractions import Fraction as F
import argparse,hashlib,json,os,resource,signal,struct,sys,time,traceback
from common import need,parse,read,canonical,identity,source_verify,OriginalInputs,Evidence
from limits import PHASES,ZERO_WORK,TOTAL_STATES,THREAD_KEYS
from projection import prepare_parent,verify_prepared,evaluate_head,PARENT,MODES,SHAPES
from cb_audit import CBWordGate,WORLDS,CANDIDATE_MODES
from route_t6 import route_t6
from calibration import calibration
from objective import summarize_primary
from terminal_substitution import evaluate_T6_root
from capture_io import parent,load_world
from input_binding import admit_capture,prepare_law,LAWS
from qualification_gate import qualification_gate
from numeric_profile import numeric_profile
from runtime_binding import verify as verify_runtime_binding

def row_original(old,i):
    return {"q":old["scores"]["A"][i],"belief":old["returned_belief"]["A"][i],
            "logit":old["returned_logit"]["A"][i]}
def lean_result(result):
    return {k:result[k] for k in ("status","baseline_root_exact","candidate_root_exact",
      "delta_primary_exact","risk_delta","changed_T6_rows","changed_reachable_T6_rows",
      "pure_direction_flips","STOP_changes","root_CDF_FSD")}
def main():
    begin=time.monotonic();cpu0=time.process_time();os.umask(0o077)
    sys.set_int_max_str_digits(10000)
    ap=argparse.ArgumentParser();ap.add_argument("--request",required=True)
    ap.add_argument("--request-sha256",required=True);ap.add_argument("--request-bytes",type=int,required=True)
    a=ap.parse_args();request_raw=read(a.request,{"bytes":a.request_bytes,"sha256":a.request_sha256},1024*1024)
    r=parse(request_raw);phase=r["phase"];need(phase in PHASES,"one fixed phase")
    lim=PHASES[phase];need(r["limits"]==lim,"unchanged operational budget")
    here=Path(__file__).resolve().parent
    need(r["source_directory"]==str(here) and r["schema"]=="CB85-Belief-projection-one-phase-request-v1",
         "bound single-phase source")
    need(os.sched_getaffinity(0)=={0},"original CPU affinity")
    resource.setrlimit(resource.RLIMIT_AS,(lim["memory_bytes"],)*2)
    resource.setrlimit(resource.RLIMIT_CPU,(lim["cpu_seconds"],lim["cpu_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024*1024,)*2)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def alarm(*_):raise TimeoutError("frozen child finalization alarm")
    signal.signal(signal.SIGALRM,alarm);signal.alarm(lim["alarm_seconds"])
    def check():
        need(time.monotonic()-begin<=lim["science_seconds"],"frozen scientific wall deadline")
    c=defaultdict(int)
    for k in ZERO_WORK:c[k]=0
    e=None;gate=None;prepared=None;last={"phase":phase,"step":"entry"}
    try:
        source=source_verify(here,r["source_seal"]);check()
        e=Evidence(r["evidence_directory"])
        e.save("STARTED.json",{"phase":phase,"request":identity(request_raw),"source_seal":source,
              "limits":lim,"automatic_adoption":False,"single_attempt":True})
        if phase=="QUALIFY":
            need(not r["dependency_paths"] and "numpy" not in sys.modules,
                 "pure scalar qualification imports no NumPy")
            from qualify import run
            last={"phase":phase,"step":"15 fixed scalar and byte cases"}
            got=run();expected=(here/"QUALIFICATION_EXPECTED.json").read_bytes()
            need(got==parse(expected) and canonical(got)+b"\n"==expected,
                 "exact predeclared 15-case qualification result")
            need("numpy" not in sys.modules,"qualification never imports NumPy")
            c.update(qualification_cases=15,synthetic_T6_terminal_substitution_calls=6,
                     original_input_reads=0,head_forward_calls=0,NumPy_imports=0)
            e.raw("QUALIFICATION.json",expected)
            check();accepted=time.monotonic()-begin
            result={"status":got["status"],"phase":phase,"request":identity(request_raw),
                    "source_seal":source,"counts":dict(c),"scientific_seconds":accepted,
                    "cpu_seconds":time.process_time()-cpu0,"actual_data_evaluation":False}
            e.complete(result);print(json.dumps({"status":result["status"],"counts":dict(c)}),flush=True)
            return
        last={"phase":phase,"step":"earlier qualification and runtime admission"}
        e.save("QUALIFICATION_ADMISSION.json",qualification_gate(r,here))
        binding=parse((here/"RUNTIME_BINDING.json").read_bytes())
        e.save("RUNTIME_ADMISSION.json",verify_runtime_binding(here,r,c))
        pins=parse((here/"INPUT_PINS.json").read_bytes())
        paths=parse((here/"ROLE_PATHS.json").read_bytes())
        risk_authority=parse((here/"RISK_PATH_AUTHORITY.json").read_bytes())
        need(len(risk_authority["paths"])==64 and all(paths[k]==v for k,v in risk_authority["paths"].items()),
             "root-verified actual RISK path authority")
        need(pins["world_order"]==list(WORLDS) and pins["total_states"]==TOTAL_STATES
             and pins["summary"]=={"roles":302,"bytes":202684069},"fixed complete original workload")
        last={"phase":phase,"step":"all 302 original input SHA admissions"}
        reader=OriginalInputs(paths,pins,c,check)
        hrows,xrows,admission=admit_capture(reader,pins,here,binding)
        e.save("ORIGINAL_INPUT_ADMISSION.json",admission)
        model=parent(reader.take("parent_gzip",False),PARENT,c)
        import numpy as np
        before=numeric_profile(np,binding["numeric_profile"])
        e.save("NUMERIC_PROFILE_BEFORE.json",before)
        prepared=prepare_parent(np,model)
        e.save("BRANCH_PREPARATION.json",prepared["receipt"])
        for kind in ("reference","projected"):
            blob=b"".join(prepared[kind][k].tobytes(order="C") for k in SHAPES)
            need(len(blob)==34592,"exact standalone branch storage")
            e.raw("private/"+kind+"_HEAD.f64",blob)
        gate=CBWordGate();worlds=[];records=[];baseline_refs=[]
        for world in WORLDS:
            check();last={"phase":phase,"step":"original control and root reconstruction","world":world}
            x,old,summary=load_world(reader,world,c,check);n=len(x["states"])
            hraw=reader.take(world+"/H49",False);xraw=reader.take(world+"/X85",False)
            need(len(hraw)==n*392 and len(xraw)==n*680
                 and hrows[world]["H_shape"]==[n,49] and hrows[world]["H_dtype"]=="<f8"
                 and xrows[world]["states"]==n
                 and hrows[world]["state_order_sha256"]==summary["state_order_sha256"]==
                     xrows[world]["state_order_sha256"],"complete original X/H/state row alignment")
            control_h=hashlib.sha256();control_q=hashlib.sha256();control_a=hashlib.sha256()
            for i,state in enumerate(x["states"]):
                if i%16==0:check()
                last={"phase":phase,"step":"FORK_IDENTITY","world":world,"row":i}
                raw=xraw[i*680:(i+1)*680]
                gate.add_input(world,i,x["public"],state,raw)
                c["head_forward_calls"]+=1;c["reference_head_calls"]+=1;c["head_MatMult_calls"]+=2
                need(c["reference_head_calls"]<=TOTAL_STATES,"fixed identity call cap")
                got=evaluate_head(np,prepared,raw,"FORK_IDENTITY")
                q=row_original(old,i)
                receipt=gate.add_identity_control(world,i,got,q["q"],q["belief"],q["logit"],
                                                 hraw[i*392:(i+1)*392])
                c["identity_control_words"]+=receipt["total_words"]
                routed=route_t6(q,got,state["tick"],x["masks"][i])
                qb=struct.pack("<6d",*routed["scores"])
                need(qb==struct.pack("<6d",*q["q"]) and
                     routed["action"]==old["actions"]["A"][i],"identity T6 route equals all original A words")
                control_h.update(got["hidden48_words"]+struct.pack("<d",1.0))
                control_q.update(qb);control_a.update(struct.pack("<q",routed["action"]))
                c["identity_route_rows"]+=1
            need(control_h.hexdigest()==pins["roles"][world+"/H49"]["sha256"]
                 and control_q.hexdigest()==summary["full_forward"]["scores_sha256"]["A"]
                 and control_a.hexdigest()==summary["full_forward"]["actions_sha256"]["A"],
                 "complete identity head/route world digests")
            laws={};ticks=[s["tick"] for s in x["states"]]
            for law in LAWS:
                last={"phase":phase,"step":"original A root-CDF exact reconstruction","world":world,"law":law}
                data,result=prepare_law(reader,world,law,x,old,summary,c,check)
                c["calibration_calls"]+=1
                cal=calibration(old["returned_belief"]["A"],old["returned_belief"]["A"],
                                data["posteriors"],data["occupancy"],ticks)
                name="roots/"+world+"_"+law+"_FORK_IDENTITY.json"
                pin=e.save(name,{"mode":"FORK_IDENTITY","world":world,"law":law,
                  "terminal_substitution":result,"calibration":cal,
                  "source_roles":{k:pins["roles"][world+"/"+law+"/"+k] for k in ("VALUES","RISK")}})
                records.append({"mode":"FORK_IDENTITY","world":world,"law":law,
                                "result":lean_result(result),"artifact":{"path":name,**pin}})
                baseline_refs.append({"world":world,"law":law,"path":name,**pin})
                laws[law]=data
            # Original raw edges and other historical arms are never passed to a branch.
            slim_old={"scores":{"A":old["scores"]["A"]},"actions":{"A":old["actions"]["A"]},
                      "returned_belief":{"A":old["returned_belief"]["A"]},
                      "returned_logit":{"A":old["returned_logit"]["A"]}}
            worlds.append({"world":world,"states":x["states"],"masks":x["masks"],
                           "old":slim_old,"xraw":xraw,"laws":laws,"ticks":ticks,"outputs":{}})
            c["control_worlds_completed"]+=1
            del x,old,summary,hraw
        reader.finish(pins)
        need(c["reference_head_calls"]==TOTAL_STATES and c["identity_control_words"]==858762
             and c["baseline_root_reconstructions_completed"]==64
             and c["head_forward_calls"]==TOTAL_STATES,
             "all reference rows and 64 exact A root laws before any candidate")
        # Persist a failed projected-input gate before seal() can reject it.
        e.save("CB_INPUT_DIAGNOSTIC.json",{"rows":len(gate.members),"classes":len(gate.classes),
          "membership_SHA256":gate.ledger.hexdigest(),"violations":gate.input_violations,
          "candidate_calls_so_far":c["candidate_head_calls"]})
        e.save("CB_INPUT_AND_IDENTITY_GATE.json",gate.seal())
        e.save("BASELINE_ROOT_GATE.json",{"status":"ALL64_ORIGINAL_A_ROOT_CDFS_EXACTLY_RECONSTRUCTED",
          "roots":baseline_refs,"candidate_head_calls_before_gate":0,
          "baseline_root_reconstructions":64,"new_value_or_risk_DP":0})
        check()
        for item in worlds:
            world=item["world"];old=item["old"];n=len(item["states"])
            for mode in CANDIDATE_MODES:
                hp=bytearray();bp=bytearray();rp=bytearray();ap=bytearray();pvec=[];avec=[]
                for i,state in enumerate(item["states"]):
                    if i%16==0:check()
                    last={"phase":phase,"step":mode,"world":world,"row":i}
                    c["head_forward_calls"]+=1;c["candidate_head_calls"]+=1;c["head_MatMult_calls"]+=2
                    c[mode+"_head_calls"]+=1
                    need(c["head_forward_calls"]<=60264 and c[mode+"_head_calls"]<=TOTAL_STATES,
                         "fixed four-mode head call caps")
                    got=evaluate_head(np,prepared,item["xraw"][i*680:(i+1)*680],mode)
                    gate.add_output(mode,world,i,got)
                    routed=route_t6(row_original(old,i),got,state["tick"],item["masks"][i])
                    need(routed["original_action"]==old["actions"]["A"][i],"same original routed action source")
                    hp.extend(got["hidden48_words"])
                    bp.extend(struct.pack("<2d",got["belief"],got["logit"]))
                    rp.extend(struct.pack("<8d",*routed["scores"],routed["routed_belief"],routed["routed_logit"]))
                    ap.extend(struct.pack("<q",routed["action"]))
                    pvec.append(got["belief"]);avec.append(routed["action"])
                    c["candidate_route_rows"]+=1;c["Q_STOP_preserved_rows"]+=1
                    c["T6_terminal_antisymmetry_rows"]+=state["tick"]==6
                    c["prefix_entire_score_action_preserved_rows"]+=state["tick"]!=6
                prefix="private/"+world+"/"+mode
                artifacts={"hidden48":e.raw(prefix+".hidden48.f64",bytes(hp)),
                           "branch_p_z":e.raw(prefix+".branch_p_z.f64",bytes(bp)),
                           "routed_q6_p_z":e.raw(prefix+".routed_q6_p_z.f64",bytes(rp)),
                           "actions":e.raw(prefix+".actions.i64",bytes(ap))}
                item["outputs"][mode]={"belief":pvec,"actions":avec,"artifacts":artifacts}
            item.pop("xraw");c["candidate_worlds_completed"]+=1
        cbreport=gate.finish();e.save("CB_OUTPUT_AUDIT.json",cbreport)
        check()
        law_conflicts=[]
        for item in worlds:
            world=item["world"];old=item["old"];n=len(item["states"])
            learned=item["laws"]["learned"]["posteriors"]
            independent=item["laws"]["independent"]["posteriors"]
            conflict=[F(float(a))!=F(float(b)) for a,b in zip(learned,independent,strict=True)]
            opposite=[(F(float(a))>F(1,2) and F(float(b))<F(1,2)) or
                      (F(float(a))<F(1,2) and F(float(b))>F(1,2))
                      for a,b in zip(learned,independent,strict=True)]
            law_conflicts.append({"world":world,"states":n,
              "different_fixed_law_posterior_rows":sum(conflict),
              "opposite_strict_optimal_terminal_directions":sum(opposite),
              "T6_opposite_strict_optimal_terminal_directions":sum(v and t==6 for v,t in zip(opposite,item["ticks"],strict=True)),
              "diagnostic_only_not_a_network_or_policy_input":True})
            for mode in CANDIDATE_MODES:
                out=item["outputs"][mode]
                for law in LAWS:
                    check();last={"phase":phase,"step":"fixed T6 root evaluation","world":world,"mode":mode,"law":law}
                    data=item["laws"][law]
                    c["candidate_terminal_substitutions_started"]+=1
                    result=evaluate_T6_root(item["states"],item["masks"],data["occupancy"],
                       data["posteriors"],data["rewards"],old["actions"]["A"],out["actions"],
                       data["baseline_root"],data["baseline_fee"],data["baseline_eta"],
                       data["baseline_distribution"])
                    c["candidate_terminal_substitutions_completed"]+=1;c["calibration_calls"]+=1
                    cal=calibration(old["returned_belief"]["A"],out["belief"],data["posteriors"],
                                    data["occupancy"],item["ticks"])
                    name="roots/"+world+"_"+law+"_"+mode+".json"
                    pin=e.save(name,{"mode":mode,"world":world,"law":law,
                       "terminal_substitution":result,"calibration":cal,"forward_artifacts":out["artifacts"],
                       "source_roles":{k:pins["roles"][world+"/"+law+"/"+k] for k in ("VALUES","RISK")}})
                    records.append({"mode":mode,"world":world,"law":law,"result":lean_result(result),
                                    "artifact":{"path":name,**pin}})
        need(len(records)==256 and c["candidate_terminal_substitutions_completed"]==192
             and c["baseline_root_reconstructions_completed"]==64 and c["calibration_calls"]==256,
             "all fixed four-mode 64-root evaluations")
        objective=summarize_primary([x for x in records if x["mode"]=="PROJECTED_BELIEF"])
        e.save("OBJECTIVE_GATE.json",objective);e.save("TWO_LAW_IDENTIFIABILITY_DIAGNOSTIC.json",law_conflicts)
        verify_prepared(prepared)
        need(identity(canonical(model))==PARENT,"full original parent unchanged after every branch")
        after=numeric_profile(np,binding["numeric_profile"])
        need(after==before,"same full actual numeric profile before and after")
        e.save("NUMERIC_PROFILE_AFTER.json",after)
        need(source_verify(here,r["source_seal"])==source,"all source bytes still unchanged")
        need(c["head_forward_calls"]==60264 and c["reference_head_calls"]==15066
             and c["candidate_head_calls"]==45198 and c["head_MatMult_calls"]==120528
             and c["candidate_route_rows"]==c["Q_STOP_preserved_rows"]==45198
             and c["prefix_entire_score_action_preserved_rows"]+c["T6_terminal_antisymmetry_rows"]==45198
             and all(c[m+"_head_calls"]==TOTAL_STATES for m in CANDIDATE_MODES)
             and all(c[k]==0 for k in ZERO_WORK),"complete fixed work and zero forbidden work")
        check();accepted=time.monotonic()-begin
        result={"status":"COMPLETE_FIXED_CB85_BELIEF_T6_FOUR_MODE_EVALUATION","phase":phase,
          "request":identity(request_raw),"source_seal":source,"counts":dict(c),
          "scientific_seconds":accepted,"cpu_seconds":time.process_time()-cpu0,
          "input_binding":pins["summary"],"primary_mode":"PROJECTED_BELIEF",
          "development_gate":objective["development_gate"],"objective":objective,
          "records":records,"CB_word_audit":cbreport,"branch_preparation":prepared["receipt"],
          "all_modes_kept_no_selection":True,"all_roots_reconstructed_without_DP":True,
          "all_source_and_parent_words_preserved":True,"automatic_adoption":False,
          "rollback":"No production model or graph was modified; discard the independent branch as one unit.",
          "claim_scope":"Independent Belief subcircuit plus T6 routing on exposed original32 worlds and two fixed laws; no complete-network one-word edit, no all-state routed Belief repair, no training comparison."}
        e.complete(result);print(json.dumps({"status":result["status"],
          "development_gate":objective["development_gate"],"counts":dict(c)}),flush=True)
    except BaseException as exc:
        if e is not None:
            failure={"status":"FAILED_OR_INDETERMINATE_SINGLE_ATTEMPT","phase":phase,
              "request":identity(request_raw),"last":last,"counts":dict(c),
              "error_type":type(exc).__name__,"error":str(exc),
              "traceback":traceback.format_exc()[-16384:],
              "partial_artifacts_retained":True,"no_retry":True,"automatic_adoption":False}
            if gate is not None:
                failure["CB_progress"]={"input_rows":len(gate.members),"classes":len(gate.classes),
                  "control_rows":len(gate.controls),"candidate_rows":gate.output_count,
                  "input_violation_count":len(gate.input_violations)}
            try:e.save("FAILURE.json",failure)
            except BaseException:pass
        raise
    finally:signal.alarm(0)
if __name__=="__main__":main()
