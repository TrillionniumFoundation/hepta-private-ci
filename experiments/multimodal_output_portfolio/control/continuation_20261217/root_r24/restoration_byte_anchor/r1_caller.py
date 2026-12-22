"""R1 bounded zero-argv TRAIN restoration inference and four-slot training.
No installation/network/new encoder or change to original J1/J2/J3/J4 studies.
"""
import gzip,hashlib,json,os,re,resource,stat,sys,time,traceback,types
from pathlib import Path
START=time.monotonic()
LOADER=(29784,"0c9d83017c12894289754ffbadb31c95f39b51f3428e4a6fec7d2ab7ad506548")
EXTRA_SOURCES={
 "j4_allocation.py":(10682,"2d3eb109dae886f058b3675111004952069de4aa7855ea55a4c450863531aa96"),
 "j4_seven_assessment.py":(32310,"52e440779971eebe429ba2c1ed061aa32237c9e1d1e316ff9fd9c06467bee4dd"),
 "r1_native_residual.py":(7673,"a1e927a2f0c2054c963259d4bf1f6f2d4f881a275c254cb458d70ed71512a48d"),
 "r1_core.py":(47395,"d0748e90f508789228d274cdd2d247b9bd90cd372e2fbc12645d8daf1bf6e9a8")
}
RUNTIME={"python":"3.12.3","torch":"2.14.1+cpu","device":"cpu"}
TORCH_CONFIG="cd818ce1023b8ac3851c5dfc430f9b0c42fcf72d1d3fe1caba197aae9e73e0cc"
FAMILY_ID="R1_byte_anchor_shared_restoration_v1"
SCHEMA="hepta.r1.private-science.v1"
PRICE_GRID=[["1","1"],["1","2"],["1","4"]]
GATES=[["0","1"],["1","64"],["1","32"],["1","16"],["1","8"]]
FAMILIES=["adaptive_vertex","simultaneous_dyadic16"]
COMMON="730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2"
ORIGIN="677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
AUDIT=[];STAGED_CANDIDATE={}

def need(condition,why):
    if not condition:raise ValueError(why)
def check(publish=False):
    need(time.process_time()<=(38 if publish else 33) and
         time.monotonic()-START<=(48 if publish else 43),"unchanged bounded science/publication budgets")
def sha(raw):return hashlib.sha256(raw).hexdigest()
def pin(raw):
    return {"bytes":len(raw),"sha256":sha(raw),"git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode("ascii")
def stamp(s):return(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_uid,s.st_nlink)
def load_support():
    root=os.environ.get("HEPTA_PRIVATE_INPUT_ROOT","")
    need(os.path.isabs(root) and os.path.realpath(root)==root,"actual existing private root")
    path=os.path.join(root,"J1_LOADER.py")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        before=os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_uid==os.getuid() and
             stat.S_IMODE(before.st_mode)==0o600 and before.st_size==LOADER[0],"whole ordinary immutable loader")
        raw=stream.read(LOADER[0]+1);check()
        need(stamp(before)==stamp(os.fstat(stream.fileno()))==stamp(os.lstat(path)) and
             (len(raw),sha(raw))==LOADER,"stable full original J1 loader")
    module=types.ModuleType("r1_original_loader");module.__file__=path
    exec(compile(raw,path,"exec"),module.__dict__)
    return module,raw


def hex64(value):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{64}",value) is not None

