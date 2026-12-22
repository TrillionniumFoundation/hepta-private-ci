"""R3 bounded integer-value-anchored shared-audio repair and same-theta comparison.
Original R1/R2 source/registration/results remain immutable. No installs or new encoder.
"""
import base64,gzip,hashlib,json,os,re,resource,stat,sys,time,traceback,types
from pathlib import Path
START=time.monotonic()
LOADER=(29784,"0c9d83017c12894289754ffbadb31c95f39b51f3428e4a6fec7d2ab7ad506548")
EXTRA_SOURCES={
 "j4_allocation.py":(10682,"2d3eb109dae886f058b3675111004952069de4aa7855ea55a4c450863531aa96"),
 "j4_seven_assessment.py":(32310,"52e440779971eebe429ba2c1ed061aa32237c9e1d1e316ff9fd9c06467bee4dd"),
 "r1_native_residual.py":(7673,"a1e927a2f0c2054c963259d4bf1f6f2d4f881a275c254cb458d70ed71512a48d"),
 "r1_core.py":(101376,"dfd83365a736e7fb348431bce42c9acec708e45a2b09f06e1ffbc76976f683a8")
}
RUNTIME={"python":"3.12.3","torch":"2.14.1+cpu","device":"cpu"}
TORCH_CONFIG="cd818ce1023b8ac3851c5dfc430f9b0c42fcf72d1d3fe1caba197aae9e73e0cc"
FAMILY_ID="R3_integer_anchored_audio_repair_v1"
SCHEMA="hepta.r3.private-science.v1"
PRICE_GRID=[["1","1"],["1","2"],["1","4"]]
FAMILIES=["adaptive_vertex","simultaneous_dyadic16"]
ARMS=["mean","implicit_cubic_q8over9"]
COMMON="730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2"
ORIGIN="677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
EXPANSION="ef31c76962e9fb60e2d1c752e510b5aaaefba32aaad3013d6107a529600dd6a0"
INITIAL_BASELINES={
 "adaptive_vertex":{"bytes":13631,"sha256":"4e6d5a98eed75dfa763a9466da114783e6c280eb347b44864cd13f26297e009b",
     "actual_receipt_sha256":"cf8cea7951c308ed261f9f7eec3806d54f0e914012bd8501a1202f8db6887458"},
 "simultaneous_dyadic16":{"bytes":14821,"sha256":"0be0ac9f97843dac6d25f7f6cf58a8061e1577a1d27ee010a85f4e4274d0e6b8",
     "actual_receipt_sha256":"7fa2f372993d5f357d9cdc3625f3d5dd9a84df7ab87b7a6e6d16173dc55f127d"}}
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


def validate_expansion_source(value,family):
    fields={"bytes","sha256","actual_receipt_sha256","report_sha256","source_phase",
            "source_probe_id","source_allocation_family","source_checkpoint_sha256","actual_complete"}
    need(type(value) is dict and set(value)==fields and type(value["bytes"]) is int and
         0<value["bytes"]<=262144 and all(hex64(value[k]) for k in
         ("sha256","actual_receipt_sha256","report_sha256")) and value["source_probe_id"]==0 and
         type(value["source_probe_id"]) is int and value["source_allocation_family"]==family and
         value["source_checkpoint_sha256"]==EXPANSION and value["actual_complete"] is True and
         value["source_phase"]==("probe_train" if family==FAMILIES[0] else "pool_train"),
         "complete externally authenticated original R2 same-point expansion descriptor")


def validate_points(value):
    need(type(value) is dict and set(value)=={"bytes","sha256"} and
         type(value["bytes"]) is int and 0<value["bytes"]<=131072 and hex64(value["sha256"]),
         "whole finite paired-original-cohort input")


