"""One new training-only proposal; test labels never enter target/LP/selection."""
from pathlib import Path
import hashlib,json,math,os,resource,struct,sys,time,traceback,types

def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def need(ok,why):
    if not ok:raise ValueError(why)
def source_module(name,item):
    raw=Path(item["path"]).read_bytes()
    need(pin(raw)=={k:item[k] for k in ("bytes","sha256")},"source identity "+name)
    m=types.ModuleType(name);m.__file__=item["path"];m.__package__=""
    sys.modules[name]=m;exec(compile(raw,item["path"],"exec"),m.__dict__)
    return m
def json_safe(value):
    # Preserve nonfinite raw solver returns rather than lose the failure record.
    if isinstance(value,float) and not math.isfinite(value):
        return {"nonfinite_binary64_le":struct.pack("<d",value).hex()}
    if isinstance(value,dict):return {str(k):json_safe(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [json_safe(v) for v in value]
    return value
def network_guard():
    denied=[]
    def hook(event,args):
        if event.startswith("socket.") or event in ("subprocess.Popen","os.system","os.fork","os.forkpty",
                  "os.posix_spawn","os.posix_spawnp","os.exec"):
            denied.append({"event":event,"scope":"forbidden process/network"})
            raise PermissionError("no process/network in edit child")
    sys.addaudithook(hook);return denied

def experiment(np,author,core,binder,p,raw,e,count,observe,budget):
    base,X,y,ids=binder.bind(np,author,raw,p,count)
    e.json("INPUT_BINDING.json",{"original_run_failed":True,"new_objective":p["objective_key"],
        "original_archive":p["original_archive"],"baseline_npz":pin(raw["baseline_npz"]),
        "baseline_parameters":pin(raw["baseline_parameters"]),"train_rows":32,"test_rows":2172,
        "test_values_not_decoded_for_proposal":True,"source_commit":p["source_commit"]})
    observe();budget()
    captured=[]
    code=author.MLP.hidden.__code__
    def observer(frame,event,arg):
        if frame.f_code is code and event=="return":
            need(isinstance(arg,list) and len(arg)==2 and arg[0].shape==(32,18),
                 "same-call original hidden return")
            captured.append(arg[0].astype("<f8",copy=False).tobytes())
    need(sys.getprofile() is None,"no existing profile hook")
    count["baseline_train_forward_intents"]=1
    e.event("BASELINE_TRAIN_FORWARD_ENTER",rows=32)
    sys.setprofile(observer)
    try:old_logits=base.forward(X)
    finally:sys.setprofile(None)
    count["baseline_train_forward_returns"]=1;count["logical_forward_rows"]+=32
    need(len(captured)==1 and old_logits.shape==(32,2) and np.isfinite(old_logits).all(),"one finite baseline forward")
    h=np.frombuffer(captured[0],dtype="<f8").reshape(32,18)
    need(np.isfinite(h).all() and (h>=0).all(),"saved same-call H1")
    e.put("BASELINE_TRAIN_H1.f64le",captured[0])
    e.put("BASELINE_TRAIN_LOGITS.f64le",old_logits.astype("<f8",copy=False).tobytes())
    e.event("BASELINE_TRAIN_FORWARD_RETURN",H1_bytes=len(captured[0]),rows=32)
    observe();budget()
    snapshot_count=0;last_record={}
    def sink(phase,record):
        nonlocal snapshot_count,last_record
        need(type(phase) is str and phase.replace("_","").isalnum(),"phase label")
        need(snapshot_count<12,"finite snapshot count")
        name="LP_%02d_%s.json"%(snapshot_count,phase)
        e.json(name,json_safe(record))
        snapshot_count+=1;last_record=record
        for k in ("solver_calls","solver_returns","rn32_calls","rn32_returns"):
            count[k]=int(record[k])
        count["RN32_values_returned"]=19 if count["rn32_returns"] else 0
        if record.get("stored",{}).get("fraction_residuals_evaluated"):
            count["exact_LP_residual_rows"]=len(record["stored"]["exact_constraint_residuals"])
        e.event(phase,solver_calls=count["solver_calls"],solver_returns=count["solver_returns"],
                rn32_calls=count["rn32_calls"],rn32_returns=count["rn32_returns"])
    count["propose_call_intents"]=1
    proposal,record=core.propose(h,old_logits,y,record_sink=sink)
    count["propose_call_returns"]=1
    e.json("PROPOSAL_FINAL_RECORD.json",json_safe(record))
    budget();observe()
    if proposal is None:
        return {"status":record["status"],"candidate_accepted":False,
                "candidate_created":False,"test_performed":False,"solver_status_is_not_exact_infeasibility":True}
    words=proposal["incoming_f32_words"]
    need(list(words)==record["stored"]["incoming_f32_words"] and len(words)==19,
         "unique storage words bound to durable proposal")
    W,b=core.patch_arrays(base.W,base.b,proposal)
    candidate=author.MLP(W,b,act=base.act,units=base.units)
    candidate.validate(10,2,max_hidden=18,max_layers=2)
    # Freeze first, then re-open exactly this candidate for all actual gates.
    path=e.path("CANDIDATE.npz");need(not path.exists(),"single create-only candidate")
    candidate.save(path);e.adopt("CANDIDATE.npz")
    count["candidate_serializations"]=1
    loaded=author.MLP.load(path);count["candidate_readbacks"]=1
    raw_words=binder.model_words(loaded)
    need(raw_words==binder.model_words(candidate),"all368 serialized parameter words")
    e.put("CANDIDATE_PARAMETERS.f64le",raw_words)
    support=binder.support_unchanged(np,base,loaded,count)
    e.json("NONEDITED347_WORD_GATE.json",support)
    e.event("CANDIDATE_FROZEN",npz=e.files["CANDIDATE.npz"],parameters=pin(raw_words))
    if not support["passed"]:
        return {"status":"FULL_NONEDIT_SUPPORT_REJECTED","candidate_accepted":False,
                "candidate_created":True,"test_performed":False,"support":support}
    budget();observe()
    count["candidate_train_forward_intents"]=1
    e.event("CANDIDATE_TRAIN_FORWARD_ENTER",rows=32)
    new_logits=loaded.forward(X)
    count["candidate_train_forward_returns"]=1;count["logical_forward_rows"]+=32
    e.put("CANDIDATE_TRAIN_LOGITS.f64le",new_logits.astype("<f8",copy=False).tobytes())
    count["actual_training_gate_calls"]=1
    gate=core.gate_actual(base.W,base.b,loaded.W,loaded.b,old_logits,new_logits,y,record["target"],
                         stored_incoming_f32_words=words)
    count["actual_gate_parameter_words_compared"]=gate["compared_parameter_words"]
    count["gate_extra_F32_conversions"]=gate["gate_f32_conversions"]
    e.json("ACTUAL_TRAIN32_GATE.json",json_safe(gate))
    e.event("CANDIDATE_TRAIN_GATE_RETURN",accepted=gate["accepted"])
    target=record["target"]
    report={"candidate_created":True,"candidate_accepted":gate["accepted"],"target_train_index":target,
            "target_original_row_id":ids["train_row_ids"][target],"train_gate":gate,
            "stored_exact_LP_constraints_all_nonnegative":record["stored"]["all_lp_constraints_after_rounding"],
            "stored_exact_LP_negative_rows":record["stored"]["negative_constraints"],
            "LP_residuals_and_actual_classification_are_distinct":True,"test_performed":False,
            "candidate_npz":e.files["CANDIDATE.npz"],"candidate_parameters":pin(raw_words)}
    if not gate["accepted"]:
        report["status"]="ONE_CANDIDATE_REJECTED_BY_ACTUAL_TRAINING_GATE"
        return report
    # Both fixed local test forwards are after candidate freeze and the full training gate.
    budget();observe()
    Xt=np.frombuffer(raw["test_X"],dtype="<f8").reshape(2172,10)
    yt=np.frombuffer(raw["test_y"],dtype="<i8")
    historical_pred=np.frombuffer(raw["baseline_test_predictions"],dtype="<i8")
    need(np.isfinite(Xt).all() and np.isin(yt,[0,1]).all() and np.isin(historical_pred,[0,1]).all(),
         "fixed complete test arrays")
    count["test_input_F64_words_decoded"]=21720;count["test_labels_decoded"]=2172
    count["saved_baseline_test_prediction_words_decoded"]=2172
    need(binder.model_words(base)==raw["baseline_parameters"],"A still exact before local test")
    count["baseline_test_forward_intents"]=1
    e.event("BASELINE_LOCAL_TEST_FORWARD_ENTER",rows=2172)
    local_baseline_logits=base.forward(Xt)
    count["baseline_test_forward_returns"]=1;count["logical_forward_rows"]+=2172
    need(local_baseline_logits.shape==(2172,2) and np.isfinite(local_baseline_logits).all(),
         "complete finite local baseline test logits")
    old_pred=local_baseline_logits.argmax(axis=1)
    local_raw=local_baseline_logits.astype("<f8",copy=False).tobytes()
    e.put("LOCAL_BASELINE_TEST_LOGITS.f64le",local_raw)
    e.put("LOCAL_BASELINE_TEST_PREDICTIONS.i64le",old_pred.astype("<i8").tobytes())
    old_words=np.frombuffer(raw["baseline_test_logits"],dtype="<u8")
    new_words=np.frombuffer(local_raw,dtype="<u8")
    historical_check={"all_logit_bytes_identical":local_raw==raw["baseline_test_logits"],
        "different_logit_word_indices":np.flatnonzero(old_words!=new_words).tolist(),
        "different_prediction_indices":np.flatnonzero(old_pred!=historical_pred).tolist(),
        "source":"original ROG A is historical only; paired baseline is this local A"}
    e.json("HISTORICAL_ROG_VS_LOCAL_A_TEST.json",historical_check)
    e.event("BASELINE_LOCAL_TEST_FORWARD_RETURN",rows=2172)
    budget();observe()
    count["candidate_test_forward_intents"]=1
    e.event("CANDIDATE_TEST_FORWARD_ENTER",rows=2172)
    logits=loaded.forward(Xt)
    count["candidate_test_forward_returns"]=1;count["logical_forward_rows"]+=2172
    need(logits.shape==(2172,2) and np.isfinite(logits).all(),"complete finite candidate test logits")
    pred=logits.argmax(axis=1)
    e.put("CANDIDATE_TEST_LOGITS.f64le",logits.astype("<f8",copy=False).tobytes())
    e.put("CANDIDATE_TEST_PREDICTIONS.i64le",pred.astype("<i8").tobytes())
    confusion=[[0,0],[0,0]];base_confusion=[[0,0],[0,0]];rows=[];gains=[];regressions=[]
    for j in range(2172):
        truth,old,new=int(yt[j]),int(old_pred[j]),int(pred[j])
        confusion[truth][new]+=1
        base_confusion[truth][old]+=1
        row={"test_index":j,"original_row_id":ids["test_row_ids"][j],
             "label":truth,"local_baseline_prediction":old,"candidate_prediction":new,
             "historical_ROG_baseline_prediction":int(historical_pred[j]),
             "baseline_correct":old==truth,"candidate_correct":new==truth}
        rows.append(row)
        if old==truth and new!=truth:regressions.append(j)
        if old!=truth and new==truth:gains.append(j)
    count["test_paired_rows_compared"]=2172
    correct=confusion[0][0]+confusion[1][1]
    balanced=sum(confusion[k][k]/sum(confusion[k]) for k in (0,1))/2
    e.put("ALL_TEST_PAIRED_ROWS.jsonl",b"".join((json.dumps(x,sort_keys=True)+"\n").encode() for x in rows))
    test={"accuracy":correct/2172,"balanced_accuracy":balanced,"correct":correct,"n_test":2172,
          "confusion":confusion,"regression_indices":regressions,"gain_indices":gains,
          "all_paired_rows_saved":True,"test_used_for_selection":False,
          "baseline_reference":"new complete local A test, same runtime and fixed test rows",
          "local_baseline_confusion":base_confusion,
          "local_baseline_accuracy":sum(base_confusion[k][k] for k in (0,1))/2172,
          "local_baseline_balanced_accuracy":sum(base_confusion[k][k]/sum(base_confusion[k]) for k in (0,1))/2,
          "local_baseline_test_used_for_selection":False,
          "historical_ROG_comparison":historical_check}
    e.json("TEST_PAIRED_REPORT.json",test)
    e.event("CANDIDATE_TEST_FORWARD_RETURN",rows=2172,correct=correct)
    report.update(status="ONE_EDIT_ACCEPTED_TRAIN32_TEST_REPORTED",test_performed=True,test_report=test)
    return report

def main():
    t0=time.monotonic();c0=time.process_time()
    pp=Path(sys.argv[1]);pr=pp.read_bytes()
    need(hashlib.sha256(pr).hexdigest()==sys.argv[2],"protocol digest")
    p=json.loads(pr)
    count={k:0 for k in ("baseline_train_forward_intents","baseline_train_forward_returns",
       "candidate_train_forward_intents","candidate_train_forward_returns",
       "baseline_test_forward_intents","baseline_test_forward_returns",
       "candidate_test_forward_intents","candidate_test_forward_returns","logical_forward_rows",
       "propose_call_intents","propose_call_returns","solver_calls","solver_returns",
       "rn32_calls","rn32_returns","RN32_values_returned","exact_LP_residual_rows",
       "candidate_serializations","candidate_readbacks","actual_training_gate_calls",
       "actual_gate_parameter_words_compared","gate_extra_F32_conversions",
       "LLM_calls","Torch_imports","backward_calls","training_optimizer_steps","automatic_retries")}
    evidence=source_module("edit_evidence",p["sources"]["edit_evidence"])
    e=evidence.Evidence(p["scientific_output"],count)
    result={"schema":"unused-unit-one-edit-actual-v1","objective_key":p["objective_key"],
            "status":"ENTERED_NO_RESULT","execution_completed":False,"candidate_accepted":False,
            "original_three_arm_qualification":"FAILED_EXIT2_UNCHANGED"}
    denied=network_guard();file_denied=[];runtime=None
    try:
        e.event("WORKER_ENTER",new_scientific_execution=True)
        runtime=source_module("lp_runtime",p["sources"]["lp_runtime"])
        profile=json.loads(runtime.read_bound(p["runtime_profile"]))
        inventory=json.loads(runtime.read_bound(p["runtime_inventory"]))
        observe,recheck,libc=runtime.environment(profile,inventory,count)
        snapshots=[observe()]
        np,linprog,loaded=runtime.import_numeric(profile,inventory,libc)
        # The declared bootstrap imports are pinned before and after. No Torch import.
        need("torch" not in sys.modules,"Torch not part of this experiment")
        modules={k:source_module(k,p["sources"][k]) for k in
                 ("author_net","unused_unit_core","bind_saved_A")}
        need(modules["unused_unit_core"].DESIGN_SHA256==p["design"]["sha256"],"reviewed V2 design identity")
        runtime.read_bound(p["design"])
        e.json("RUNTIME_BEFORE.json",loaded())
        allowed={item["path"] for item in p["closure"].values()}|{str(pp)}
        current_maps=os.path.realpath("/proc/self/maps")
        need(current_maps=="/proc/%d/maps"%os.getpid(),"current PID maps alias only")
        allowed.add(current_maps)
        e.json("PROC_MAPS_CALLER_BINDING.json",{"literal":"/proc/self/maps",
            "resolved_current_process":current_maps,"whole_proc_directory_allowed":False,
            "runtime_source_changed":False})
        file_denied=runtime.install_audit(allowed,Path(p["scientific_output"]),inventory["files"])
        def budget():
            need(time.process_time()-c0<=p["limits"]["cooperative_cpu_seconds"],"cooperative CPU budget")
            need(time.monotonic()-t0<=p["limits"]["cooperative_wall_seconds"],"cooperative wall budget")
        def boundary():
            row=observe();snapshots.append(row);return row
        raw={role:runtime.read_bound(item) for role,item in p["inputs"].items()}
        result.update(experiment(np,modules["author_net"],modules["unused_unit_core"],
                                 modules["bind_saved_A"],p,raw,e,count,boundary,budget))
        budget();boundary()
        e.json("RUNTIME_AFTER.json",loaded())
        recheck()
        for item in p["closure"].values():runtime.read_bound(item)
        need(not denied and not file_denied,"zero process/network/file audit denials")
        need(count["baseline_train_forward_returns"]==1 and count["solver_calls"]<=1 and
             count["rn32_calls"]<=1 and count["candidate_train_forward_returns"]<=1 and
             count["baseline_test_forward_returns"]<=1 and count["candidate_test_forward_returns"]<=1
             and count["logical_forward_rows"]<=4408,
             "fixed total scientific call bounds")
        need(not count["candidate_test_forward_returns"] or result["candidate_accepted"],
             "test only after actual training gate")
        need(count["baseline_test_forward_returns"]==count["candidate_test_forward_returns"],
             "complete paired local test if any")
        result["execution_completed"]=True
        result["fenv_snapshots"]=snapshots
    except BaseException as exc:
        sys.setprofile(None)
        result.update(status="EDIT_EXECUTION_FAILED_OR_INCOMPLETE",error={"type":type(exc).__name__,
                      "message":str(exc),"traceback":traceback.format_exc()})
    result["counts"]=dict(count);result["network_denials"]=denied;result["file_denials"]=file_denied
    result["worker_cpu_increment"]=time.process_time()-c0;result["worker_wall_seconds"]=time.monotonic()-t0
    result["worker_rusage_snapshot"]={"user_seconds":resource.getrusage(resource.RUSAGE_SELF).ru_utime,
                   "system_seconds":resource.getrusage(resource.RUSAGE_SELF).ru_stime,
                   "maxrss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    try:
        e.json("RESULT.json",json_safe(result));e.finish()
    except BaseException as exc:
        print("evidence_finish_failed: "+repr(exc),file=sys.stderr,flush=True)
        return 2
    print(json.dumps({"status":result["status"],"execution_completed":result["execution_completed"],
                      "candidate_accepted":result["candidate_accepted"]}),flush=True)
    return 0 if result["execution_completed"] else 2
if __name__=="__main__":sys.exit(main())