def validate_request(r):
    fields={"schema","family_id","phase","allocation_family","task_kind","split","runtime","price_grid",
            "scale","arm","step","current_sha256","beta","baseline","prior_steps","pool_origin","registration_sha256"}
    need(type(r) is dict and set(r)==fields and r["schema"]=="hepta.r1.science-request.v1" and
         r["family_id"]==FAMILY_ID,"one complete independently registered residual request")
    need(r["task_kind"]=="restoration_epic16_known_damage_v1" and r["split"]=="train" and
         r["allocation_family"] in FAMILIES and r["runtime"]==RUNTIME and
         r["price_grid"]==PRICE_GRID and r["scale"] in PRICE_GRID and r["beta"] in GATES and
         hex64(r["current_sha256"]) and hex64(r["registration_sha256"]),"fixed actual data/backend/family/point")
    phase=r["phase"];need(phase in ("baseline_train","step_train","pool_train"),"bounded registered TRAIN phase")
    need(type(r["prior_steps"]) is list,"explicit prior slot records")
    if phase=="baseline_train":
        need(r["current_sha256"]==COMMON and r["beta"]==GATES[0] and r["scale"]==PRICE_GRID[0] and
             r["arm"] is None and r["step"] is None and r["baseline"] is None and
             r["prior_steps"]==[] and r["pool_origin"] is None,"one common beta0 initializer per family")
    elif phase=="step_train":
        need(r["arm"] in ("mean","implicit_cubic_q8over9") and type(r["step"]) is int and 0<=r["step"]<4 and
             len(r["prior_steps"])==r["step"] and r["pool_origin"] is None,"four exact independent arm slots")
        checkpoint,beta=COMMON,GATES[0]
        for step,row in enumerate(r["prior_steps"]):
            need(set(row)=={"family","arm","scale","step","input_checkpoint_sha256","input_beta",
                 "next_checkpoint_sha256","next_beta","actual_receipt_sha256","report_sha256","status",
                 "evidence_kind","slot_closed"} and row["slot_closed"] is True and
                 row["family"]==r["allocation_family"] and row["arm"]==r["arm"] and row["scale"]==r["scale"] and
                 row["step"]==step and row["input_checkpoint_sha256"]==checkpoint and row["input_beta"]==beta,
                 "same arm complete chronological point chain")
            need(all(hex64(row[k]) for k in ("next_checkpoint_sha256","actual_receipt_sha256","report_sha256")) and
                 row["next_beta"] in GATES and row["status"] in
                 ("ACCEPT","HOLD","PROJECTED_F32_BALL_REJECT","CLOSED_NATIVE_FAILURE"),"closed actual status, never UNKNOWN")
            if row["status"]=="ACCEPT":
                need(row["next_beta"]==GATES[step+1] and row["evidence_kind"]=="science_report","accepted registered gate")
            else:
                need(row["next_checkpoint_sha256"]==checkpoint and row["next_beta"]==beta and
                     row["evidence_kind"]==("ROOT_terminal_failure" if row["status"]=="CLOSED_NATIVE_FAILURE"
                                           else "science_report"),"HOLD/failure retains both accepted point components")
            checkpoint,beta=row["next_checkpoint_sha256"],row["next_beta"]
        need(r["current_sha256"]==checkpoint and r["beta"]==beta,"current point follows original actual chain")
        b=r["baseline"]
        need(type(b) is dict and set(b)=={"bytes","sha256","actual_receipt_sha256"} and
             type(b["bytes"]) is int and 0<b["bytes"]<=262144 and hex64(b["sha256"]) and
             hex64(b["actual_receipt_sha256"]),"whole actual accepted baseline and its own source receipt")

    else:
        source=r["pool_origin"]
        need(r["arm"] is None and r["step"] is None and r["baseline"] is None and r["prior_steps"]==[] and
             type(source) is dict and set(source)=={"family","arm","scale","step","candidate_checkpoint_sha256",
                 "candidate_beta","actual_receipt_sha256","report_sha256","actual_candidate_complete"} and
             source["actual_candidate_complete"] is True and source["family"] in FAMILIES and
             source["family"]!=r["allocation_family"] and source["arm"] in ("mean","implicit_cubic_q8over9") and
             type(source["step"]) is int and 0<=source["step"]<4 and source["scale"]==r["scale"] and
             source["candidate_checkpoint_sha256"]==r["current_sha256"] and
             source["candidate_beta"]==r["beta"]==GATES[source["step"]+1] and
             hex64(source["actual_receipt_sha256"]) and hex64(source["report_sha256"]),
             "same fully returned parameter/gate candidate under the other allocation family")

