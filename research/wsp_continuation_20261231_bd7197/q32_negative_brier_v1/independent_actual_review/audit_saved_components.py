"""Saved-output identity and inventory audit only. Never imports target modules."""
from pathlib import Path
from collections import Counter
import hashlib,json,os,stat,resource,signal,time

BASE=Path("/dev/shm/bd719729_wsp")
OUT=BASE/"component_saved_actual_reviews_v1"
IR=BASE/"target_word_lowering_contract_v3"
Q32=BASE/"q32_negative_brier_linear_bound_v1"
IRF="377e4cc5516a2de8543197d7e6d9329786570c63701538ee29ccf370fa4d6020"
QF="d106b78b7c7c413f409b0f57dc475553bb71641c909052a43ba16843273a5841"
READ_CAP=128<<20
CACHE={}
IO={"read_files":0,"read_bytes":0,"write_files":0,"write_bytes":0}
START=time.monotonic()

def abort(sig,frame): raise TimeoutError("saved audit deadline")
signal.signal(signal.SIGALRM,abort)
signal.signal(signal.SIGXCPU,abort)
signal.setitimer(signal.ITIMER_REAL,15)
resource.setrlimit(resource.RLIMIT_CPU,(10,11))
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})

def need(v,msg):
    if not v: raise AssertionError(msg)

def digest(b): return hashlib.sha256(b).hexdigest()
def read(p):
    p=Path(p)
    key=str(p)
    if key not in CACHE:
        fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
        try:
            s=os.fstat(fd);need(stat.S_ISREG(s.st_mode),"regular input:"+key)
            need(s.st_size<=32<<20,"file bound")
            parts=[]
            while True:
                b=os.read(fd,1<<20)
                if not b:break
                IO["read_bytes"]+=len(b);need(IO["read_bytes"]<=READ_CAP,"read cap")
                parts.append(b)
            data=b"".join(parts)
            t=os.fstat(fd);need((s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns),"stable input")
            CACHE[key]=data;IO["read_files"]+=1
        finally:os.close(fd)
    return CACHE[key]

def J(p): return json.loads(read(p))
def desc(p,name=None):
    b=read(p);return {"path":name or str(p),"bytes":len(b),"sha256":digest(b)}
def bound(p,d):
    x=desc(p,d.get("path",d.get("name",Path(p).name)))
    need(x["bytes"]==d["bytes"] and x["sha256"]==d["sha256"],"descriptor:"+str(p))
    return x