def validate_request(r):
    fields={"schema","family_id","phase","allocation_family","task_kind","split","runtime","price_grid",
            "scale","arm","probe_id","current_sha256","beta","baseline","expansion_source","points",
            "pool_origin","registration_sha256"}
    need(type(r) is dict and set(r)==fields and r["schema"]=="hepta.r3.science-request.v1" and
         r["family_id"]==FAMILY_ID,"one complete independently registered R3 request")
    need(r["task_kind"]=="restoration_epic16_known_damage_v1" and r["split"]=="train" and
         r["allocation_family"] in FAMILIES and r["runtime"]==RUNTIME and r["price_grid"]==PRICE_GRID and
         r["scale"]==["1","1"] and hex64(r["current_sha256"]) and hex64(r["registration_sha256"]) and
         type(r["probe_id"]) is int and 0<=r["probe_id"]<4,"fixed data, original primary price and finite probes")
    index=r["probe_id"];family=FAMILIES[index//2];arm=ARMS[index%2]
    need(r["phase"] in ("probe_train","pool_train"),"fixed four-probe mapping")
    if r["phase"]=="probe_train":
        need(r["allocation_family"]==family and r["arm"]==arm and r["current_sha256"]==EXPANSION and
             r["beta"]==["1","64"] and r["baseline"]==INITIAL_BASELINES[family] and
             r["pool_origin"] is None,"same rejected expansion, original admitted comparator and equal-work arms")
        validate_expansion_source(r["expansion_source"],family);validate_points(r["points"])
    else:
        p=r["pool_origin"]
        need(r["allocation_family"]!=family and r["arm"] is None and r["baseline"] is None and
             r["expansion_source"] is None and r["points"] is None and
             r["beta"]==["1","64"] and type(p) is dict and
             set(p)=={"probe_id","family","arm","scale","candidate_checkpoint_sha256","candidate_beta",
                     "actual_receipt_sha256","report_sha256","actual_candidate_complete"} and
             p["actual_candidate_complete"] is True and p["probe_id"]==index and p["family"]==family and
             p["arm"]==arm and p["scale"]==["1","1"] and p["candidate_checkpoint_sha256"]==r["current_sha256"] and
             p["candidate_beta"]==r["beta"] and
             hex64(p["actual_receipt_sha256"]) and hex64(p["report_sha256"]),
             "one complete R3 candidate under the other strong family, including HOLD candidates")


def read_points(rt,support,r):
    raw=rt.read("R3_POINTS.json",(r["points"]["bytes"],r["points"]["sha256"]),cap=131072)
    value=support.parse(raw)
    need(type(value) is dict and set(value)=={"schema","initial_gzip_base64","expansion_gzip_base64"} and
         value["schema"]=="hepta.r3.paired-point-originals.v1" and canonical(value)==raw,
         "one canonical wrapper of two complete original gzip byte strings")
    result=[];pins=[]
    for key,descriptor in (("initial_gzip_base64",r["baseline"]),("expansion_gzip_base64",r["expansion_source"])):
        encoded=value[key];size=descriptor["bytes"]
        need(type(encoded) is str and len(encoded)==4*((size+2)//3),"bounded complete base64 length")
        data=base64.b64decode(encoded,validate=True)
        need(base64.b64encode(data).decode("ascii")==encoded and
             len(data)==size and sha(data)==descriptor["sha256"],"canonical complete original gzip bytes")
        result.append(support.parse(support.gunzip(data,4194304)));pins.append(pin(data));check()
    return result[0],result[1],pins[0],pins[1],pin(raw)


def registration_expected(support,j1,self_pin,loader_pin,extra_pins,source_expansions,point_bundles):
    need(type(source_expansions) is dict and type(point_bundles) is dict and
         set(source_expansions)==set(point_bundles)==set(FAMILIES),"two fixed same-point source cohorts")
    for family in FAMILIES:
        validate_expansion_source(source_expansions[family],family);validate_points(point_bundles[family])
    return {"schema":"hepta.r3.value-anchored-repair-registration.v1","family_id":FAMILY_ID,
        "task_kind":"restoration_epic16_known_damage_v1","allocation_families":FAMILIES,
        "arms":ARMS,"price_grid":PRICE_GRID,"training_price":["1","1"],
        "initial_admitted_beta":["0","1"],"expansion_and_probe_beta":["1","64"],
        "trust_radius":["1","512"],"quality_guard_MSE":["1","1"],
        "trust_radius_scope":"F64 proposal only; final F32 is checked by original exact whole theta0 sphere",
        "coordinate_sweeps_maximum":64,"coordinate_bisections":48,"rows_removed":0,
        "update_subspace":{"shared_parameters":["head2_w","head2_b"],"rows":[4000,12000],
                          "words":136000,"all_other_parameter_bytes_frozen":True},
        "runtime":RUNTIME,"torch_config_sha256":TORCH_CONFIG,"common_checkpoint_sha256":COMMON,
        "expansion_checkpoint_sha256":EXPANSION,"origin_sha256":ORIGIN,
        "source_initializers":INITIAL_BASELINES,"source_expansions":source_expansions,
        "paired_point_bundles":point_bundles,
        "sources":{"caller":self_pin,"loader":loader_pin,"extra":extra_pins,
                   "original_science":{name:{"bytes":v[0],"sha256":v[1]} for name,v in support.SOURCES.items()}},
        "train_ids":list(j1.TRAIN_IDS),"fees":[["5","32"],["25","64"],["39","64"]],
        "limits":{"science_cpu_wall":[33,43],"publication_cpu_wall":[38,48],"CPU":[45,46],
                  "AS":[1073741824,1073741824],"FSIZE":[4194304,4194304],"NOFILE":[64,64],"CORE":[0,0],
                  "affinity":[0],"nice_minimum":15,"outer_H_memory_max":536870912,"child_wall_seconds":60,
                  "outer_H_wall_seconds":120},
        "input_caps":{"count":16,"total_bytes":8388608,"registration_bytes":8192,"request_bytes":4096,
                      "paired_point_wrapper_bytes":131072,"each_original_cohort_gzip_bytes":262144},
        "output_caps":{"total_bytes":7340032,"candidate_bytes":3308492,"cohort_bytes":262144,
                       "audit_bytes":2097152,"report_bytes":1048576},
        "scientific_budget":{"new_baseline_phases":0,"independent_training_probes":4,
             "counterfamily_pool_phases_maximum":4,"all_new_phases_maximum":8,
             "backwards_per_training_phase":40,"proxy_constraints_per_training_phase":24,
             "proxy_model_methods_per_training_phase":216,"proxy_codec_decodes_per_training_phase":24,
             "conditional_root_rounding_analyses_per_training_phase":16,
             "actual_positive_gate_methods_including_diagnostics":344,
             "actual_quality_calls_per_complete_forward":224,"new_encoder_calls":0,"new_encoder_VJP":0,
             "same_theta_beta_points_including_existing_initial_and_expansion_maximum":6,
             "family_reports_per_price_pool_including_existing_sources_maximum":12,
             "existing_source_runs_not_counted_as_new_executions":True},
        "acceptance":{"all_three_prices_original_quality_domain_and_control_gates":True,
             "all827123_original_theta0_ball":True,"selected_fine64_objective_strict_margin":["1","4294967296"],
             "selected_fine64_gross_quality_strict_margin":["0","1"],"actual_changed_integer_coordinates_required":True,
             "finite_dual_or_proxy_pass_is_not_acceptance":True,
             "HOLD_keeps_original_admitted_theta7_beta0_not_expansion":True},
        "claims":{"restoration_only":True,"first_generation_supported":False,"original_R1_and_R2_changed":False,
             "original_theta0_ball_preserved":True,"target_free_inference":True,"text_copied":True,
             "actual_all96_and_original_domain_gates":True,"strong_adaptive_vertex_same_theta_pool":True,
             "source_receipt_authentication_by_ROOT":True,"UNKNOWN_not_closed":True,"automatic_probe_replay":False,
             "EVAL_used_for_training_or_selection":False,"EVAL_actual_execution_in_this_registration":False,
             "future_locked_EVAL_and_full_media_cold_pending":True,"global_optimum_claimed":False,
             "physical_fractional_compute_claimed":False,"CPU_calibrated_prices_claimed":False,
             "finite_float_dual_gap_is_estimated":True,"integer_value_anchored_surrogate_not_actual_derivative":True,
             "terminal_Q32_values_and_fine64_masses_anchored_in_proxy":True,
             "full_both_objective_gradients_measured_at_same_point":True,
             "expansion_source_authenticity_external_not_proved_by_JSON_descriptor":True}}


def science(rt,support,loader_raw,protocol_before):
    request_raw=rt.read("R3_REQUEST.json",cap=4096);r=support.parse(request_raw);validate_request(r);check()
    need(rt.read("J1_LOADER.py",LOADER)==loader_raw,"same whole qualified loader")
    reg_raw=rt.read("R3_REGISTRATION.json",cap=8192)
    need(sha(reg_raw)==r["registration_sha256"],"whole finite independent R2 registration")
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
    registration=support.parse(reg_raw)
    need(registration==registration_expected(support,j1,pin(own_raw),pin(loader_raw),extra_pins,
         registration["source_expansions"],registration["paired_point_bundles"]),
         "whole new registration and every fixed scientific source identity")
    if r["phase"]=="probe_train":
        need(r["expansion_source"]==registration["source_expansions"][r["allocation_family"]] and
             r["points"]==registration["paired_point_bundles"][r["allocation_family"]],
             "complete request bound to the pre-frozen actual expansion sources")
    j1.set_cost(["1","1"])
    current=rt.read("CURRENT.f32",(3308492,r["current_sha256"]));origin=rt.read("THETA0.f32",support.ORIGIN)
    ball=j1.exact_ball(current,origin,check);need(ball["inside"],"unchanged original full theta0-centred sphere")
    packets,cache=support.load_bank(rt,torch,codec,j1,"train");check()
    beta=j1.frac(r["beta"]);scale=j1.frac(r["scale"]);family=r["allocation_family"]
    def sink(video_id,tree,scored,audit):
        need(video_id==j1.TRAIN_IDS[len(AUDIT)],"all actual TRAIN8 contexts in fixed order")
        AUDIT.append(audit)
    def proposal_sink(raw,metadata):
        STAGED_CANDIDATE.update(expected_bytes=len(raw),expected_sha256=sha(raw),proposal=metadata)
        STAGED_CANDIDATE["artifact"]=rt.write("R3_CANDIDATE.f32",raw,3308492)
    baseline_pin=None;expansion_pin=None;points_pin=None;step_report=None;evaluation=None
    if r["phase"]=="probe_train":
        baseline,expanded,baseline_pin,expansion_pin,points_pin=read_points(rt,support,r)
        need(baseline["beta"]==["0","1"] and expanded["beta"]==r["beta"]==["1","64"] and
             baseline["checkpoint_sha256"]==COMMON and expanded["checkpoint_sha256"]==sha(current)==EXPANSION,
             "original admitted comparator and distinct actual rejected expansion")
        candidate,bundle,step_report=core.r3_probe(current,origin,packets,baseline,expanded,
                                                 family,r["arm"],check,sink,proposal_sink)
        evaluation=step_report.get("candidate_evaluation");status=step_report["status"]
        candidate_sha=sha(candidate);next_sha=step_report["next_checkpoint_sha256"];next_beta=step_report["next_beta"]
        need(STAGED_CANDIDATE.get("artifact",{}).get("sha256")==candidate_sha,"complete actual candidate already published")
    else:
        model=modules["neural_media_model"].from_checkpoint(current,j1.layout_for(current))
        evaluation=core.evaluate_family_train8(model,packets,family,beta,check,sink)
        unchanged,_=model.checkpoint();need(unchanged==current,"same-theta opposite family changes no parameter")
        bundle=core.cohort_bundle(current,evaluation);status="POOL_COMPLETE"
        candidate_sha=None;next_sha=sha(current);next_beta=r["beta"]
    check()
    expected_names=set(support.SOURCES)|set(EXTRA_SOURCES)|{
        "ENCODER_ACTUAL.json","THETA0.f32","CURRENT.f32","BANK_ORIGINALS.tar.gz","J1_LOADER.py",
        "R3_REGISTRATION.json","R3_REQUEST.json"}
    if r["phase"]=="probe_train":expected_names.add("R3_POINTS.json")
    need(set(rt.inputs)==expected_names and len(rt.inputs)==(16 if r["phase"]=="probe_train" else 15),
         "whole exact bounded private input inventory")
    rt.unchanged();check()
    need(rt.whole(own_path,len(own_raw),True)==own_raw,"whole caller postimage")
    for name,raw in protocol_before.items():
        need(rt.whole(os.path.join(rt.work,name),len(raw),True)==raw,"actual protocol originals unchanged")
    limits={"RLIMIT_CPU":[45,46],"RLIMIT_AS":[1073741824]*2,"RLIMIT_FSIZE":[4194304]*2,
            "RLIMIT_NOFILE":[64]*2,"RLIMIT_CORE":[0,0]}
    observed={key:list(resource.getrlimit(getattr(resource,key))) for key in limits}
    need(observed==limits and sorted(os.sched_getaffinity(0))==[0] and os.getpriority(os.PRIO_PROCESS,0)>=15,
         "same actual scientific resource profile")
    configuration=sha(torch.__config__.show().encode())
    need(configuration==TORCH_CONFIG and torch.get_num_threads()==torch.get_num_interop_threads()==1,
         "same actual CPU backend and thread configuration")
    prices=[] if evaluation is None else evaluation["price_family"]
    logical=bool(prices) and all(row["assessment"]["eligible"] for row in prices)
    if step_report is not None:
        step_report=dict(step_report);step_report.pop("candidate_evaluation",None)
    report={"schema":SCHEMA,"science_completed":True,"status":status,"phase":r["phase"],
        "family_id":FAMILY_ID,"allocation_family":family,"input_beta":r["beta"],"scale":r["scale"],
        "price_grid":PRICE_GRID,"arm":r["arm"],"probe_id":r["probe_id"],"registration_sha256":sha(reg_raw),
        "current_checkpoint_sha256":sha(current),"candidate_checkpoint_sha256":candidate_sha,
        "next_checkpoint_sha256":next_sha,"next_beta":next_beta,"baseline":baseline_pin,"ball_before":ball,
        "expansion_cohort":expansion_pin,"paired_points":points_pin,
        "original_admitted_checkpoint_sha256":COMMON,"current_is_expansion_not_incumbent":r["phase"]=="probe_train",
        "context_ids":list(j1.TRAIN_IDS),"cache":cache,"raw_input_quality":[p["raw_quality"] for p in packets],
        "logical_eligible":logical,"step_report":step_report,
        "price_family":[{"scale":row["scale"],"assessment":support.summary_assessment(row["assessment"],j1)} for row in prices],
        "evaluation_counts":None if evaluation is None else {key:evaluation[key] for key in
            ("actual_counts","production_model_methods","extra_vertex_model_methods","completed_model_methods",
             "actual_quality_calls","reconstructed_actual_actor_records","all_exact_math_calls","public_grouping")},
        "method_attempt_counters":j1.RUN_TALLIES,"residual_quality_attempts":core.R1_TALLIES,
        "input_validation_codec_decodes":cache["actual_validation_codec_decodes"],
        "new_encoder_calls":0,"new_encoder_VJP_calls":0,"new_backward_attempts":j1.RUN_TALLIES["proxy"].get("backward",0),
        "new_optimization_proposals":int(r["phase"]=="probe_train"),"new_parameter_words":0,
        "restoration_only":True,"missing_or_first_generation_supported":False,"text_copied":True,
        "input_postimages_whole_equal":True,"protocol_attestation_and_resources_untouched":True,
        "caller_source":pin(own_raw),"extra_sources":extra_pins,"actual_process_limits":observed,
        "runtime":{"python":sys.version.split()[0],"torch":torch.__version__,"device":"cpu","torch_config_sha256":configuration},
        "source_receipt_authentication":"ROOT external full original initializer, R2 same-point expansion and candidate pool receipt authentication; caller validates full original cohort bytes, hashes and fixed source descriptors.",
        "source_receipts_independently_authenticated_here":False,"EVAL_used_for_proposal_or_selection":False,
        "full_media_cold_verification_pending":True,"locked_EVAL_execution_pending":True,
        "free_STOP_global_optimum_claimed":False,"physical_fractional_compute_claimed":False,
        "same_theta_pool_origin":r["pool_origin"],"all_original_studies_preserved":True,
        "original_R1_registration_changed":False,"original_R2_registration_changed":False,
        "proxy_feasibility_is_not_actual_admission":True,"integer_value_anchoring_is_not_codec_differentiation":True}
    check()
    return report,{"bundle":bundle,"audit":{"schema":"hepta.r3.full-audit.v1","family":family,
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
        aux={"bundle":None,"audit":{"schema":"hepta.r3.full-audit.v1","partial":True,"contexts":AUDIT}}
    if rt is None:
        print(json.dumps({"schema":SCHEMA,"status":"NO_PRIVATE_WORK_DIRECTORY","exit_code":1,
                          "error_type":report.get("error_type"),"error":report.get("error")},sort_keys=True),flush=True)
        return 1
    try:
        check(True)
        if aux["bundle"] is not None:
            raw=gzip.compress(canonical(aux["bundle"]),compresslevel=6,mtime=0)
            rt.write("R3_COHORT.json.gz",raw,262144);check(True)
        raw=gzip.compress(canonical(aux["audit"]),compresslevel=6,mtime=0)
        rt.write("R3_AUDIT.json.gz",raw,2097152);check(True)
        use=resource.getrusage(resource.RUSAGE_SELF)
        report.update(artifacts=list(rt.outputs),request_and_source_inputs=[
            {"name":name,"bytes":len(raw),"sha256":sha(raw)} for name,raw in rt.inputs.items()],
            exit_code=exit_code,actual_cpu_seconds=time.process_time(),actual_wall_seconds=time.monotonic()-START,
            peak_process_rss_bytes=use.ru_maxrss*1024,
            metric_scope="Observed before final result publication; whole-process terminal resources are owned by the outer carrier.",
            all_listed_artifacts_whole_readback=True,logical_status_requires_separate_admission=True,
            full_media_cold_verification_pending=True)
        result=rt.write("R3_RESULT.json",canonical(report),1048576);check(True)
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