def registration_expected(support,j1,self_pin,loader_pin,extra_pins):
    return {"schema":"hepta.r1.restoration-training-registration.v1","family_id":FAMILY_ID,
        "task_kind":"restoration_epic16_known_damage_v1","allocation_families":FAMILIES,
        "price_grid":PRICE_GRID,"gate_grid":GATES,"step_sizes":[["1","256"],["1","512"],["1","1024"],["1","2048"]],
        "runtime":RUNTIME,"torch_config_sha256":TORCH_CONFIG,"common_checkpoint_sha256":COMMON,"origin_sha256":ORIGIN,
        "sources":{"caller":self_pin,"loader":loader_pin,"extra":extra_pins,
                   "original_science":{name:{"bytes":v[0],"sha256":v[1]} for name,v in support.SOURCES.items()}},
        "train_ids":list(j1.TRAIN_IDS),"fees":[["5","32"],["25","64"],["39","64"]],
        "limits":{"science_cpu_wall":[33,43],"publication_cpu_wall":[38,48],"CPU":[45,46],
                  "AS":[1073741824,1073741824],"FSIZE":[4194304,4194304],"NOFILE":[64,64],"CORE":[0,0],
                  "affinity":[0],"nice_minimum":15,"outer_H_memory_max":536870912,"child_wall_seconds":60,"outer_H_wall_seconds":120},
        "input_caps":{"count":16,"total_bytes":8388608,"registration_bytes":8192,"request_bytes":4096,"baseline_bytes":262144},
        "output_caps":{"total_bytes":7340032,"candidate_bytes":3308492,"cohort_bytes":262144,
                       "audit_bytes":2097152,"report_bytes":1048576},
        "scientific_budget":{"baseline_phases":2,"training_phases":48,"counterfamily_pool_phases_maximum":48,
             "all_phases_maximum":98,"backwards_per_training_phase":8,
             "proxy_model_methods_per_training_phase":216,"proxy_codec_decodes_per_training_phase":24,
             "actual_zero_gate_methods_including_diagnostics":200,"actual_positive_gate_methods_including_diagnostics":344,
             "actual_quality_calls_per_complete_forward":224,"new_encoder_calls":0,"new_encoder_VJP":0,
             "same_theta_candidates_per_price_maximum":17,"family_reports_per_price_pool_maximum":34},
        "claims":{"restoration_only":True,"first_generation_supported":False,"original_studies_changed":False,
             "original_theta0_ball_preserved":True,"target_free_inference":True,"text_copied":True,
             "zero_gate_numeric_gradient_claimed":False,"actual_all96_and_original_domain_gates":True,
             "proxy_only_real_extension":True,"strong_adaptive_vertex_comparison":True,
             "prior_receipt_authentication_by_ROOT":True,"UNKNOWN_not_closed":True,"automatic_slot_replay":False,
             "EVAL_used_for_training_or_selection":False,"EVAL_actual_execution_in_this_registration":False,
             "future_locked_EVAL_and_full_media_cold_pending":True,"global_optimum_claimed":False,
             "physical_fractional_compute_claimed":False,"CPU_calibrated_prices_claimed":False}}


