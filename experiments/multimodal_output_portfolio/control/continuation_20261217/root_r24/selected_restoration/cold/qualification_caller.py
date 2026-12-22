"""Separate bounded J2 cold-forward media qualification.
Frozen original science/caller bodies are imported without mutation.
No training, new encoder, parameter proposal or original-study replacement.
"""
import hashlib,json,os,resource,stat,struct,sys,time,traceback,types,gzip
START=time.monotonic()
SCHEMA="hepta.j2.cold-forward.v1"
FAMILY="J2_cold_forward_qualification_v1"
ORIGINAL_CALLER=(18703,"56f8e908b4196643909c617cb5e076f84e6c877d8bfa5dc0c1a7cf64fdb9aaf0")
ORIGINAL_CALLER_GIT="b84f782af6667c5a352fd30288e1f5057972b38b"
RUNTIME={"python":"3.12.3","torch":"2.14.1+cpu","device":"cpu"}
TORCH_CONFIG="cd818ce1023b8ac3851c5dfc430f9b0c42fcf72d1d3fe1caba197aae9e73e0cc"
WARM_REQUESTS={"identity":"89be1ea1628cac4b4c4a0c82abfdea1d0a424ca6","selected_overwrite":"9fbf6e5107f4c4449f1b3decf94b6f71eddc535c","selected_residual_quarter":"8fea688ddff729678741047818966ec6f9d42d51","numeric_identity_text_head":"035b40e516f535a477d7b65b4210651608eee5b3"}
MAGIC=b"HEPTAJ2COLDv1\0\0\0"
MEDIA_CAP=3642468
RESULT_CAP=32768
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

def load_original():
    root=os.environ.get("HEPTA_PRIVATE_INPUT_ROOT","")
    need(os.path.isabs(root) and os.path.realpath(root)==root,"actual complete private root")
    path=os.path.join(root,"J2_ORIGINAL_CALLER.py")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        before=os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_uid==os.getuid() and
             stat.S_IMODE(before.st_mode)==0o600 and before.st_size==ORIGINAL_CALLER[0],"whole original caller file")
        raw=stream.read(ORIGINAL_CALLER[0]+1);check()
        need(stamp(before)==stamp(os.fstat(stream.fileno()))==stamp(os.lstat(path)) and
             (len(raw),sha(raw))==ORIGINAL_CALLER,"unchanged original J2 caller source")
    module=types.ModuleType("j2_frozen_original_entry");module.__file__=path
    exec(compile(raw,path,"exec"),module.__dict__)
    return module,raw

def expected_registration(own_pin,original,j1,j2):
    return {"schema":"hepta.j2.cold-qualification-registration.v1","family_id":FAMILY,
        "original_study_registration_git":"7f6c06fb22a9cdd59512bfd9ca1bdd982059109e",
        "original_sources":{"caller":ORIGINAL_CALLER_GIT,"selected_core":"2be8759629d71968068dab975ae034ed01e9678c",
            "loader":"ca73850f68c5376e256ae06c2db56c0aa76d4ce4","joint_core":"7df2baa1e8daac7fb930845b40462c78b96fcb2e",
            "model":"281650ab9c84f747bf87d44b771c5837e12ae51b","codec":"1e6ede5207f0a41ab642e5d551460e025e1b5f97",
            "NDU":"496220f29ebef58f818ae9a0331ce38c8f664295"},
        "qualification_caller":own_pin,"runtime":RUNTIME,"torch_config_sha256":TORCH_CONFIG,
        "route_order":list(WARM_REQUESTS),"route_parameters":j2.ROUTES,
        "original_warm_native_requests":WARM_REQUESTS,"current_checkpoint_sha256":"730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2",
        "train_ids":list(j1.TRAIN_IDS),"price_grid":[["1","1"],["1","2"],["1","4"]],
        "additional_qualification_budget":{"routes":4,"cohorts_per_route":1,"contexts_per_cohort":8,
            "model_methods_per_route":{r:8*sum(j2.expected_counts(r)[k] for k in ("initial","policy","pre_flow","post_flow","head")) for r in WARM_REQUESTS},
            "new_encoder_calls":0,"new_encoder_VJP_calls":0,"new_gradients":0,"new_parameter_updates":0,"training_runs":0},
        "resources":{"science_CPU_wall":[33,43],"publication_CPU_wall":[38,48],"child_CPU":[45,46],"child_wall":60,
            "child_AS":1073741824,"child_FSIZE":4194304,"child_NOFILE":64,"child_CORE":0,"affinity":[0],"nice_minimum":15,
            "additional_H_memory":536870912,"additional_H_CPU_percent":100},
        "inputs":{"max_files":16,"max_file_bytes":4194304,"max_total_bytes":8388608,"maximum_declared_worst_case_bytes":7181266,
            "origin_parameter_file_reloaded":False,
            "original_sphere_transfer":"Exact identical current bytes plus unchanged post-forward checkpoint; original warm full-sphere proof is preserved."},
        "media":{"magic_hex":MAGIC.hex(),"record_header":"<BBHI","contexts_per_shard":4,"shards":2,
            "maximum_shard_bytes":MEDIA_CAP,"maximum_media_bytes":7284936,"result_cap":RESULT_CAP,
            "maximum_total_outputs_bytes":7317704,"existing_science_output_cap":7340032,
            "keep_every_payload_instance":True},
        "scope":{"qualification_only":True,"original_study_changed":False,"literal_historical_warm_media_available":False,
            "cold_raw_bytes_vs_all_warm_hashes_required":True,"independent_full_media_decode_required_after_native":True,
            "free_STOP_global_optimum_claimed":False,"silent_retry":False}}

