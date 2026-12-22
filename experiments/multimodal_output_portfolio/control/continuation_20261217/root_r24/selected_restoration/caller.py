"""J2 zero-argv, one fixed TRAIN8 restoration route. No install/network/encoder.
J1 loader, model, codec, NDU and joint-core input bytes remain immutable.
"""
import gzip,hashlib,json,os,re,resource,stat,sys,time,traceback,types
from pathlib import Path
START=time.monotonic()
LOADER=(29784,"0c9d83017c12894289754ffbadb31c95f39b51f3428e4a6fec7d2ab7ad506548")
SELECTED_CORE=(19131,"3a372620891c78637a861819c1c4656b91fdaa6679fc99e9be7054842fc2d683")
REFERENCE=(21861,"8ea527223054f45f4a84cd5a4400a2900d0782fd89bc812d26558479d821f3ed")
REFERENCE_RECEIPT=(5797,"4b421a5123402ea72703523db86ecf795957b2b8a18f936f4a616664d33dca2c")
RUNTIME={"python":"3.12.3","torch":"2.14.1+cpu","device":"cpu"}
ROUTES=["identity","selected_overwrite","selected_residual_quarter","numeric_identity_text_head"]
FAMILY="J2_selected_restore_snapshot_v1"
SCHEMA="hepta.j2.private-forward.v1"
AUDIT=[]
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
    module=types.ModuleType("j2_original_loader");module.__file__=path
    exec(compile(raw,path,"exec"),module.__dict__)
    return module,raw

def validate_request(r):
    need(set(r)=={"schema","family_id","registration_sha256","task_kind","split","route","runtime","price_grid","current_sha256"} and
         r["schema"]=="hepta.j2.forward-request.v1" and r["family_id"]==FAMILY,"independent fixed J2 request")
    need(r["task_kind"]=="restoration_completed4" and r["split"]=="train" and r["route"] in ROUTES,
         "only complete TRAIN8 restoration; missing-output/first-generation rejected")
    need(r["runtime"]==RUNTIME and r["price_grid"]==[["1","1"],["1","2"],["1","4"]] and
         r["current_sha256"]=="730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2",
         "same actually qualified backend, complete price grid and theta7 snapshot")
    need(re.fullmatch(r"[0-9a-f]{64}",r["registration_sha256"] or "") is not None,"whole independently frozen registration")

def validate_registration(reg,r,support,j1,j2,self_pin,loader_pin,core_pin):
    fields={"schema","family_id","task_kind","route_order","route_parameters","runtime","price_grid",
            "reference_fees","current_sha256","origin_sha256","sources","reference","train_ids","scientific_budget","claims"}
    need(set(reg)==fields and reg["schema"]=="hepta.j2.restoration-registration.v1" and
         reg["family_id"]==FAMILY and reg["task_kind"]==r["task_kind"],"independent complete J2 registration")
    need(reg["route_order"]==ROUTES and reg["route_parameters"]==j2.ROUTES and
         reg["runtime"]==RUNTIME and reg["price_grid"]==r["price_grid"] and
         reg["reference_fees"]==[["5","32"],["25","64"],["39","64"]],"fixed full route and reference-price family")
    need(reg["current_sha256"]==r["current_sha256"] and reg["origin_sha256"]==support.ORIGIN[1] and
         reg["train_ids"]==list(j1.TRAIN_IDS),"same actual theta0/theta7 and TRAIN8")
    need(reg["sources"]=={"caller":self_pin,"selected_core":core_pin,"original_loader":loader_pin,
         "original_science":{name:{"bytes":v[0],"sha256":v[1]} for name,v in support.SOURCES.items()}},
         "whole independent caller and exact original scientific source identities")
    need(reg["reference"]=={"bundle":{"bytes":REFERENCE[0],"sha256":REFERENCE[1]},
         "root_reception":{"bytes":REFERENCE_RECEIPT[0],"sha256":REFERENCE_RECEIPT[1]},
         "actual_baseline_H_job":"1a29d004ebe-d253-9157"},"actual all-four reference, no rerun claimed")
    method_counts={route:8*sum(j2.expected_counts(route)[k] for k in
                   ("initial","policy","pre_flow","post_flow","head")) for route in ROUTES}
    budget={"route_evaluations":4,"cohorts_per_route":1,"price_replays_per_route":3,
            "science_cpu_wall_seconds":[33,43],"publication_cpu_wall_seconds":[38,48],
            "new_encoder_calls":0,"new_encoder_VJP_calls":0,"new_gradients":0,
            "new_optimization_proposals":0,"complete_model_methods_per_route":method_counts}
    need(reg["scientific_budget"]==budget,"finite independent no-optimization snapshot budget")
    need(reg["claims"]=={"restoration_only":True,"new_first_generation_supported":False,
         "encoder_trained":False,"free_STOP_global_optimum_claimed":False,"CPU_price_calibrated":False,
         "all_routes_reported":True,"EVAL_used_for_selection":False,"full_media_cold_verification_pending":True},
         "explicit finite study boundary")