def science(rt,support,loader_raw,protocol_before):
    request_raw=rt.read("R1_REQUEST.json",cap=4096);r=support.parse(request_raw);validate_request(r);check()
    need(rt.read("J1_LOADER.py",LOADER)==loader_raw,"same whole accepted loader")
    reg_raw=rt.read("R1_REGISTRATION.json",cap=8192)
    need(sha(reg_raw)==r["registration_sha256"],"whole preregistered finite residual family")
    own_path=os.path.abspath(__file__);need(os.path.realpath(own_path)==own_path,"ordinary actual caller")
    own_raw=rt.whole(own_path,65536)
    torch,modules=support.load_sources(rt,r);check()
    extra_pins={}
    for name,identity in EXTRA_SOURCES.items():
        raw=rt.read(name,identity);key=name[:-3]
        need(key not in sys.modules,"no preexisting new science module")
        module=types.ModuleType(key);module.__file__=os.path.join(rt.root,name)
        sys.modules[key]=module;exec(compile(raw,module.__file__,"exec"),module.__dict__)
        modules[key]=module;extra_pins[name]=pin(raw)
    j1=modules["joint_core"];core=modules["r1_core"];codec=modules["neural_media_codecs"]
    need(support.parse(reg_raw)==registration_expected(support,j1,pin(own_raw),pin(loader_raw),extra_pins),
         "all finite registration fields and original/new source identities")
    j1.set_cost(["1","1"])
    current=rt.read("CURRENT.f32",(3308492,r["current_sha256"]));origin=rt.read("THETA0.f32",support.ORIGIN)
    ball=j1.exact_ball(current,origin,check);need(ball["inside"],"entire unchanged original theta0-centred sphere")
    packets,cache=support.load_bank(rt,torch,codec,j1,"train");check()
    beta=j1.frac(r["beta"]);scale=j1.frac(r["scale"]);family=r["allocation_family"]
    def sink(video_id,tree,scored,audit):
        need(video_id==j1.TRAIN_IDS[len(AUDIT)],"all eight complete actual contexts in order")
        AUDIT.append(audit)
    def proposal_sink(raw,metadata):
        STAGED_CANDIDATE.update(expected_bytes=len(raw),expected_sha256=sha(raw),proposal=metadata)
        STAGED_CANDIDATE["artifact"]=rt.write("R1_CANDIDATE.f32",raw,3308492)
    evaluation=None;step_report=None;baseline_pin=None
    if r["phase"] in ("baseline_train","pool_train"):
        model=modules["neural_media_model"].from_checkpoint(current,j1.layout_for(current))
        evaluation=core.evaluate_family_train8(model,packets,family,beta,check,sink)
        unchanged,_=model.checkpoint();need(unchanged==current,"snapshot did not change any parameter word")
        bundle=core.cohort_bundle(current,evaluation);status="BASELINE_COMPLETE" if r["phase"]=="baseline_train" else "POOL_COMPLETE"
        candidate_sha=None;next_sha=sha(current);next_beta=r["beta"]

    else:
        raw=rt.read("R1_BASELINE.json.gz",(r["baseline"]["bytes"],r["baseline"]["sha256"]),cap=262144)
        baseline_pin=pin(raw);baseline=support.parse(support.gunzip(raw,4194304))
        need(baseline["beta"]==r["beta"],"same accepted baseline gate")
        candidate,bundle,step_report=core.train_step(current,origin,packets,baseline,family,r["arm"],
                                                   r["step"],scale,check,sink,proposal_sink)
        evaluation=step_report.get("candidate_evaluation");status=step_report["status"]
        candidate_sha=sha(candidate);next_sha=step_report["next_checkpoint_sha256"];next_beta=step_report["next_beta"]
        need(STAGED_CANDIDATE.get("artifact",{}).get("sha256")==candidate_sha,"whole candidate already published")
    check()
    expected_names=set(support.SOURCES)|set(EXTRA_SOURCES)|{
        "ENCODER_ACTUAL.json","THETA0.f32","CURRENT.f32","BANK_ORIGINALS.tar.gz","J1_LOADER.py",
        "R1_REGISTRATION.json","R1_REQUEST.json"}
    if r["phase"]=="step_train":
        expected_names.add("R1_BASELINE.json.gz")
    need(set(rt.inputs)==expected_names and len(rt.inputs)==(16 if r["phase"]=="step_train" else 15),
         "complete exact input set")
    rt.unchanged();check()
    need(rt.whole(own_path,len(own_raw),True)==own_raw,"whole caller postimage")
    for name,raw in protocol_before.items():
        need(rt.whole(os.path.join(rt.work,name),len(raw),True)==raw,"protocol original unchanged")
    limits={"RLIMIT_CPU":[45,46],"RLIMIT_AS":[1073741824]*2,"RLIMIT_FSIZE":[4194304]*2,
            "RLIMIT_NOFILE":[64]*2,"RLIMIT_CORE":[0,0]}
    observed={key:list(resource.getrlimit(getattr(resource,key))) for key in limits}
    need(observed==limits and sorted(os.sched_getaffinity(0))==[0] and os.getpriority(os.PRIO_PROCESS,0)>=15,
         "same actual science resource profile")
    configuration=sha(torch.__config__.show().encode())
    need(configuration==TORCH_CONFIG and torch.get_num_threads()==torch.get_num_interop_threads()==1,
         "same actual CPU backend and threads")
    prices=[] if evaluation is None else evaluation["price_family"]
    logical=False if evaluation is None else prices[PRICE_GRID.index(r["scale"])]["assessment"]["eligible"]
    if step_report is not None:
        step_report=dict(step_report);step_report.pop("candidate_evaluation",None)

    report={"schema":SCHEMA,"science_completed":True,"status":status,"phase":r["phase"],
        "family_id":FAMILY_ID,"allocation_family":family,"input_beta":r["beta"],"scale":r["scale"],
        "price_grid":PRICE_GRID,"arm":r["arm"],"step":r["step"],"registration_sha256":sha(reg_raw),
        "current_checkpoint_sha256":sha(current),"candidate_checkpoint_sha256":candidate_sha,
        "next_checkpoint_sha256":next_sha,"next_beta":next_beta,"baseline":baseline_pin,"ball_before":ball,
        "context_ids":list(j1.TRAIN_IDS),"cache":cache,"raw_input_quality":[p["raw_quality"] for p in packets],
        "logical_eligible":logical,"step_report":step_report,
        "price_family":[{"scale":row["scale"],"assessment":support.summary_assessment(row["assessment"],j1)} for row in prices],
        "evaluation_counts":None if evaluation is None else {key:evaluation[key] for key in
            ("actual_counts","production_model_methods","extra_vertex_model_methods","completed_model_methods",
             "actual_quality_calls","reconstructed_actual_actor_records","all_exact_math_calls","public_grouping")},
        "method_attempt_counters":j1.RUN_TALLIES,"residual_quality_attempts":core.R1_TALLIES,
        "input_validation_codec_decodes":cache["actual_validation_codec_decodes"],
        "new_encoder_calls":0,"new_encoder_VJP_calls":0,"new_backward_attempts":j1.RUN_TALLIES["proxy"].get("backward",0),
        "new_optimization_proposals":int(r["phase"]=="step_train"),"new_parameter_words":0,
        "restoration_only":True,"missing_or_first_generation_supported":False,"text_copied":True,
        "input_postimages_whole_equal":True,"protocol_attestation_and_resources_untouched":True,
        "caller_source":pin(own_raw),"extra_sources":extra_pins,"actual_process_limits":observed,
        "runtime":{"python":sys.version.split()[0],"torch":torch.__version__,"device":"cpu","torch_config_sha256":configuration},
        "prior_slot_receipt_authentication":"ROOT external original-receipt admission; caller checks structure/hashes/point-chain.",
        "prior_receipts_independently_authenticated_here":False,"EVAL_used_for_proposal_or_selection":False,
        "full_media_cold_verification_pending":True,"locked_EVAL_execution_pending":True,
        "free_STOP_global_optimum_claimed":False,"physical_fractional_compute_claimed":False,
        "same_theta_pool_origin":r["pool_origin"],"all_original_studies_preserved":True}
    check()
    return report,{"bundle":bundle,"audit":{"schema":"hepta.r1.full-audit.v1","family":family,
         "phase":r["phase"],"contexts":AUDIT,"price_family":prices,"step_report":step_report,
         "full_media_bytes_retained":False,"independent_full_media_cold_pending":True}}