def read_warm(rt,support,request,route,current):
    warm=request["warm"]
    need(set(warm)=={"native_job","native_request_git","receipt","cohort","audit"} and
         warm["native_request_git"]==WARM_REQUESTS[route] and type(warm["native_job"]) is str,
         "one exact predeclared route original native record")
    result={}
    for key,name,cap in (("receipt","WARM_RECEIPT.json",65536),("cohort","WARM_COHORT.json.gz",262144),("audit","WARM_AUDIT.json.gz",2097152)):
        p=warm[key];need(set(p)=={"bytes","sha256","git_blob"} and type(p["bytes"]) is int and 0<p["bytes"]<=cap,
                         "whole bounded warm evidence pin")
        data=rt.read(name,(p["bytes"],p["sha256"]),cap)
        need(pin(data)==p,"whole warm evidence Git identity")
        result[key]=data
    receipt=support.parse(result["receipt"])
    need(receipt["schema"]=="hepta.j2.completed-route-independent.v1" and receipt["passed"] is True and
         receipt["route"]==route and receipt["native_job"]==warm["native_job"] and
         receipt["scientific_status"]=="ROUTE_COMPLETE" and receipt["all_output_bytes_received_and_verified"] is True,
         "ROOT-frozen fully qualified actual warm route, eligibility is not assumed")
    need(receipt["request"]["git_blob"]==WARM_REQUESTS[route] and receipt["current"]==pin(current) and
         receipt["cohort_gzip"]==warm["cohort"] and receipt["audit_gzip"]==warm["audit"] and
         receipt["source_scope"]["core"]=="2be8759629d71968068dab975ae034ed01e9678c" and
         receipt["source_scope"]["caller"]==ORIGINAL_CALLER_GIT and
         receipt["source_scope"]["transport"]=="549c027c658ea7c0b947ec5f4174fa52e3a7c6f2",
         "same complete scientific model/input/source identity")
    braw=support.gunzip(result["cohort"],4194304);araw=support.gunzip(result["audit"],16777216)
    need(pin(braw)==receipt["cohort_decoded"] and pin(araw)==receipt["audit_decoded"],
         "whole warm original gzip decoded identity")
    bundle=support.parse(braw);audit=support.parse(araw)
    need(bundle["schema"]=="hepta.j2.restoration-cohort.v1" and bundle["route"]==route and
         bundle["checkpoint_sha256"]==sha(current) and
         bundle["context_ids"]==[x["video_id"] for x in receipt["public_history"]["contexts"]] and
         bundle["price_scale"]==["1","1"] and receipt["whole_original_sphere"]["inside"] is True,
         "same complete qualified warm cohort and original sphere")
    need(audit["schema"]=="hepta.j2.route-audit.v1" and len(audit["contexts"])==8 and
         len(audit["price_family"])==3 and [x["scale"] for x in audit["price_family"]]==[["1","1"],["1","2"],["1","4"]],
         "complete whole warm actual audit")
    families=[{"scale":x["scale"],"assessment_sha256":sha(canonical(x["assessment"])),
               "eligible":x["assessment"]["eligible"]} for x in audit["price_family"]]
    need(families[0]["assessment_sha256"]==bundle["assessment_sha256"],
         "same complete warm first-price global assessment")
    return {"receipt":receipt,"bundle_raw":braw,"bundle":bundle,"contexts":audit["contexts"],
            "family":families,"cohort_pin":warm["cohort"],"audit_pin":warm["audit"],"receipt_pin":warm["receipt"]}

