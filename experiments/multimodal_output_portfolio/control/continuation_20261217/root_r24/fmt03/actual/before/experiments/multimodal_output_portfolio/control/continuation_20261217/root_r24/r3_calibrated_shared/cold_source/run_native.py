"""Separate R3 cold-forward media qualification using the frozen seven-leaf producer.
No training, encoder call, parameter proposal or original registration mutation.
The original sphere is transferred only by complete qualified candidate byte identity.
"""
import hashlib,json,os,re,resource,stat,struct,sys,time,traceback,types
START=time.monotonic()
SCHEMA="hepta.r3.cold-forward.v1"
FAMILY="R3_cold_forward_qualification_v1"
LOADER=(29784,"0c9d83017c12894289754ffbadb31c95f39b51f3428e4a6fec7d2ab7ad506548")
EXTRA_SOURCES={
 "j4_allocation.py":(10682,"2d3eb109dae886f058b3675111004952069de4aa7855ea55a4c450863531aa96"),
 "j4_seven_assessment.py":(32310,"52e440779971eebe429ba2c1ed061aa32237c9e1d1e316ff9fd9c06467bee4dd"),
 "r1_native_residual.py":(7673,"a1e927a2f0c2054c963259d4bf1f6f2d4f881a275c254cb458d70ed71512a48d"),
 "r1_core.py":(101376,"dfd83365a736e7fb348431bce42c9acec708e45a2b09f06e1ffbc76976f683a8")
}
RUNTIME={"python":"3.12.3","torch":"2.14.1+cpu","device":"cpu"}
TORCH_CONFIG="cd818ce1023b8ac3851c5dfc430f9b0c42fcf72d1d3fe1caba197aae9e73e0cc"
STUDY_REG={"bytes":7179,"sha256":"7afe555eb25f708e53b4feb8ac832370d9739cad90a3dabbe94fa69290e94111","git_blob":"2f4de0b0678e831e2f89944071cbaca75b8d1e04"}
WARM_SCOPE={"core":"27a83e4f1de683f6315143cc554983ebfd31b722","caller":"8353e6e02519ed20360930ea549d5424b5757c9e","outer":"b6abc546b56bf175ea0943ebd0798bbea1f9aac0","registration":STUDY_REG["git_blob"]}
FAMILIES=("adaptive_vertex","simultaneous_dyadic16")
MAGIC=b"HEPTAR3COLDv1\0\0\0"
MEDIA_CAP=3642468
RESULT_CAP=32768
INPUT_WORST=8273965
CONTEXT_RECORDS=[]
MEDIA_BUFFER=bytearray()
MEDIA_SHARDS=0
MEDIA_RECORDS=0

def need(v,why):
    if not v:raise ValueError(why)

def check(publish=False):
    need(time.process_time()<=(38 if publish else 33) and time.monotonic()-START<=(48 if publish else 43),
         "unchanged complete cold qualification CPU/wall budget")

def sha(raw):return hashlib.sha256(raw).hexdigest()