def compare_to_reference(j1,current,reference):
    result=[]
    need(len(current)==len(reference)==3,"complete paired three-price families")
    for new,old in zip(current,reference):
        need(new["scale"]==old["scale"],"same reference preference price")
        a,b=new["assessment"],old["assessment"];quality=[];objectives={}
        for law in j1.ndu.LAW_NAMES:
            aa,bb=a["laws"][law],b["laws"][law]
            for q,p in zip(aa["quality"],bb["quality"]):
                need(q["context"]==p["context"] and q["mode"]==p["mode"] and
                     j1.frac(q["raw_input_floor"])==j1.frac(p["raw_input_floor"]),"same original raw quality floor")
                quality.append({"law":law,"context":q["context"],"mode":q["mode"],
                    "expected_delta":j1.pair(j1.frac(q["expected"])-j1.frac(p["expected"])),
                    "new_passed":q["passed"],"reference_passed":p["passed"]})
            objectives[law]={}
            for arm in j1.ARMS:
                v,u=aa["profiles"][arm],bb["profiles"][arm]
                available=v["available"] and u["available"]
                objectives[law][arm]={"both_available":available,"new_minus_reference_interval":None if not available else
                    [j1.pair(j1.frac(v["interval"][0])-j1.frac(u["interval"][1])),
                     j1.pair(j1.frac(v["interval"][1])-j1.frac(u["interval"][0]))]}
        need(len(quality)==96,"all96 paired quality comparisons")
        result.append({"scale":new["scale"],"quality":quality,"global_objectives":objectives,
                       "new_eligible":a["eligible"],"reference_eligible":b["eligible"]})
    return result