def science(rt,support,original,original_raw,loader_raw,protocol_before):
    global MEDIA_BUFFER,MEDIA_SHARDS,MEDIA_RECORDS
    request_raw=rt.read("COLD_REQUEST.json",cap=16384);r=support.parse(request_raw)
    fields={"schema","family_id","route","runtime","study_request_sha256","current_checkpoint_sha256",
            "qualification_registration","warm"}
    need(set(r)==fields and r["schema"]=="hepta.j2.cold-forward-request.v1" and r["family_id"]==FAMILY and
         r["route"] in WARM_REQUESTS and r["runtime"]==RUNTIME,"fixed separate cold qualification request")
    need(rt.read("J2_ORIGINAL_CALLER.py",ORIGINAL_CALLER)==original_raw and
         rt.read("J1_LOADER.py",original.LOADER)==loader_raw,"whole unchanged original caller/loader sources")
    qraw=rt.read("J2_REQUEST.json",cap=8192);q=support.parse(qraw);original.validate_request(q)
    need(sha(qraw)==r["study_request_sha256"] and q["route"]==r["route"] and
         q["current_sha256"]==r["current_checkpoint_sha256"],"same actual original study request")
    oldregraw=rt.read("J2_REGISTRATION.json",cap=32768)
    need(sha(oldregraw)==q["registration_sha256"] and pin(oldregraw)["git_blob"]=="7f6c06fb22a9cdd59512bfd9ca1bdd982059109e",
         "unchanged original J2 scientific registration")
    own_path=os.path.abspath(__file__);need(os.path.realpath(own_path)==own_path,"ordinary qualification source path")
    own_raw=rt.whole(own_path,65536)
    core_raw=rt.read("selected_restore_core.py",original.SELECTED_CORE)
    torch,modules=support.load_sources(rt,q);check()
    need("selected_restore_core" not in sys.modules,"fresh original selected-output core")
    j2=types.ModuleType("selected_restore_core");j2.__file__=os.path.join(rt.root,"selected_restore_core.py")
    sys.modules["selected_restore_core"]=j2
    exec(compile(core_raw,j2.__file__,"exec"),j2.__dict__)
    j1=modules["joint_core"];codec=modules["neural_media_codecs"];model_module=modules["neural_media_model"]
    original.validate_registration(support.parse(oldregraw),q,support,j1,j2,pin(original_raw),pin(loader_raw),pin(core_raw))
    regrow=r["qualification_registration"]
    need(set(regrow)=={"content","bytes","sha256","git_blob"} and type(regrow["content"]) is str,
         "complete qualification registration embedded in declared input")
    regraw=regrow["content"].encode()
    need(pin(regraw)=={k:regrow[k] for k in ("bytes","sha256","git_blob")} and
         support.parse(regraw)==expected_registration(pin(own_raw),original,j1,j2),"exact independent qualification contract")
    need(support.MAX_INPUT==8388608 and support.MAX_OUTPUT==7340032 and len(MAGIC)==16,
         "unchanged private and total science output caps")
    current=rt.read("CURRENT.f32",support.COMMON)
    need(sha(current)==r["current_checkpoint_sha256"]==q["current_sha256"],
         "same entire current shared checkpoint; no parameter optimization")
    warm=read_warm(rt,support,r,r["route"],current)
    need(warm["bundle"]["context_ids"]==list(j1.TRAIN_IDS),"same fixed TRAIN8, no qualification selection")
    j1.set_cost(["1","1"])
    packets,cache=support.load_bank(rt,torch,codec,j1,"train");check()
    model=model_module.from_checkpoint(current,j1.layout_for(current))
    def sink(video_id,tree,scored):
        global MEDIA_BUFFER,MEDIA_SHARDS,MEDIA_RECORDS
        index=len(CONTEXT_RECORDS)
        need(index<8 and video_id==j1.TRAIN_IDS[index],"one complete ordered actual cold context")
        if index%4==0:
            need(not MEDIA_BUFFER,"no previous unpublished media shard")
            MEDIA_BUFFER.extend(MAGIC)
        payloads=tree["payloads"];reference=warm["contexts"][index]
        need(len(payloads)==j2.expected_counts(r["route"])["decode"],"all actual route payload instances")
        for ident,payload in enumerate(payloads):
            check();raw=payload["raw"];mode=payload["mode"]
            need(type(raw) is bytes and 0<=len(raw)<=32768 and mode in range(4) and (mode==0 or len(raw)>0) and
                 payload["sha256"]==sha(raw),"whole actual produced media bytes")
            MEDIA_BUFFER.extend(struct.pack("<BBHI",index,mode,ident,len(raw)));MEDIA_BUFFER.extend(raw)
            need(len(MEDIA_BUFFER)<=MEDIA_CAP,"fixed full media shard cap")
            MEDIA_RECORDS+=1
        audit=j2.audit_tree(video_id,tree,scored)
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
            "actual_child_public_sha256":audit["child_public_sha256"],
            "actual_counts":tree["counters"],"controls_distinct":tree["controls_distinct_at_all_nodes"]})
        if index%4==3:
            name="J2_COLD_MEDIA_"+str(index//4)+".bin"
            rt.write(name,bytes(MEDIA_BUFFER),MEDIA_CAP);MEDIA_BUFFER.clear();MEDIA_SHARDS+=1
        check()
    items,assessment,grouping=j2.evaluate_train(model,packets,r["route"],check,sink)
    need(len(CONTEXT_RECORDS)==8 and MEDIA_SHARDS==2 and not MEDIA_BUFFER,"all actual media written, no missing cold context")
    family=j2.assess_price_family(items,r["route"],check)
    new_family=[{"scale":x["scale"],"assessment_sha256":sha(canonical(x["assessment"])),
                 "eligible":x["assessment"]["eligible"]} for x in family]
    bundle=j2.cohort_bundle(current,items,assessment,grouping,r["route"])
    bundle_equal=canonical(bundle)==warm["bundle_raw"];family_equal=new_family==warm["family"]
    unchanged,_=model.checkpoint();parameters_equal=unchanged==current
    expected={k:8*v for k,v in j2.expected_counts(r["route"]).items()}
    tallies=j1.RUN_TALLIES
    need(set(tallies)=={"actual","proxy"} and set(tallies["actual"])<=set(expected) and
         all(tallies["actual"].get(k,0)==v for k,v in expected.items()) and tallies["proxy"]=={},
         "one exact cold route call budget; no proxy/backward/extra model work")
    native_match=parameters_equal and bundle_equal and family_equal and all(x["complete_native_audit_equal"] for x in CONTEXT_RECORDS)
    input_names={"neural_media_codecs.py","neural_media_model.py","actual_ndu_assessment.py","joint_core.py",
        "ENCODER_ACTUAL.json","CURRENT.f32","BANK_ORIGINALS.tar.gz","J1_LOADER.py","selected_restore_core.py",
        "J2_ORIGINAL_CALLER.py","J2_REGISTRATION.json","J2_REQUEST.json","WARM_COHORT.json.gz","WARM_AUDIT.json.gz",
        "WARM_RECEIPT.json","COLD_REQUEST.json"}
    need(set(rt.inputs)==input_names,"all16 complete qualification inputs")
    rt.unchanged();check()
    need(rt.whole(own_path,len(own_raw),True)==own_raw,"whole qualification source postimage")
    for name,before in protocol_before.items():
        need(rt.whole(os.path.join(rt.work,name),len(before),True)==before,"protocol evidence unchanged")
    limits={"RLIMIT_CPU":[45,46],"RLIMIT_AS":[1073741824]*2,"RLIMIT_FSIZE":[4194304]*2,
            "RLIMIT_NOFILE":[64]*2,"RLIMIT_CORE":[0,0]}
    actual_limits={key:list(resource.getrlimit(getattr(resource,key))) for key in limits}
    need(actual_limits==limits and sorted(os.sched_getaffinity(0))==[0] and os.getpriority(os.PRIO_PROCESS,0)>=15,
         "unchanged actual scientific process limits")
    configuration=sha(torch.__config__.show().encode())
    need(configuration==TORCH_CONFIG and torch.get_num_threads()==torch.get_num_interop_threads()==1,
         "same actual backend and single-thread semantics")
    report={"schema":SCHEMA,"status":"COLD_FORWARD_COMPLETE","qualification_execution_completed":True,
        "native_warm_match":bool(native_match),"route":r["route"],"family_id":FAMILY,
        "original_study_registration_sha256":sha(oldregraw),"qualification_registration_sha256":sha(regraw),
        "original_native_request_git":WARM_REQUESTS[r["route"]],"warm_native_job":r["warm"]["native_job"],
        "warm_receipt":r["warm"]["receipt"],"warm_cohort":r["warm"]["cohort"],"warm_audit":r["warm"]["audit"],
        "context_ids":list(j1.TRAIN_IDS),"contexts":CONTEXT_RECORDS,"public_grouping":grouping,
        "complete_cohort_equal":bundle_equal,"all_three_price_assessments_equal":family_equal,
        "actual_three_price_assessments":new_family,"actual_cohort_sha256":sha(canonical(bundle)),
        "current_checkpoint":pin(current),"post_forward_checkpoint":pin(unchanged),
        "model_parameters_whole_unchanged":parameters_equal,"original_sphere_transferred_by_exact_checkpoint_identity":parameters_equal,
        "original_warm_logical_eligible":warm["receipt"]["logical_eligible"],
        "cold_actual_logical_eligible":assessment["eligible"],
        "media_format":{"magic_hex":MAGIC.hex(),"record_header":"<BBHI","shards":2,
                        "all_payload_instances":MEDIA_RECORDS,"maximum_each_bytes":MEDIA_CAP},
        "actual_method_attempt_counters":tallies,"completed_actual_calls_with_zero_keys":expected,
        "completed_model_methods":sum(expected[k] for k in ("initial","policy","pre_flow","post_flow","head")),
        "cache":cache,"input_validation_codec_decodes":cache["actual_validation_codec_decodes"],
        "new_encoder_calls":0,"new_encoder_VJP_calls":0,"new_gradient_calls":0,"new_parameter_updates":0,"training_runs":0,
        "original_study_sources_changed":False,"all_actual_generated_media_raw_bytes_retained":True,
        "independent_full_media_decode_pending":True,"full_cold_qualification_claimed":False,
        "historical_warm_raw_bytes_available":False,"comparison_scope":"Fresh raw media versus all historical warm byte-hash/size descriptors and entire native audit; no unavailable historical raw bytes are claimed.",
        "warm_receipt_authentication_scope":"ROOT froze a complete independently replayed original result. This child binds its whole body; it does not query or authenticate remote provider state.",
        "runtime":{"python":sys.version.split()[0],"torch":torch.__version__,"device":"cpu","single_thread":True,
                   "torch_config_sha256":configuration,"actual_affinity_cpus":[0]},
        "actual_process_limits":actual_limits,"caller_source":pin(own_raw),
        "original_caller_source":pin(original_raw),"input_postimages_whole_equal":True,
        "protocol_attestation_and_resources_untouched":True}
    check();return report

def main():
    global MEDIA_BUFFER
    need(len(sys.argv)==1,"zero-argv separate qualification entry")
    rt=None;exit_code=1
    report={"schema":SCHEMA,"status":"NOT_STARTED","qualification_execution_completed":False,"native_warm_match":False}
    try:
        original,original_raw=load_original()
        support,loader_raw=original.load_support()
        rt=support.Runtime();check()
        protocol_before={name:rt.whole(os.path.join(rt.work,name),131072)
                         for name in ("hepta-input-attestation.json","hepta-process-resources.json")}
        report=science(rt,support,original,original_raw,loader_raw,protocol_before);exit_code=0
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
            rt.write("J2_COLD_MEDIA_PARTIAL.bin",bytes(MEDIA_BUFFER),MEDIA_CAP);MEDIA_BUFFER.clear()
            report["partial_media_is_not_complete_qualification"]=True
        need(rt.output_bytes+RESULT_CAP<=7340032,"original aggregate output cap including reserved final report")
        use=resource.getrusage(resource.RUSAGE_SELF)
        report.update(artifacts=list(rt.outputs),request_and_source_inputs=[
            {"name":name,"bytes":len(raw),"sha256":sha(raw)} for name,raw in rt.inputs.items()],
            exit_code=exit_code,actual_cpu_seconds=time.process_time(),actual_wall_seconds=time.monotonic()-START,
            peak_process_rss_bytes=use.ru_maxrss*1024,
            metric_scope="Before final report publication; whole-process terminal resources belong to the actual outer carrier.",
            all_listed_artifacts_whole_readback=True,retry_performed=False)
        result=rt.write("J2_COLD_RESULT.json",canonical(report),RESULT_CAP);check(True)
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