def pin(raw):return {"bytes":len(raw),"sha256":sha(raw),"git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}

def canonical(value):return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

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

def embedded(row,cap,identity=None):
    need(type(row) is dict and set(row)=={"content","bytes","sha256","git_blob"} and
         type(row["content"]) is str,"complete embedded original text")
    raw=row["content"].encode("utf-8")
    need(0<len(raw)<=cap and pin(raw)=={k:row[k] for k in ("bytes","sha256","git_blob")},
         "whole bounded embedded identity")
    if identity is not None:need(pin(raw)==identity,"fixed complete embedded original")
    return raw

def expected_registration(own_pin,support,j1,extra_pins):
    return {"schema":"hepta.r3.cold-qualification-registration.v1","family_id":FAMILY,
        "original_study_registration":STUDY_REG,"warm_source_scope":WARM_SCOPE,
        "qualification_caller":own_pin,"loader":{"bytes":LOADER[0],"sha256":LOADER[1],"git_blob":"ca73850f68c5376e256ae06c2db56c0aa76d4ce4"},
        "extra_sources":extra_pins,
        "original_science_sources":{n:{"bytes":v[0],"sha256":v[1]} for n,v in support.SOURCES.items()},
        "runtime":RUNTIME,"torch_config_sha256":TORCH_CONFIG,"allocation_families":list(FAMILIES),
        "warm_phase_order":["probe_train","pool_train"],"probe_ids":[0,1,2,3],
        "origin_family_rule":"probe_id//2; pool target family is the opposite",
        "beta":["1","64"],"train_ids":list(j1.TRAIN_IDS),"price_grid":[["1","1"],["1","2"],["1","4"]],
        "budget":{"maximum_cold_jobs":8,"contexts":8,"physical_leaves":56,"payload_instances":224,
                  "production_model_methods":248,"vertex_diagnostic_model_methods":96,"all_model_methods":344,
                  "actual_quality_calls":224,"input_validation_codec_decodes":64,
                  "new_encoder_calls":0,"new_encoder_VJP_calls":0,"new_gradients":0,"new_updates":0},
        "resources":{"science_CPU_wall":[33,43],"publication_CPU_wall":[38,48],"child_CPU":[45,46],
            "child_wall":60,"child_AS":1073741824,"child_FSIZE":4194304,"child_NOFILE":64,"child_CORE":0,
            "affinity":[0],"nice_minimum":15,"additional_H_memory":536870912,"additional_H_CPU_percent":100,"outer_H_wall":120},
        "inputs":{"max_files":16,"max_file_bytes":4194304,"max_total_bytes":8388608,
            "maximum_declared_worst_case_bytes":INPUT_WORST,"warm_receipt_cap":1048576,"cohort_cap":262144,
            "audit_cap":2097152,"request_cap":16384,"origin_reloaded":False,
            "sphere_scope":"Whole identical candidate and unchanged post-forward bytes preserve the original qualified exact sphere; no new origin read or sphere recomputation."},
        "media":{"magic_hex":MAGIC.hex(),"record_header":"<BBHI","contexts_per_shard":4,"shards":2,
            "maximum_shard_bytes":MEDIA_CAP,"maximum_media_bytes":7284936,"result_cap":RESULT_CAP,
            "maximum_total_outputs_bytes":7317704,"original_output_cap":7340032,"keep_all_payload_instances":True},
        "scope":{"qualification_only":True,"original_study_changed":False,"warm_raw_media_available":False,
            "whole_warm_receipt_authenticated_by_ROOT":True,"actual_media_vs_all_warm_descriptors_required":True,
            "independent_media_decode_and_math_after_native_required":True,"targets_only_for_scoring":True,
            "foundation_encoder_VJP_claimed":False,"global_optimum_claimed":False,"silent_retry":False}}

def read_request(rt,support):
    raw=rt.read("COLD_REQUEST.json",cap=16384);r=support.parse(raw)
    fields={"schema","family_id","runtime","warm_phase","probe_id","allocation_family","beta",
            "current_checkpoint","study_request","study_registration","qualification_registration","warm"}
    need(type(r) is dict and set(r)==fields and r["schema"]=="hepta.r3.cold-forward-request.v1" and
         r["family_id"]==FAMILY and r["runtime"]==RUNTIME and
         r["warm_phase"] in ("probe_train","pool_train") and type(r["probe_id"]) is int and 0<=r["probe_id"]<4 and
         r["beta"]==["1","64"],"fixed single R3 cold qualification")
    family=r["probe_id"]//2
    if r["warm_phase"]=="pool_train":family=1-family
    need(r["allocation_family"]==FAMILIES[family],"original origin index and correct cold family")
    study_raw=embedded(r["study_request"],4096)
    reg_raw=embedded(r["study_registration"],8192,STUDY_REG)
    q=support.parse(study_raw);reg=support.parse(reg_raw)
    need(q["schema"]=="hepta.r3.science-request.v1" and q["family_id"]=="R3_integer_anchored_audio_repair_v1" and
         q["phase"]==r["warm_phase"] and q["probe_id"]==r["probe_id"] and q["allocation_family"]==r["allocation_family"] and
         q["beta"]==r["beta"] and q["registration_sha256"]==STUDY_REG["sha256"] and
         q["runtime"]==RUNTIME and q["split"]=="train" and q["task_kind"]=="restoration_epic16_known_damage_v1" and
         q["price_grid"]==[["1","1"],["1","2"],["1","4"]] and q["scale"]==["1","1"],
         "whole frozen original study request, role and registration")
    return r,q,study_raw,reg_raw,reg

def read_warm(rt,support,r,q,current):
    warm=r["warm"]
    need(type(warm) is dict and set(warm)=={"native_job","native_request","receipt","cohort","audit"} and
         type(warm["native_job"]) is str and re.fullmatch(r"[0-9a-f]+-[0-9a-f]+-[0-9a-f]+",warm["native_job"]) is not None,
         "one actual completed original native identity")
    result={}
    for key,name,cap in (("receipt","WARM_RECEIPT.json",1048576),("cohort","WARM_COHORT.json.gz",262144),("audit","WARM_AUDIT.json.gz",2097152)):
        p=warm[key]
        need(type(p) is dict and set(p)=={"bytes","sha256","git_blob"} and type(p["bytes"]) is int and 0<p["bytes"]<=cap,
             "complete bounded original evidence pin")
        data=rt.read(name,(p["bytes"],p["sha256"]),cap);need(pin(data)==p,"whole warm evidence Git identity")
        result[key]=data
    receipt=support.parse(result["receipt"])
    need(receipt["schema"]=="hepta.r3.completed-probe-independent.v1" and receipt["passed"] is True and
         receipt["phase"]==r["warm_phase"] and receipt["allocation_family"]==r["allocation_family"] and
         receipt["probe_id"]==r["probe_id"] and receipt["native_job"]==warm["native_job"] and
         receipt["all_output_bytes_received_and_verified"] is True and receipt["candidate_assessment_completed"] is True and
         receipt["scientific_status"] in ("ACCEPT","HOLD","POOL_COMPLETE") and
         receipt["request"]==warm["native_request"],"ROOT-qualified complete warm candidate, never UNKNOWN or unassessed")
    candidate=receipt["candidate"] if r["warm_phase"]=="probe_train" else receipt["current"]
    need(candidate==r["current_checkpoint"]==pin(current) and receipt["candidate_beta"]==r["beta"] and
         receipt["candidate_sphere"]["inside"] is True and receipt["origin"]["bytes"]==support.ORIGIN[0] and
         receipt["origin"]["sha256"]==support.ORIGIN[1] and
         receipt["cohort_gzip"]==warm["cohort"] and receipt["audit_gzip"]==warm["audit"] and
         all(receipt["source_scope"][k]==v for k,v in WARM_SCOPE.items()),
         "same actual candidate, original sphere and complete immutable production source scope")
    need(receipt["completed_model_methods"]==344 and
         (receipt["current"]["sha256"]==q["current_sha256"]) and
         (receipt["scientific_status"] in ("ACCEPT","HOLD") if r["warm_phase"]=="probe_train" else receipt["scientific_status"]=="POOL_COMPLETE"),
         "correct input/output point roles and complete warm method count")
    braw=support.gunzip(result["cohort"],4194304);araw=support.gunzip(result["audit"],16777216)
    need(pin(braw)==receipt["cohort_decoded"] and pin(araw)==receipt["audit_decoded"],"whole decoded original warm bytes")
    bundle=support.parse(braw);audit=support.parse(araw)
    need(bundle["schema"]=="hepta.r1.seven-leaf-baseline.v1" and bundle["family"]==r["allocation_family"] and
         bundle["beta"]==r["beta"] and bundle["checkpoint_sha256"]==sha(current) and len(bundle["items"])==8 and
         bundle["price_grid"]==[["1","1"],["1","2"],["1","4"]],
         "same whole seven-leaf warm candidate cohort")
    need(audit["schema"]=="hepta.r3.full-audit.v1" and audit["family"]==r["allocation_family"] and
         audit["phase"]==r["warm_phase"] and len(audit["contexts"])==8 and len(audit["price_family"])==3 and
         [row["scale"] for row in audit["price_family"]]==bundle["price_grid"],
         "complete actual warm audit and all three prices")
    family=[{"scale":row["scale"],"assessment_sha256":sha(canonical(row["assessment"])),
             "eligible":row["assessment"]["eligible"]} for row in audit["price_family"]]
    need([row["assessment_sha256"] for row in family]==bundle["assessment_hashes"] and
         all(row["eligible"] for row in family)==receipt["logical_eligible"],
         "whole warm cohort hashes and exact all-price eligibility")
    return {"receipt":receipt,"bundle_raw":braw,"bundle":bundle,"contexts":audit["contexts"],
            "family":family,"grouping":receipt["public_grouping"],"sphere":receipt["candidate_sphere"],
            "cohort_pin":warm["cohort"],"audit_pin":warm["audit"],"receipt_pin":warm["receipt"]}


def science(rt,support,loader_raw,protocol_before):
    global MEDIA_BUFFER,MEDIA_SHARDS,MEDIA_RECORDS
    r,q,study_raw,study_reg_raw,study_reg=read_request(rt,support)
    need(rt.read("J1_LOADER.py",LOADER)==loader_raw,"whole unchanged original loader")
    own_path=os.path.abspath(__file__);need(os.path.realpath(own_path)==own_path,"ordinary qualification source")
    own_raw=rt.whole(own_path,65536)
    torch,modules=support.load_sources(rt,q);check()
    extra_pins={}
    for name,identity in EXTRA_SOURCES.items():
        raw=rt.read(name,identity);key=name[:-3]
        need(key not in sys.modules,"fresh frozen seven-leaf science module")
        module=types.ModuleType(key);module.__file__=os.path.join(rt.root,name)
        sys.modules[key]=module;exec(compile(raw,module.__file__,"exec"),module.__dict__)
        modules[key]=module;extra_pins[name]=pin(raw)
    j1=modules["joint_core"];core=modules["r1_core"];codec=modules["neural_media_codecs"]
    need(study_reg["sources"]["extra"]==extra_pins and study_reg["sources"]["loader"]==pin(loader_raw) and
         study_reg["sources"]["original_science"]=={n:{"bytes":v[0],"sha256":v[1]} for n,v in support.SOURCES.items()},
         "unchanged complete scientific source closure")
    regraw=embedded(r["qualification_registration"],8192)
    need(support.parse(regraw)==expected_registration(pin(own_raw),support,j1,extra_pins),"separate fixed cold contract")
    need(support.MAX_INPUT==8388608 and support.MAX_OUTPUT==7340032 and len(MAGIC)==16,"unchanged original caps")
    cp=r["current_checkpoint"]
    need(type(cp) is dict and set(cp)=={"bytes","sha256","git_blob"} and cp["bytes"]==3308492,"whole checkpoint")
    current=rt.read("CURRENT.f32",(cp["bytes"],cp["sha256"]));need(pin(current)==cp,"actual candidate bytes")
    warm=read_warm(rt,support,r,q,current)
    need(warm["bundle"]["context_ids"]==list(j1.TRAIN_IDS),"fixed TRAIN8")
    j1.set_cost(["1","1"])
    packets,cache=support.load_bank(rt,torch,codec,j1,"train");check()
    model=modules["neural_media_model"].from_checkpoint(current,j1.layout_for(current))
    def sink(video_id,tree,scored,audit):
        global MEDIA_BUFFER,MEDIA_SHARDS,MEDIA_RECORDS
        index=len(CONTEXT_RECORDS)
        need(index<8 and video_id==j1.TRAIN_IDS[index],"one complete ordered actual cold context")
        if index%4==0:
            need(not MEDIA_BUFFER,"no previous unpublished media shard")
            MEDIA_BUFFER.extend(MAGIC)
        payloads=tree["payloads"];reference=warm["contexts"][index]
        need(len(payloads)==len(audit["payloads"])==len(reference["payloads"])==28 and
             len(audit["leaves"])==len(reference["leaves"])==7 and
             len(audit["child_public_sha256"])==len(reference["child_public_sha256"])==2,
             "whole seven-leaf dimensions before every comparison")
        for ident,payload in enumerate(payloads):
            check();raw=payload["raw"];mode=payload["mode"]
            need(type(raw) is bytes and 0<=len(raw)<=32768 and mode==ident%4 and (mode==0 or len(raw)>0) and
                 payload["sha256"]==sha(raw),"whole actual produced media bytes")
            MEDIA_BUFFER.extend(struct.pack("<BBHI",index,mode,ident,len(raw)));MEDIA_BUFFER.extend(raw)
            need(len(MEDIA_BUFFER)<=MEDIA_CAP,"fixed full media shard cap")
            MEDIA_RECORDS+=1
        observed=canonical(audit);expected=canonical(reference)
        descriptors_equal=sum(a==b for a,b in zip(audit["payloads"],reference["payloads"]))
        quality_equal=sum(a["quality"]==b["quality"] for a,b in zip(audit["leaves"],reference["leaves"]))
        histories_equal=(audit["root_public_sha256"]==reference["root_public_sha256"] and
                         audit["child_public_sha256"]==reference["child_public_sha256"])
        CONTEXT_RECORDS.append({"video_id":video_id,"context":index,"payload_count":len(payloads),
            "payload_raw_bytes":sum(len(x["raw"]) for x in payloads),"complete_native_audit_equal":observed==expected,
            "actual_audit_sha256":sha(observed),"warm_audit_sha256":sha(expected),
            "payload_descriptors_equal":descriptors_equal,"leaf_quality_rows_equal":quality_equal,
            "actual_public_histories_equal":histories_equal,
            "actual_root_public_sha256":audit["root_public_sha256"],
            "actual_root_state_f32_hex":audit["nodes"][0]["state_f32_hex"],
            "actual_root_allocation_counts":audit["controls"][0]["allocation_counts"],
            "actual_child_public_sha256":audit["child_public_sha256"],
            "actual_counts":tree["counters"],"diagnostic_counters":audit["diagnostic_counters"]})
        if index%4==3:
            name="R3_COLD_MEDIA_"+str(index//4)+".bin"
            rt.write(name,bytes(MEDIA_BUFFER),MEDIA_CAP);MEDIA_BUFFER.clear();MEDIA_SHARDS+=1
        check()
    evaluation=core.evaluate_family_train8(model,packets,r["allocation_family"],j1.frac(r["beta"]),check,sink)
    need(len(CONTEXT_RECORDS)==8 and MEDIA_SHARDS==2 and MEDIA_RECORDS==224 and not MEDIA_BUFFER,"all actual media")
    new_family=[{"scale":v["scale"],"assessment_sha256":sha(canonical(v["assessment"])),
                 "eligible":v["assessment"]["eligible"]} for v in evaluation["price_family"]]
    bundle=core.cohort_bundle(current,evaluation)
    bundle_equal=canonical(bundle)==warm["bundle_raw"];family_equal=new_family==warm["family"]
    grouping_equal=evaluation["public_grouping"]==warm["grouping"]
    unchanged,_=model.checkpoint();parameters_equal=unchanged==current
    expected={k:sum(v["actual_counts"][k] for v in CONTEXT_RECORDS) for k in core.FIELDS};expected["pre_flow"]+=96
    need(expected==evaluation["actual_counts"] and evaluation["production_model_methods"]==248 and
         evaluation["extra_vertex_model_methods"]==96 and evaluation["completed_model_methods"]==344 and
         evaluation["actual_quality_calls"]==224 and evaluation["reconstructed_actual_actor_records"]==96,"same full forward budget")
    tallies=j1.RUN_TALLIES
    need(set(tallies)=={"actual","proxy"} and set(tallies["actual"])<=set(expected) and
         all(tallies["actual"].get(k,0)==v for k,v in expected.items()) and tallies["proxy"]=={} and
         core.R1_TALLIES=={"quality_attempts":224},"every real call, zero gradient or optimization")
    native_match=parameters_equal and bundle_equal and family_equal and grouping_equal and all(v["complete_native_audit_equal"] for v in CONTEXT_RECORDS)
    cold_eligible=all(v["assessment"]["eligible"] for v in evaluation["price_family"])
    input_names=set(support.SOURCES)|set(EXTRA_SOURCES)|{"ENCODER_ACTUAL.json","CURRENT.f32","BANK_ORIGINALS.tar.gz",
        "J1_LOADER.py","WARM_COHORT.json.gz","WARM_AUDIT.json.gz","WARM_RECEIPT.json","COLD_REQUEST.json"}
    need(set(rt.inputs)==input_names and len(rt.inputs)==16 and sum(map(len,rt.inputs.values()))<=INPUT_WORST,"whole sixteen-file input")
    rt.unchanged();check()
    need(rt.whole(own_path,len(own_raw),True)==own_raw,"whole qualification source postimage")
    for name,raw in protocol_before.items():
        need(rt.whole(os.path.join(rt.work,name),len(raw),True)==raw,"unchanged protocol evidence")
    limits={"RLIMIT_CPU":[45,46],"RLIMIT_AS":[1073741824]*2,"RLIMIT_FSIZE":[4194304]*2,
            "RLIMIT_NOFILE":[64]*2,"RLIMIT_CORE":[0,0]}
    actual_limits={key:list(resource.getrlimit(getattr(resource,key))) for key in limits}
    need(actual_limits==limits and sorted(os.sched_getaffinity(0))==[0] and os.getpriority(os.PRIO_PROCESS,0)>=15,
         "unchanged actual scientific process limits")
    configuration=sha(torch.__config__.show().encode())
    need(configuration==TORCH_CONFIG and torch.get_num_threads()==torch.get_num_interop_threads()==1,
         "same actual backend and single-thread semantics")
    report={"schema":SCHEMA,"status":"COLD_FORWARD_COMPLETE","qualification_execution_completed":True,
        "native_warm_match":bool(native_match),"warm_phase":r["warm_phase"],"probe_id":r["probe_id"],"allocation_family":r["allocation_family"],"beta":r["beta"],"family_id":FAMILY,
        "original_study_registration":pin(study_reg_raw),"original_study_request":pin(study_raw),"qualification_registration_sha256":sha(regraw),
        "original_native_request":r["warm"]["native_request"],"warm_native_job":r["warm"]["native_job"],
        "warm_receipt":r["warm"]["receipt"],"warm_cohort":r["warm"]["cohort"],"warm_audit":r["warm"]["audit"],
        "context_ids":list(j1.TRAIN_IDS),"contexts":CONTEXT_RECORDS,"public_grouping":evaluation["public_grouping"],
        "complete_cohort_equal":bundle_equal,"public_grouping_equal":grouping_equal,"all_three_price_assessments_equal":family_equal,
        "actual_three_price_assessments":new_family,"actual_cohort_sha256":sha(canonical(bundle)),
        "current_checkpoint":pin(current),"post_forward_checkpoint":pin(unchanged),
        "model_parameters_whole_unchanged":parameters_equal,"original_sphere_transferred_by_exact_checkpoint_identity":parameters_equal,
        "warm_candidate_sphere":warm["sphere"],"origin_parameters_reloaded":False,
        "original_warm_logical_eligible":warm["receipt"]["logical_eligible"],
        "cold_actual_logical_eligible":cold_eligible,
        "media_format":{"magic_hex":MAGIC.hex(),"record_header":"<BBHI","shards":2,
                        "all_payload_instances":MEDIA_RECORDS,"maximum_each_bytes":MEDIA_CAP},
        "actual_method_attempt_counters":tallies,"completed_actual_calls_with_zero_keys":expected,
        "production_model_methods":248,"vertex_diagnostic_model_methods":96,"completed_model_methods":344,
        "actual_quality_calls":224,"residual_quality_attempts":core.R1_TALLIES,"all_exact_math_calls":evaluation["all_exact_math_calls"],
        "cache":cache,"input_validation_codec_decodes":cache["actual_validation_codec_decodes"],
        "new_encoder_calls":0,"new_encoder_VJP_calls":0,"new_gradient_calls":0,"new_parameter_updates":0,"training_runs":0,
        "original_study_sources_changed":False,"all_actual_generated_media_raw_bytes_retained":True,
        "independent_full_media_decode_pending":True,"full_cold_qualification_claimed":False,
        "historical_warm_raw_bytes_available":False,"comparison_scope":"Fresh raw media versus all historical warm byte-hash/size descriptors and entire native audit; no unavailable historical raw bytes are claimed.",
        "warm_receipt_authentication_scope":"ROOT froze a complete independently replayed original result. This child binds its whole body; it does not query or authenticate remote provider state.",
        "runtime":{"python":sys.version.split()[0],"torch":torch.__version__,"device":"cpu","single_thread":True,
                   "torch_config_sha256":configuration,"actual_affinity_cpus":[0]},
        "actual_process_limits":actual_limits,"caller_source":pin(own_raw),
        "frozen_warm_source_scope":WARM_SCOPE,"extra_sources":extra_pins,"input_postimages_whole_equal":True,
        "protocol_attestation_and_resources_untouched":True}
    check();return report

def main():
    global MEDIA_BUFFER
    need(len(sys.argv)==1,"zero-argv separate qualification entry")
    rt=None;exit_code=1
    report={"schema":SCHEMA,"status":"NOT_STARTED","qualification_execution_completed":False,"native_warm_match":False}
    try:
        support,loader_raw=load_support()
        rt=support.Runtime();check()
        protocol_before={name:rt.whole(os.path.join(rt.work,name),131072)
                         for name in ("hepta-input-attestation.json","hepta-process-resources.json")}
        report=science(rt,support,loader_raw,protocol_before);exit_code=0
    except Exception as error:
        module=sys.modules.get("joint_core")
        report={"schema":SCHEMA,"status":"COLD_FORWARD_INCOMPLETE","qualification_execution_completed":False,
                "native_warm_match":False,"error_type":type(error).__name__,"error":str(error)[:2048],
                "traceback":traceback.format_exc()[-4096:],"completed_contexts":len(CONTEXT_RECORDS),
                "contexts":CONTEXT_RECORDS,"attempted_media_records":MEDIA_RECORDS,
                "actual_method_attempt_counters":None if module is None else module.RUN_TALLIES,
                "all_actual_generated_media_raw_bytes_retained":False,
                "independent_full_media_decode_pending":True,"full_cold_qualification_claimed":False,
                "model_success_claimed":False,"new_encoder_calls":0,"new_gradient_calls":0,"training_runs":0}
    if rt is None:
        print(json.dumps({"schema":SCHEMA,"status":"NO_PRIVATE_WORK_DIRECTORY","exit_code":1,
                          "qualification_execution_completed":False,"error_type":report.get("error_type"),
                          "error":report.get("error")},sort_keys=True),flush=True)
        return 1
    try:
        check(True)
        if MEDIA_BUFFER:
            rt.write("R3_COLD_MEDIA_PARTIAL.bin",bytes(MEDIA_BUFFER),MEDIA_CAP);MEDIA_BUFFER.clear()
            report["partial_media_is_not_complete_qualification"]=True
        need(rt.output_bytes+RESULT_CAP<=7340032,"original aggregate output cap including reserved final report")
        use=resource.getrusage(resource.RUSAGE_SELF)
        report.update(artifacts=list(rt.outputs),request_and_source_inputs=[
            {"name":name,"bytes":len(raw),"sha256":sha(raw)} for name,raw in rt.inputs.items()],
            exit_code=exit_code,actual_cpu_seconds=time.process_time(),actual_wall_seconds=time.monotonic()-START,
            peak_process_rss_bytes=use.ru_maxrss*1024,
            metric_scope="Before final report publication; whole-process terminal resources belong to the actual outer carrier.",
            all_listed_artifacts_whole_readback=True,retry_performed=False)
        result=rt.write("R3_COLD_RESULT.json",canonical(report),RESULT_CAP);check(True)
        print(json.dumps({"schema":SCHEMA,"status":report["status"],"exit_code":exit_code,
                          "qualification_execution_completed":report["qualification_execution_completed"],
                          "native_warm_match":report["native_warm_match"],"result":result,"artifacts":rt.outputs,
                          "all_whole_readback":True,"independent_full_media_decode_pending":True},sort_keys=True),flush=True)
        check(True)
    except Exception as error:
        print(json.dumps({"schema":SCHEMA,"status":"PUBLICATION_INCOMPLETE","exit_code":2,
                          "error_type":type(error).__name__,"error":str(error)[:1024],
                          "already_whole_readback":rt.outputs},sort_keys=True),flush=True)
        return 2
    return exit_code
if __name__=="__main__":raise SystemExit(main())