def main():
    need(len(sys.argv)==1,"private zero-argv entry")
    rt=None;report={"schema":SCHEMA,"science_completed":False};aux=None;exit_code=1
    try:
        support,loader_raw=load_support();rt=support.Runtime();check()
        protocol_before={name:rt.whole(os.path.join(rt.work,name),131072)
                         for name in ("hepta-input-attestation.json","hepta-process-resources.json")}
        report,aux=science(rt,support,loader_raw,protocol_before);exit_code=0
    except Exception as error:
        module=sys.modules.get("joint_core")
        report={"schema":SCHEMA,"status":"SCIENCE_INCOMPLETE","science_completed":False,
                "error_type":type(error).__name__,"error":str(error)[:2048],
                "traceback":traceback.format_exc()[-8192:],"completed_contexts":len(AUDIT),
                "actual_method_attempt_counters":None if module is None else module.RUN_TALLIES,
                "model_success_claimed":False,"new_encoder_calls":0,"new_encoder_VJP_calls":0,
                "new_backward_attempts":0 if module is None else module.RUN_TALLIES["proxy"].get("backward",0),
                "computed_proposal_publication":STAGED_CANDIDATE,
                "new_optimization_proposals":int(bool(STAGED_CANDIDATE)),
                "residual_quality_attempts":None if "r1_core" not in sys.modules else sys.modules["r1_core"].R1_TALLIES}
        aux={"bundle":None,"audit":{"schema":"hepta.r1.full-audit.v1","partial":True,"contexts":AUDIT}}
    if rt is None:
        print(json.dumps({"schema":SCHEMA,"status":"NO_PRIVATE_WORK_DIRECTORY","exit_code":1,
                          "error_type":report.get("error_type"),"error":report.get("error")},sort_keys=True),flush=True)
        return 1
    try:
        check(True)
        if aux["bundle"] is not None:
            raw=gzip.compress(canonical(aux["bundle"]),compresslevel=6,mtime=0)
            rt.write("R1_COHORT.json.gz",raw,262144);check(True)
        raw=gzip.compress(canonical(aux["audit"]),compresslevel=6,mtime=0)
        rt.write("R1_AUDIT.json.gz",raw,2097152);check(True)
        use=resource.getrusage(resource.RUSAGE_SELF)
        report.update(artifacts=list(rt.outputs),request_and_source_inputs=[
            {"name":name,"bytes":len(raw),"sha256":sha(raw)} for name,raw in rt.inputs.items()],
            exit_code=exit_code,actual_cpu_seconds=time.process_time(),actual_wall_seconds=time.monotonic()-START,
            peak_process_rss_bytes=use.ru_maxrss*1024,
            metric_scope="Observed before final result publication; whole-process terminal resources are owned by the outer carrier.",
            all_listed_artifacts_whole_readback=True,logical_status_requires_separate_admission=True,
            full_media_cold_verification_pending=True)
        result=rt.write("R1_RESULT.json",canonical(report),1048576);check(True)
        print(json.dumps({"schema":SCHEMA,"exit_code":exit_code,"science_completed":report["science_completed"],
                          "status":report["status"],"result":result,"artifacts":rt.outputs,
                          "all_whole_readback":True},sort_keys=True),flush=True)
        check(True)
    except Exception as error:
        print(json.dumps({"schema":SCHEMA,"status":"PUBLICATION_INCOMPLETE","exit_code":2,
                          "error_type":type(error).__name__,"error":str(error)[:1024],
                          "already_whole_readback":rt.outputs},sort_keys=True),flush=True)
        return 2
    return exit_code
if __name__=="__main__":raise SystemExit(main())