def write(name,x,raw=False):
    p=OUT/name;p.parent.mkdir(parents=True,exist_ok=True)
    b=x if raw else (json.dumps(x,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode()
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,"wb",closefd=False) as f:
            f.write(b);f.flush();os.fsync(f.fileno())
    finally:os.close(fd)
    IO["write_files"]+=1;IO["write_bytes"]+=len(b)
    return {"path":name,"bytes":len(b),"sha256":digest(b)}
def closure(root,sha):
    freeze=J(root/"SOURCE_FREEZE.json")
    need(digest(read(root/"SOURCE_FREEZE.json"))==sha,"freeze")
    rows=[bound(root/d["path"],d) for d in freeze["files"]]
    need(len(rows)==freeze["file_count"] if "file_count" in freeze else True,"freeze count")
    env=J(root/"ENVIRONMENT.json")
    runtime=[bound(d["path"],d) for d in env["runtime_key_files"]]
    return freeze,rows,runtime

def actual_chain(root,freeze_sha):
    result=J(root/"actual_once/RESULT.json");terminal=J(root/"actual_once/TERMINAL.json")
    review=J(root/"SOURCE_REVIEW.json");admission=J(root/"ROOT_ADMISSION.json")
    outer=J(root/"ROOT_EXTERNAL_EXIT_OBSERVATION.json");intent=J(root/"actual_once/INTENT.json")
    need(result["source_freeze_sha256"]==review["source_freeze_sha256"]==freeze_sha,"source identity chain")
    bound(root/"SOURCE_FREEZE.json",admission["source_freeze"])
    bound(root/"SOURCE_REVIEW.json",admission["source_review"])
    need(intent["admission_sha256"]==digest(read(root/"ROOT_ADMISSION.json")),"intent admission")
    need(intent["source_freeze_sha256"]==freeze_sha,"intent source")
    need(len({x["execution_id"] for x in [result,terminal,admission,outer,intent]})==1,"execution IDs")
    need(review["review_pass"] is True and admission["once_only"] is True and admission["template_not_executable"] is False,"admission")
    need(result["component_pass"] is True and terminal["component_completed"] is True and terminal["exit_code"]==0 and terminal["failure"] is None,"worker success")
    need(result["counts"]==terminal["counts"],"counts result terminal")
    need(outer["external_exit_code"]==outer["terminal_tool_response"]["exit_code"]==0 and outer["scientific_rerun"] is False,"external success")
    stdout=json.loads(outer["terminal_tool_response"]["output"])
    need(stdout["execution_id"]==result["execution_id"] and stdout["exit_code"]==0,"stdout")
    files=[]
    for p in sorted((root/"actual_once").iterdir()):
        need(p.is_file() and not p.is_symlink(),"actual namespace")
        files.append(desc(p,p.name))
    for name in ["SOURCE_REVIEW.json","ROOT_ADMISSION.json","ROOT_EXTERNAL_EXIT_OBSERVATION.json"]:
        files.append(desc(root/name,name))
    public_outer=json.loads(json.dumps(outer))
    removed=[]
    for side in ["initial_tool_response","terminal_tool_response"]:
        if "session_id" in public_outer.get(side,{}):
            public_outer[side].pop("session_id");removed.append(side+".session_id")
    projection={"schema":"hepta.saved-component.external-observation-public-projection.v1",
       "original":desc(root/"ROOT_EXTERNAL_EXIT_OBSERVATION.json","ROOT_EXTERNAL_EXIT_OBSERVATION.json"),
       "removed_fields":removed,"projection_semantics":"Only transient tool session handle removed; exact bytes retained privately. Tool wait intervals are not a full-process wall measurement.",
       "observation":public_outer}
    return result,terminal,files,projection

def audit_ir():
    freeze,inputs,runtime=closure(IR,IRF)
    result,terminal,files,projection=actual_chain(IR,IRF)
    need(len(inputs)==43 and len(runtime)==41,"IR closure")
    catalogue=J(IR/"CASE_CATALOGUE.json")
    raw=read(IR/"actual_once/CASE_RESULTS.private.jsonl")
    need(digest(raw)=="9789431b46eda645ea2144ce9cc03b728a7603569ea78f6f6968345c20c58900","IR cases original SHA")
    need(raw.endswith(b"\n"),"case final LF")
    rows=[json.loads(b) for b in raw.splitlines()]
    need(len(rows)==85 and [{"id":x["id"],"kind":x["kind"]} for x in rows]==catalogue,"catalogue exact order")
    need(len({x["id"] for x in rows})==85 and all(x["case_pass"] is True for x in rows),"85 outcomes")
    groups=Counter(x["id"].split("/")[0] for x in rows)
    need(groups==dict(VALID=2,IR=36,COUNTER=6,EPOCH=3,GENERATION=2,IDENTITY=2,PLAN=8,WORDS=7,FLOW=19),"groups")
    m={x["id"]:x for x in rows}
    c=result["counts"]
    lower=[x for x in rows if x["id"].split("/")[0] not in ("WORDS","FLOW") and x["detail"].get("rejection_type")!="BindingError"]
    accepted=sum(x["detail"].get("expected_rejection") is False for x in lower)
    rejected=sum(x["detail"].get("rejection_type")=="IRRejected" and x["detail"].get("expected_rejection") is True for x in lower)
    bindings=sum(x["detail"].get("rejection_type")=="BindingError" for x in rows)
    need((len(lower),accepted,rejected,bindings)==(53,7,46,6),"saved lowering classification")
    for x in rows:
        g=x["id"].split("/")[0];d=x["detail"]
        if g in ("IR","COUNTER","PLAN"):need(d["expected_rejection"] is True,"expected rejection")
        if g in ("VALID","GENERATION","IDENTITY"):need(d["expected_rejection"] is False,"expected valid")
        if "host_parameter_store_count" in d:need(d["host_parameter_store_count"]==0,"negative no writes")
    child="94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0"
    for name,inject in [("DIRECT_RIDGE",False),("BP_FIXED_BRIER",True)]:
        d=m["VALID/"+name]["detail"];h=d["host_only_word_reference"]
        need(h["all_container_bytes_restored"] is True and h["host_memory_only"] is True and h["native_patch"] is False and h["injected_body_failure"] is inject and h["restored_container_sha256"]==child,"host restoration")
        need(d["fixed_plan_write_set_sha256"]!=d["owner_write_set_sha256"] and d["numeric_evidence_verified"] is False and d["stage_or_native_called"] is False,"distinct LF identities, no authority")
    for name,word in [("positive_zero","00000000"),("negative_zero","80000000"),("min_positive_subnormal","00000001"),("max_finite","7f7fffff")]:
        d=m["WORDS/"+name]["detail"];need(d["target_word_hex"]==word and d["fixed_candidate_authorized"] is False and d["synthetic_domain_only"] is True,"saved auxiliary word")
    for name in ["quiet_nan","positive_infinity","negative_infinity"]:
        need(m["WORDS/"+name]["detail"]["expected_rejection"] is True,"nonfinite rejection")
    need(m["EPOCH/last_two_increments_available"]["detail"]["expected_rejection"] is False,"2 epochs accepted")
    for name in ["only_one_increment_available","no_increment_available"]:
        need(m["EPOCH/"+name]["detail"]["expected_rejection"] is True,"epoch reserve rejection")
    for name in ["maximum_signed_generation","maximum_generation_last_two_epochs"]:
        d=m["GENERATION/"+name]["detail"];cc=d["counter_contract"]
        need(cc["stage_generation_delta"]==cc["AlwaysRestore_generation_delta"]==0 and cc["stage_epoch_delta"]==cc["AlwaysRestore_epoch_delta"]==1 and cc["positive_acceptance_is_available_in_this_controller"] is False,"negative-only counters")
    unknown={"numeric_unknown_fails","stage_unknown","stage_rejected","staged_missing_head","restore_unknown","restore_wrong_reply","container_restore_retention_fails","postcommit_unknown","stage_nondict_reply","stage_unknown_status","stage_malformed_rejection"}
    no_restore={"numeric_unknown_fails","stage_unknown","stage_rejected","staged_missing_head","stage_intent_note_fails","stage_nondict_reply","stage_unknown_status","stage_malformed_rejection"}
    flows=[x for x in rows if x["id"].startswith("FLOW/")]
    fs={}
    for x in flows:
        name=x["id"][5:];d=x["detail"];f=d["flow"];fs[name]=f
        need(d["simulated_not_native"] is True and d["host_parameter_store_count"]==0,"simulated flow")
        need(f["finally_entered"] is True and f["unknown_preserved"] is (name in unknown),"finally unknown")
        need(f["restore_attempts"]==(0 if name in no_restore else 1),"restore obligations")
        need(f["pass"] is (name in {"numeric_pass","numeric_fail"}),"flow success classification")
        need(f["numeric_fact_is_acceptance_authority"] is False and f["positive_acceptance_calls"]==f["production_adoption_count"]==0 and f["stage_rejection_independently_closed"] is False,"no new acceptance")
    need(sum(x["stage_attempted"] for x in fs.values())==18 and sum(x["restore_attempts"] for x in fs.values())==11 and sum(x["postcommit_observation_returned"] for x in fs.values())+1==8,"flow counted saved actions")
    for name in ["stage_rejected","stage_nondict_reply","stage_unknown_status","stage_malformed_rejection"]:
        f=fs[name];need(f["stage_returned"] is True and f["stage_completed"] is False and f["unknown_preserved"] is True and f["restore_attempts"]==0,"returned unconfirmed stage")
    expected={"cases_started":85,"cases_completed":85,"original_FixedPlan_constructor_attempts":9,"original_FixedPlan_constructor_returns":3,"expected_original_plan_rejections":6,"lowering_attempts":53,"lowering_returns":7,"expected_lowering_rejections":46,"auxiliary_word_domain_cases":7,"control_flow_simulation_cases":19,"simulated_stage_method_calls":18,"simulated_restore_method_calls":11,"simulated_postcommit_method_calls":8,"in_memory_u32_stores":3072,"in_memory_original_containers_restored":2,"in_memory_injected_failures":1,"actual_SDK_imports":0,"actual_SQL_operations":0,"actual_native_calls":0,"model_forwards":0,"gradients":0,"RNG_calls":0,"production_adoptions":0}
    need(c==expected,"all IR counters")
    need(result["audit"]=={"other_python_exec_events":33,"prohibited_import_attempts":0,"prohibited_operations":0,"task_module_execs":4},"IR audit fields")
    need(result["input_source_after_hashes_equal"] is True and result["actual_HIA_roundtrip_proved"] is False and result["positive_adoption_authorized"] is False,"IR scope")
    manifest=J(IR/"actual_once/ARTIFACT_MANIFEST.json")
    need({d["name"] for d in manifest["files"]}=={"CASE_RESULTS.private.jsonl","RESULT.json"},"IR original manifest scope")
    for d in manifest["files"]:bound(IR/"actual_once"/d["name"],d)
    for version in [1,2]:
        need(not (BASE/("target_word_lowering_contract_v"+str(version))/"actual_once").exists(),"old unexecuted namespaces")
    report={"schema":"hepta.target-word.saved-actual-independent-review.v1","review_pass":True,"review_kind":"Independent saved-output identity, inventory and declared-result consistency review of Root's one execution; reviewer authored component source, did not dispatch or rerun it.","bindings":{"source_freeze":desc(IR/"SOURCE_FREEZE.json","SOURCE_FREEZE.json"),"original_result":desc(IR/"actual_once/RESULT.json","actual_once/RESULT.json"),"original_cases":desc(IR/"actual_once/CASE_RESULTS.private.jsonl","actual_once/CASE_RESULTS.private.jsonl"),"external_observation":desc(IR/"ROOT_EXTERNAL_EXIT_OBSERVATION.json","ROOT_EXTERNAL_EXIT_OBSERVATION.json")},"source_input_files_rehashed":len(inputs),"selected_runtime_key_files_rehashed":len(runtime),"selected_runtime_coverage_is_exhaustive":False,"case_groups":dict(groups),"cases_in_exact_catalogue_order":85,"cases_passed":85,"counts":c,"unconfirmed_stage_returns_preserved_UNKNOWN":["stage_rejected","stage_nondict_reply","stage_unknown_status","stage_malformed_rejection"],"FLOW_unknown_cases":sorted(unknown),"FLOW_finally_entered":19,"FLOW_restore_attempts":11,"counter_contract":{"stage_generation_delta":0,"stage_epoch_delta":1,"AlwaysRestore_generation_delta":0,"AlwaysRestore_epoch_delta":1,"positive_adoption_available":False},"observed_original_manifest_scope":{"listed_members":2,"not_listed":["INTENT.json","ARTIFACT_MANIFEST.json","TERMINAL.json"],"all_five_actual_files_in_new_inventory":True},"original_manifest_was_not_rewritten":True,"source_and_runtime_current_readback_matches":True,"original_after_hash_claim_is_supported_by_saved_runner_result":True,"source_hash_readback_does_not_reconstruct_historical_filesystem_timeline":True,"measurement":{"result_prefix":result["resource_measurement"],"terminal_wall_before_fsync_s":terminal["wall_seconds_before_terminal_fsync"],"terminal_cpu_before_fsync_s":terminal["cpu_seconds_before_terminal_fsync"],"prefixes_overlap_and_must_not_be_summed":True,"independent_whole_process_wall_seconds":None,"external_exit_code":0,"tool_wait_durations_are_not_process_wall":True},"history":{"v1_82_case_run":False,"v2_85_case_run":False,"v2_root_metadata_failure_was_not_scientific_execution":True,"v3_only_component_run":True},"scope":{"task_modules_imported_by_this_audit":0,"component_suite_replays":0,"adapter_arrays_decoded_by_this_audit":0,"SDK_calls":0,"SQL_calls":0,"native_calls":0,"model_calls":0,"RNG_calls":0,"actual_HIA_roundtrip_proved":False,"future_587_controller_admitted":False,"production_adoption_admitted":False,"runtime_entropy_or_loader_activity_claimed_zero":False},"complete_actual_and_control_file_inventory":files}
    write("ir/INDEPENDENT_ACTUAL_REVIEW.json",report)
    write("ir/PUBLIC_EXTERNAL_OBSERVATION.json",projection)
    write("ir/CASE_STATUS.public.json",{"schema":"hepta.target-word.saved-case-status-public.v1","source_cases":report["bindings"]["original_cases"],"private_details_omitted":True,"cases":[{"id":x["id"],"kind":x["kind"],"case_pass":x["case_pass"]} for x in rows]})
    write("ir/SOURCE_AND_RUNTIME_READBACK.json",{"schema":"hepta.target-word.saved-readback.v1","source_input_files":inputs,"selected_runtime_key_files":runtime,"not_a_test_replay":True})
    return report

def valid_hex(s):
    need(type(s) is str and (s.startswith("0x") or s.startswith("-0x")),"hex spelling")
    need(hex(int(s,16))==s,"canonical integer hex")
def fraction_shape(v):
    need(type(v) is dict and set(v)=={"numerator_hex","denominator_hex"},"stored fraction shape")
    valid_hex(v["numerator_hex"]);valid_hex(v["denominator_hex"])
    need(int(v["denominator_hex"],16)>0,"stored denominator")

def audit_q32():
    freeze,inputs,runtime=closure(Q32,QF)
    result,terminal,files,projection=actual_chain(Q32,QF)
    need(len(inputs)==15 and len(runtime)==48,"Q32 closure")
    need(digest(read(Q32/"actual_once/RESULT.json"))=="a496e7c2d10c184e0bf9e561d4399fded2a5be23350110bef2724a11e21c5d14","Q32 original result")
    manifest=J(Q32/"actual_once/ARTIFACT_MANIFEST.json")
    for d in manifest["files"]:bound(Q32/"actual_once"/d["path"],d)
    need(len(manifest["files"])==11,"Q32 original manifest")
    kind_counts=Counter();states={};paths={};Ns={"ENVELOPE":[],"HOST_MAX_LOSS":[]};ties=[];objective=None;chunk_inventory=[]
    line_count=0
    for d in result["record_files"]:
        bound(Q32/"actual_once"/d["path"],d);data=read(Q32/"actual_once"/d["path"])
        need(data.endswith(b"\n"),"JSONL final LF")
        count=0
        for raw in data.splitlines():
            need(len(raw)+1<=128<<10,"original record cap")
            row=json.loads(raw);kind=row["record_kind"];kind_counts[kind]+=1;count+=1;line_count+=1
            if kind in Ns: Ns[kind].append(row["N"])
            if kind=="ENVELOPE":
                need(row["projection_inactive"] is True and row["value_i64_fits"] is True and row["product_i128_fits"] is True,"saved envelope flags")
            elif kind=="HOST_MAX_LOSS":
                need(row["instant_binary64_bits"]==row["json_roundtrip_bits"] and row["Rust_JSON_or_deployed_binary_executed"] is False,"saved host entrance scope")
            elif kind=="STATE":
                key=(row["path_id"],row["i"]);need(key not in states,"unique state")
                states[key]=row
                for key2 in ["exact_linear_value","q32_value","signed_error","weighted_error_bound","uniform_error_bound"]:
                    fraction_shape(row[key2])
                if row["local_round_error"] is not None:fraction_shape(row["local_round_error"])
                valid_hex(row["W_hex"])
            elif kind=="PATH":
                need(row["path_id"] not in paths,"unique path");paths[row["path_id"]]=row
                need(row["projection_changes"]==0 and row["all_state_rows_persisted"]==row["N"]+1,"saved path completion")
            elif kind=="SIGNED_TIE":ties.append(row["left_word_hex"])
            elif kind=="OBJECTIVE_DISTINCTION":
                need(objective is None,"single distinction");objective=row
            else:need(False,"unexpected record kind")
        chunk_inventory.append({**d,"records":count})
    need(dict(kind_counts)=={"ENVELOPE":512,"HOST_MAX_LOSS":512,"STATE":2386,"PATH":27,"SIGNED_TIE":6,"OBJECTIVE_DISTINCTION":1},"record kinds")
    need(line_count==3444 and all(ns==list(range(1,513)) for ns in Ns.values()),"complete ordered N inventories")
    spec=J(Q32/"CASE_SPEC.json")
    expected_paths=["N"+str(n)+"/"+label for n in spec["horizons"] for label in spec["discount_patterns"]]+[x["id"] for x in spec["counterexample_paths"]]
    need(list(paths)==expected_paths,"path inventory exact")
    need(ties==[hex(x) for x in spec["signed_tie_words"]],"tie inventory exact")
    for name,p in paths.items():
        n=p["N"];need(len(p["I_hex"])==len(p["D_hex"])==n and len(p["W_hex"])==n+1,"complete path arrays")
        need(set(i for key,i in states if key==name)==set(range(n+1)),"complete state positions")
        for i in range(n+1):
            s=states[name,i];need(s["N"]==n and s["W_hex"]==p["W_hex"][i],"stored path/state W identity")
            if i<n:
                need(s["I_hex"]==p["I_hex"][i] and s["D_hex"]==p["D_hex"][i] and s["W_next_hex"]==p["W_hex"][i+1] and s["raw_sum_hex"]==s["W_hex"],"stored path/state I/D/continuation identity")
            else:
                need(s["W_hex"]=="0x0" and s["I_hex"] is None and s["D_hex"] is None and s["W_next_hex"] is None,"terminal inventory")
        s=states[name,0]
        for a,b in [("exact_root_linear_value","exact_linear_value"),("root_q32_value","q32_value"),("root_error","signed_error"),("weighted_root_error_bound","weighted_error_bound"),("uniform_root_error_bound","uniform_error_bound")]:
            need(p[a]==s[b],"stored root/state Fraction identity")
    c=result["counts"]
    expected_nonzero={"envelope_cases_started":512,"envelope_cases_completed":512,"host_max_loss_cases_started":512,"host_max_loss_cases_completed":512,"host_float_round_calls_started":512,"host_float_round_calls_completed":512,"paths_started":27,"paths_completed":27,"deterministic_paths_completed":24,"counterexample_paths_completed":3,"q32_steps_started":2359,"q32_steps_completed":2359,"manual_signed_RNE_calls_started":2365,"manual_signed_RNE_calls_completed":2365,"independent_Fraction_round_checks_started":2365,"independent_Fraction_round_checks_completed":2365,"exact_linear_reference_steps_completed":2359,"weighted_suffix_bound_steps_completed":2332,"state_rows_persisted":2386,"tie_cases_started":6,"tie_cases_completed":6}
    expected_zero=["projection_changes","Rust_invocations","HIA_invocations","SDK_invocations","model_forwards","gradient_calls","RNG_algorithm_calls","network_calls"]
    need(c==dict(expected_nonzero,**{x:0 for x in expected_zero}),"all Q32 counters")
    need(sum(p["N"] for p in paths.values())==2359 and sum(p["N"]+1 for p in paths.values())==2386 and sum(p["N"]-1 for p in paths.values())==2332,"path inventory derives steps")
    need(2359+len(ties)==2365,"independent comparisons inventory count")
    need(result["output_records"]==result["expected_output_records"]==3444 and result["io_prefix"]["record_fsyncs"]==3444,"record persistence accounting")
    need(result["all_input_and_key_runtime_after_hashes_equal"] is True and result["actual_Rust_or_deployed_binary_qualification"] is False,"Q32 scope")
    need(result["audit"]=={"component_module_execs":1,"other_python_exec_events":6,"prohibited_import_attempts":0,"prohibited_operations":0},"Q32 execution audit")
    need(objective["sqrt_numerically_evaluated"] is False and objective["checkpoint_law_identification_claimed"] is False and objective["law_A"]["global_Phi"]=="-1" and objective["law_B"]["global_Phi"]=="-sqrt(2)","objective distinction scope")
    need(objective["law_A"]["E_q32_utility"]==objective["law_B"]["E_q32_utility"]=={"numerator_hex":"-0x1","denominator_hex":"0x1"},"saved equal means")
    need(result["max_N_root_uniform_bound"]=={"denominator_hex":"0x200000000","numerator_hex":"0x1ff"},"declared 511/(2Q)")
    report={"schema":"hepta.negative-brier-q32.saved-actual-independent-review.v1","review_pass":True,"review_kind":"Saved-output byte identity and record inventory review of Root's one component run. Reviewer authored source and did not dispatch or rerun checker; no new Fraction, float, RNE or Rust computation in this audit.","bindings":{"source_freeze":desc(Q32/"SOURCE_FREEZE.json","SOURCE_FREEZE.json"),"original_result":desc(Q32/"actual_once/RESULT.json","actual_once/RESULT.json"),"external_observation":desc(Q32/"ROOT_EXTERNAL_EXIT_OBSERVATION.json","ROOT_EXTERNAL_EXIT_OBSERVATION.json")},"source_input_files_rehashed":len(inputs),"selected_runtime_key_files_rehashed":len(runtime),"runtime_coverage_is_exhaustive":False,"record_inventory":dict(kind_counts),"chunk_inventory":chunk_inventory,"complete_path_inventory":expected_paths,"state_path_words_and_saved_Fraction_fields_identical":True,"saved_fraction_shape_checks_only":True,"exact_recurrences_or_Fraction_suite_recomputed":False,"counts":c,"original_manifest":{"listed_members":11,"includes_intent":True,"self_and_terminal_omitted":True,"all_13_actual_files_in_new_inventory":True},"source_and_runtime_current_readback_matches":True,"original_after_hash_claim_supported_by_saved_result":True,"measurement":{"result_prefix":result["resource_measurement"],"terminal_wall_before_fsync_s":terminal["wall_seconds_before_terminal_fsync"],"terminal_cpu_before_fsync_s":terminal["cpu_seconds_before_terminal_fsync"],"CPU_process_start_and_wall_first_monotonic_have_different_origins":True,"prefixes_overlap_and_must_not_be_summed":True,"independent_whole_process_wall_seconds":None,"external_exit_code":0,"tool_wait_durations_are_not_process_wall":True},"scope":{"component_suite_replays":0,"new_Fraction_arithmetic_checks":0,"new_RNE_calls":0,"new_float_endpoint_checks":0,"original_Rust_execution":0,"SDK_HIA_calls":0,"model_calls":0,"RNG_calls":0,"deployed_binary_qualified":False,"checkpoint_law_identified":False,"global_NDU_quality_improvement_claimed":False,"future_execution_admitted":False},"complete_actual_and_control_file_inventory":files}
    write("q32/INDEPENDENT_ACTUAL_REVIEW.json",report)
    write("q32/PUBLIC_EXTERNAL_OBSERVATION.json",projection)
    write("q32/RECORD_INVENTORY.json",{"schema":"hepta.negative-brier-q32.saved-record-inventory.v1","original_result_sha256":report["bindings"]["original_result"]["sha256"],"counts":dict(kind_counts),"record_files":chunk_inventory,"paths":[{"path_id":k,"N":v["N"],"kind":v["path_kind"],"states":v["N"]+1} for k,v in paths.items()],"no_recomputed_recurrence_or_rounding":True})
    write("q32/SOURCE_AND_RUNTIME_READBACK.json",{"schema":"hepta.negative-brier-q32.saved-readback.v1","source_input_files":inputs,"selected_runtime_key_files":runtime,"not_a_checker_replay":True})
    return report

def main():
    OUT.mkdir(mode=0o700,exist_ok=False)
    ir=audit_ir();q=audit_q32()
    report={"schema":"hepta.component-saved-audit-execution.v1","saved_only_audit_pass":True,"IR_cases_inventory":85,"Q32_records_inventory":3444,"target_suite_calls":0,"original_modules_imported":0,"Fractions_RNE_recomputed":0,"SDK_HIA_native_model_RNG":0,"io_prefix":dict(IO),"wall_seconds_prefix":time.monotonic()-START,"CPU_seconds_since_process_start":time.process_time(),"limits":{"wall":15,"CPU":[10,11],"AS_bytes":256<<20,"read_bytes":READ_CAP},"all_resource_measurements_prefix_before_final_receipt_fsync":True}
    write("SAVED_ONLY_AUDIT_EXECUTION.json",report)
    fd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
    print(json.dumps({"saved_only_audit_pass":True,"IR":85,"Q32_records":3444,"path":str(OUT),"target_suite_replays":0}))
if __name__=="__main__":main()