def science(rt,support,loader_raw,protocol_before):
    request_raw=rt.read("J2_REQUEST.json",cap=8192);r=support.parse(request_raw);validate_request(r);check()
    need(rt.read("J1_LOADER.py",LOADER)==loader_raw,"same whole pinned support module")
    reg_raw=rt.read("J2_REGISTRATION.json",cap=32768)
    need(sha(reg_raw)==r["registration_sha256"],"whole preregistered independent family")
    own_path=os.path.abspath(__file__)
    need(os.path.realpath(own_path)==own_path,"ordinary actual science source")
    own_raw=rt.whole(own_path,65536)
    core_raw=rt.read("selected_restore_core.py",SELECTED_CORE)
    torch,modules=support.load_sources(rt,r);check()
    need("selected_restore_core" not in sys.modules,"no preexisting new science module")
    j2=types.ModuleType("selected_restore_core");j2.__file__=os.path.join(rt.root,"selected_restore_core.py")
    sys.modules["selected_restore_core"]=j2
    exec(compile(core_raw,j2.__file__,"exec"),j2.__dict__)
    j1=modules["joint_core"];codec=modules["neural_media_codecs"];model_module=modules["neural_media_model"]
    validate_registration(support.parse(reg_raw),r,support,j1,j2,pin(own_raw),pin(loader_raw),pin(core_raw))
    j1.set_cost(["1","1"])
    current=rt.read("CURRENT.f32",support.COMMON);origin=rt.read("THETA0.f32",support.ORIGIN)
    ball=j1.exact_ball(current,origin,check);need(ball["inside"],"same entire original shared-parameter sphere")
    packets,cache=support.load_bank(rt,torch,codec,j1,"train");check()
    receipt_raw=rt.read("J1_BASELINE_RECEIPT.json",REFERENCE_RECEIPT);receipt=support.parse(receipt_raw)
    need(receipt["schema"]=="hepta.root.j1-baseline.full-original-reception.v1" and
         receipt["H_job"]=="1a29d004ebe-d253-9157" and
         receipt["entire_declared_output_set_received"] is True and receipt["scientific_baseline_completed"] is True,
         "fixed actual original all-four full-reception evidence")
    ref_raw=rt.read("J1_BASELINE.json.gz",REFERENCE)
    ref_pin=next(x for x in receipt["whole_originals"] if x["path"]=="work/J1_BASELINE.json.gz")
    need(all(ref_pin[k]==pin(ref_raw)[k] for k in ("bytes","sha256","git_blob")),"actual whole referenced baseline")
    ref_decoded=support.gunzip(ref_raw,4194304)
    need(len(ref_decoded)==111199 and sha(ref_decoded)=="eb20bdfbfa394b4c1632903505fd061494c23ca7cf15742032e30d39c3b8cd55",
         "complete actual baseline decomposition")
    reference=support.parse(ref_decoded)
    need(reference["schema"]=="hepta.j1.baseline.v1" and reference["checkpoint_sha256"]==sha(current) and
         reference["context_ids"]==list(j1.TRAIN_IDS),"same snapshot and exact reference TRAIN8")
    reference,_=j1.reprice_baseline(reference,["1","1"],j1.TRAIN_IDS,check)
    reference_family=j1.assess_price_family(reference["items"],j1.TRAIN_IDS,check)
    check();model=model_module.from_checkpoint(current,j1.layout_for(current))
    def sink(video_id,tree,scored):
        AUDIT.append(j2.audit_tree(video_id,tree,scored))
    items,assessment,grouping=j2.evaluate_train(model,packets,r["route"],check,sink)
    family=j2.assess_price_family(items,r["route"],check)
    comparison=compare_to_reference(j1,family,reference_family);check()
    unchanged,_=model.checkpoint()
    need(unchanged==current,"all827123 original F32 parameters unchanged by forward study")
    expected={k:8*v for k,v in j2.expected_counts(r["route"]).items()}
    actual=j1.RUN_TALLIES["actual"]
    need(set(actual)<=set(j2.FIELDS) and all(actual.get(k,0)==expected[k] for k in j2.FIELDS) and
         j1.RUN_TALLIES["proxy"]=={},"exact completed route calls, absent zero keys normalized")
    input_names={"neural_media_codecs.py","neural_media_model.py","actual_ndu_assessment.py","joint_core.py",
        "ENCODER_ACTUAL.json","THETA0.f32","CURRENT.f32","BANK_ORIGINALS.tar.gz","J1_LOADER.py",
        "selected_restore_core.py","J1_BASELINE.json.gz","J1_BASELINE_RECEIPT.json","J2_REGISTRATION.json","J2_REQUEST.json"}
    need(set(rt.inputs)==input_names,"complete14 private scientific inputs")
    rt.unchanged();check()
    need(rt.whole(own_path,len(own_raw),True)==own_raw,"actual whole caller source postimage")
    for name,before in protocol_before.items():
        need(rt.whole(os.path.join(rt.work,name),len(before),True)==before,"actual protocol evidence unchanged")
    expected_limits={"RLIMIT_CPU":[45,46],"RLIMIT_AS":[1073741824]*2,"RLIMIT_FSIZE":[4194304]*2,
                     "RLIMIT_NOFILE":[64]*2,"RLIMIT_CORE":[0,0]}
    observed={key:list(resource.getrlimit(getattr(resource,key))) for key in expected_limits}
    need(observed==expected_limits and sorted(os.sched_getaffinity(0))==[0] and os.getpriority(os.PRIO_PROCESS,0)>=15,
         "same actual bounded single-CPU science process")
    configuration=sha(torch.__config__.show().encode())
    need(configuration=="cd818ce1023b8ac3851c5dfc430f9b0c42fcf72d1d3fe1caba197aae9e73e0cc" and
         torch.get_num_threads()==torch.get_num_interop_threads()==1,"same actual registered CPU kernel configuration")
    report={"schema":SCHEMA,"status":"ROUTE_COMPLETE","science_completed":True,"route":r["route"],
        "family_id":FAMILY,"registration_sha256":sha(reg_raw),"task_kind":r["task_kind"],
        "context_ids":list(j1.TRAIN_IDS),"price_grid":r["price_grid"],"cache":cache,
        "current_checkpoint_sha256":sha(current),"ball_before":ball,"model_parameters_whole_unchanged":True,
        "raw_input_quality":[p["raw_quality"] for p in packets],"public_grouping":grouping,
        "assessment":support.summary_assessment(assessment,j1),
        "price_family":[{"scale":x["scale"],"assessment":support.summary_assessment(x["assessment"],j1)} for x in family],
        "reference_price_family":[{"scale":x["scale"],"assessment":support.summary_assessment(x["assessment"],j1)} for x in reference_family],
        "reference_baseline":pin(ref_raw),"reference_receipt":pin(receipt_raw),
        "reference_new_model_calls":0,"reference_authentication_scope":"Pinned complete actual ROOT reception; no new provider receipt authentication by this caller.",
        "logical_eligible":assessment["eligible"],"quality_deficits":j2.violation_vector(assessment),
        "complete_per_context_counts":j2.expected_counts(r["route"]),"actual_method_attempt_counters":j1.RUN_TALLIES,
        "completed_actual_calls_with_zero_keys":expected,
        "completed_model_methods":sum(expected[k] for k in ("initial","policy","pre_flow","post_flow","head")),
        "input_validation_codec_decodes":cache["actual_validation_codec_decodes"],
        "route_reuse":[{"video_id":x["video_id"],**x["reuse"]} for x in items],
        "new_encoder_calls":0,"new_encoder_VJP_calls":0,"new_gradient_calls":0,"new_optimization_proposals":0,
        "new_parameter_words":0,"restoration_only":True,"missing_or_first_generation_supported":False,
        "reference_fees_preserved":True,"CPU_calibrated_price_claimed":False,"free_STOP_global_optimum_claimed":False,
        "full_media_cold_verification_pending":True,"EVAL_used_for_proposal_or_selection":False,
        "evaluation_scope":"All16 raw/cache bytes physically present and verified; only TRAIN8 decoded/scored; historical EVAL use unknown, one known exact text overlap.",
        "input_postimages_whole_equal":True,"protocol_attestation_and_resources_untouched":True,
        "caller_source":pin(own_raw),"runtime":{"python":sys.version.split()[0],"torch":torch.__version__,"device":"cpu",
            "single_thread":True,"torch_config_sha256":configuration,"actual_affinity_cpus":[0]},
        "actual_process_limits":observed}
    check()
    return report,{"bundle":j2.cohort_bundle(current,items,assessment,grouping,r["route"]),
        "audit":{"schema":"hepta.j2.route-audit.v1","contexts":AUDIT,"price_family":family,
                 "reference_price_family":reference_family,"paired_comparison":comparison,
                 "all_new_media_bytes_retained":False,"full_media_cold_verification_pending":True}}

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
                "new_gradient_calls":0,"new_optimization_proposals":0}
        aux={"bundle":None,"audit":{"schema":"hepta.j2.route-audit.v1","partial":True,"contexts":AUDIT}}
    if rt is None:
        print(json.dumps({"schema":SCHEMA,"status":"NO_PRIVATE_WORK_DIRECTORY","exit_code":1,
                          "error_type":report.get("error_type"),"error":report.get("error")},sort_keys=True),flush=True)
        return 1
    try:
        check(True)
        if aux["bundle"] is not None:
            raw=gzip.compress(canonical(aux["bundle"]),compresslevel=6,mtime=0)
            rt.write("J2_COHORT.json.gz",raw,262144);check(True)
        raw=gzip.compress(canonical(aux["audit"]),compresslevel=6,mtime=0)
        rt.write("J2_AUDIT.json.gz",raw,2097152);check(True)
        use=resource.getrusage(resource.RUSAGE_SELF)
        report.update(artifacts=list(rt.outputs),request_and_source_inputs=[
            {"name":name,"bytes":len(raw),"sha256":sha(raw)} for name,raw in rt.inputs.items()],
            exit_code=exit_code,actual_cpu_seconds=time.process_time(),actual_wall_seconds=time.monotonic()-START,
            peak_process_rss_bytes=use.ru_maxrss*1024,
            metric_scope="Observed before final result publication; whole-process terminal resources are owned by the outer carrier.",
            all_listed_artifacts_whole_readback=True,logical_status_requires_separate_admission=True,
            full_media_cold_verification_pending=True)
        result=rt.write("J2_RESULT.json",canonical(report),1048576);check(True)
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
