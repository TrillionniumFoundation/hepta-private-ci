"""Separate J2 cold-forward qualification carrier using the accepted local bounded capture library."""
import hashlib,json,os,stat,sys,time
from pathlib import Path
_ENTRY_TIME=time.monotonic()
_ENTRY_RAW=sys.stdin.buffer.read(524289)
if len(sys.argv)!=2 or not 0<len(_ENTRY_RAW)<=524288 or hashlib.sha256(_ENTRY_RAW).hexdigest()!=sys.argv[1]:
    raise ValueError("whole bounded independent J2 cold envelope")
_BASE_PATH=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-j1-rog-baseline-v1/source/ROG_OUTER.py")
_BASE_PIN={"bytes":37466,"sha256":"0c644d7bc5edcaad5e0d90dc9ee5a6d8311c1ea39060942c0510bc00bbebb9e3","git_blob":"325747ee4d317d7b2fd40ad59a2bbff11bb65027"}
def _entry_stamp(s):return(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_uid,s.st_nlink)
_fd=os.open(_BASE_PATH,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
with os.fdopen(_fd,"rb") as _stream:
    _before=os.fstat(_stream.fileno())
    if not(stat.S_ISREG(_before.st_mode) and _before.st_nlink==1 and _before.st_uid==os.geteuid() and stat.S_IMODE(_before.st_mode)==0o600):raise ValueError("owned ordinary baseline transport")
    _BASE_RAW=_stream.read(37467)
    if _entry_stamp(_before)!=_entry_stamp(os.fstat(_stream.fileno())) or _entry_stamp(_before)!=_entry_stamp(_BASE_PATH.lstat()):raise ValueError("stable baseline transport")
if len(_BASE_RAW)!=_BASE_PIN["bytes"] or hashlib.sha256(_BASE_RAW).hexdigest()!=_BASE_PIN["sha256"]:raise ValueError("whole actually executed baseline transport")
_ENTRY_NAME=__name__
__name__="_hepta_j1_baseline_transport_library"
exec(compile(_BASE_RAW,str(_BASE_PATH),"exec"),globals())
__name__=_ENTRY_NAME
START=_ENTRY_TIME
_BASE_PREPARE=prepare
_QUALIFICATION_REG=json.loads("{\"bytes\":4314,\"sha256\":\"cfcc59afe5752e6b6871c7f17c0e5faa6dbf2ba07528ea52291bce760396570d\",\"git_blob\":\"d21a06109952190af4c8a5beba552263a5559216\"}")
_BACKEND=json.loads("{\"bytes\":3898,\"sha256\":\"22dea0696185c2df69a9ae893abbabbe2ae0e5f077bad670c5ffce90d76a77a1\",\"git_blob\":\"6bafb11743d2216576a93b53a6736a0044066cc8\"}")
_PYTHON=json.loads("{\"requested\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-cpu-env-r23-v1/venv/bin/python\",\"resolved\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-cpu-env-r23-v1/venv/bin/python\",\"bytes\":8020928,\"sha256\":\"e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f\"}")
_RUNTIME=json.loads("{\"python\":\"3.12.3\",\"torch\":\"2.14.1+cpu\",\"device\":\"cpu\"}")
_STUDY_REQUESTS=json.loads("{\"identity\":{\"bytes\":576,\"sha256\":\"58a541e53cd94f0649f59590378352e77a1d92e52a1b5c77ec46038f0f278fb3\",\"git_blob\":\"e087725b06c557cd8de0f857f4bb1cacc28a6af1\"},\"selected_overwrite\":{\"bytes\":586,\"sha256\":\"3fdab74ef9d7dec0b71eead67a1c51fe4f5945690d9bdb383b66c9882fdb8be2\",\"git_blob\":\"322800080fab10bbea04e6fca980e0ede1e2c9df\"},\"selected_residual_quarter\":{\"bytes\":593,\"sha256\":\"d10bcfb0837b773dbde2d2206199cafc49180b07c8b2ba66eb8deaa3b4caf0b6\",\"git_blob\":\"c774771d05b99ed838f1f62dde9ac49bf99a46a8\"},\"numeric_identity_text_head\":{\"bytes\":594,\"sha256\":\"a3cc29b7024b67de5ece0b5c38ff685c875395b7920c0bc84c9171259f26132f\",\"git_blob\":\"6e88a8d0875dff343744fd21839e3d5832840f7c\"}}")
_WARM_NATIVE_REQUESTS=json.loads("{\"identity\":\"89be1ea1628cac4b4c4a0c82abfdea1d0a424ca6\",\"selected_overwrite\":\"9fbf6e5107f4c4449f1b3decf94b6f71eddc535c\",\"selected_residual_quarter\":\"8fea688ddff729678741047818966ec6f9d42d51\",\"numeric_identity_text_head\":\"035b40e516f535a477d7b65b4210651608eee5b3\"}")
_ALL_INPUTS=json.loads("{\"neural_media_codecs.py\":[11489,\"628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36\"],\"neural_media_model.py\":[42699,\"4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8\"],\"actual_ndu_assessment.py\":[21617,\"7c30a83f70bf22f46fe484d0c86342fb9d3dffc3b6c027aa4fe36f058288121d\"],\"joint_core.py\":[34123,\"99fc1ebffbebde727a616d3a2a9f48b2209af6cbe0714bf73662d988295f6a4b\"],\"ENCODER_ACTUAL.json\":[51958,\"66d6c7023862f056758b1f1eabff7d594eabad79cf20dc8cb7515cc80e5e5346\"],\"CURRENT.f32\":[3308492,\"730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2\"],\"BANK_ORIGINALS.tar.gz\":[1197506,\"dc4935329d560550f84865584f2474f75160c94b5a806ea7875ad3126f861c52\"],\"J1_LOADER.py\":[29784,\"0c9d83017c12894289754ffbadb31c95f39b51f3428e4a6fec7d2ab7ad506548\"],\"selected_restore_core.py\":[19131,\"3a372620891c78637a861819c1c4656b91fdaa6679fc99e9be7054842fc2d683\"],\"J2_REGISTRATION.json\":[3954,\"7c0cf51db6aeff0541be38cd4311a6b4d157aa2a8970ebbeca320bb1546fb905\"],\"J2_ORIGINAL_CALLER.py\":[18703,\"56f8e908b4196643909c617cb5e076f84e6c877d8bfa5dc0c1a7cf64fdb9aaf0\"]}")
_NATIVE_PATHS=json.loads("{\"CURRENT.f32\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-local-input-recovery-v1/CURRENT.f32\",\"BANK_ORIGINALS.tar.gz\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-local-input-recovery-v1/BANK_ORIGINALS.tar.gz\"}")
CALLER=(23504,"638d54735c5627522deef69b6f5e1bf4a9212b6be9c32fb9474548c11efae2b3")
_ROUTES=list(_STUDY_REQUESTS)
_ROOT_PREFIX="/home/qian-qi/HeptaRuntimeTasks/ndu-j2-cold-qualification-v1-"
MEDIA_CAP=3642468
RESULT_CAP=32768
MAGIC=b"HEPTAJ2COLDv1\0\0\0"
def admit_config(raw):
    global ROOT
    need(raw==_ENTRY_RAW and sha(raw)==sys.argv[1],"same whole immutable cold envelope")
    c=parse(raw)
    fields={"schema","root","route","owning_task","run_nonce","outer_source","outer_requested","affinity_cpu",
            "python","runtime","backend_receipt","files","caller","bootstrap","registration","declaration"}
    need(set(c)==fields and c["schema"]=="hepta.J2.rog-cold-envelope.v1" and c["route"] in _ROUTES,
         "separate fixed one-route cold qualification envelope")
    ROOT=Path(_ROOT_PREFIX+str(_ROUTES.index(c["route"])).zfill(2))
    need(c["root"]==str(ROOT) and c["owning_task"]=="ndu-j2-cold-"+c["route"].replace("_","-")+"-v1" and
         re.fullmatch(r"[0-9a-f]{32}",c["run_nonce"]) is not None,"fresh separate qualification identity")
    need(c["outer_requested"]=={"host":"rog","cpu_quota_percent":100,"memory_max_bytes":536870912,"nice":15,"timeout_seconds":120},
         "unchanged additional outer constraints")
    need(c["runtime"]==_RUNTIME and c["python"]==_PYTHON and c["affinity_cpu"]==0 and
         0 in os.sched_getaffinity(0),"same actual qualified local CPU backend")
    args=sys.orig_argv
    need(args.count("-c")==1 and "-I" in args[:args.index("-c")] and "-B" in args[:args.index("-c")],
         "actual isolated no-bytecode source entry")
    source=args[args.index("-c")+1].encode()
    need(pin(source)==c["outer_source"],"executed whole cold transport source")
    need((len(inline(c["caller"])),c["caller"]["sha256"])==CALLER and
         (len(inline(c["bootstrap"])),c["bootstrap"]["sha256"])==BOOTSTRAP,
         "exact qualification caller and unchanged bounded bootstrap")
    return c,source

def admit_registration(c):
    raw=inline(c["registration"]);need(pin(raw)==_QUALIFICATION_REG,"whole separately frozen cold registration")
    r=parse(raw)
    need(r["family_id"]=="J2_cold_forward_qualification_v1" and r["runtime"]==_RUNTIME and
         r["route_order"]==_ROUTES and r["qualification_caller"]==pin(inline(c["caller"])),
         "same fixed qualification-only family and actual source")
    backend=inline(c["backend_receipt"]);need(pin(backend)==_BACKEND,"complete actual original same-limit backend qualification")
    observed=parse(backend)
    need(observed["observation"]["backend_ready"] is True and observed["terminal"]["exit_code"]==0 and
         observed["terminal"]["output_complete"] is True and match_runtime(observed["observation"],c["runtime"]),
         "actual prior successful qualified runtime")
    return raw,r,backend

def admit_inputs(c,registration_raw):
    files=c["files"]
    need(type(files) is list and len(files)==16 and len({x["name"] for x in files})==16,
         "exact sixteen complete qualification inputs")
    rows={x["name"]:x for x in files}
    need("COLD_REQUEST.json" in rows,"whole qualification request")
    request_raw=inline(rows["COLD_REQUEST.json"]);need(len(request_raw)<=16384,"bounded embedded request")
    request=parse(request_raw)
    need(set(request)=={"schema","family_id","route","runtime","study_request_sha256","current_checkpoint_sha256",
                       "qualification_registration","warm"} and
         request["schema"]=="hepta.j2.cold-forward-request.v1" and
         request["family_id"]=="J2_cold_forward_qualification_v1" and
         request["route"]==c["route"] and request["runtime"]==c["runtime"],"exact independent qualification request")
    need(inline(request["qualification_registration"])==registration_raw and
         pin(registration_raw)=={k:request["qualification_registration"][k] for k in ("bytes","sha256","git_blob")},
         "complete same embedded separate registration")
    warm=request["warm"]
    need(set(warm)=={"native_job","native_request_git","receipt","cohort","audit"} and
         re.fullmatch(r"[0-9a-f]+-[0-9a-f]+-[0-9a-f]+",warm["native_job"]) is not None and
         warm["native_request_git"]==_WARM_NATIVE_REQUESTS[c["route"]],"one previously completed original route identity")
    expected_rows=dict(_ALL_INPUTS);p=_STUDY_REQUESTS[c["route"]]
    expected_rows["J2_REQUEST.json"]=[p["bytes"],p["sha256"]]
    expected_rows["COLD_REQUEST.json"]=[len(request_raw),sha(request_raw)]
    for name,key,cap in (("WARM_RECEIPT.json","receipt",65536),("WARM_COHORT.json.gz","cohort",262144),
                         ("WARM_AUDIT.json.gz","audit",2097152)):
        p=warm[key]
        need(set(p)=={"bytes","sha256","git_blob"} and type(p["bytes"]) is int and 0<p["bytes"]<=cap and
             re.fullmatch(r"[0-9a-f]{64}",p["sha256"]) is not None and
             re.fullmatch(r"[0-9a-f]{40}",p["git_blob"]) is not None,"complete bounded original warm evidence pin")
        expected_rows[name]=[p["bytes"],p["sha256"]]
    need(set(rows)==set(expected_rows),"no omitted or additional private input")
    native_paths=dict(_NATIVE_PATHS)
    original_root="/home/qian-qi/HeptaRuntimeTasks/ndu-j2-restoration-snapshot-v1-"+str(_ROUTES.index(c["route"])).zfill(2)+"/work/"
    native_paths.update({"WARM_COHORT.json.gz":original_root+"J2_COHORT.json.gz",
                         "WARM_AUDIT.json.gz":original_root+"J2_AUDIT.json.gz"})
    bodies={};origins=[{"path":str(_BASE_PATH),**_BASE_PIN}]
    for row in files:
        need((row["bytes"],row["sha256"])==tuple(expected_rows[row["name"]]) and 0<row["bytes"]<=MAX_FILE,
             "whole fixed input expected identity")
        if row["name"] in native_paths:
            need(set(row)=={"name","bytes","sha256","source_path"} and row["source_path"]==native_paths[row["name"]],
                 "exact observed original native source path")
            body=strict_read(Path(row["source_path"]),row["bytes"],row["sha256"],True)
            origins.append({"path":row["source_path"],**pin(body)})
        else:
            need(set(row)=={"name","bytes","sha256","content"},"whole inline fixed qualification input")
            body=inline(row)
        bodies[row["name"]]=body
    need(sum(map(len,bodies.values()))<=7181266<=8388608,"complete unchanged private cap with tighter declared bound")
    for key,name in (("receipt","WARM_RECEIPT.json"),("cohort","WARM_COHORT.json.gz"),("audit","WARM_AUDIT.json.gz")):
        need(pin(bodies[name])==warm[key],"whole original qualified evidence body")
    receipt=parse(bodies["WARM_RECEIPT.json"])
    need(receipt["schema"]=="hepta.j2.completed-route-independent.v1" and receipt["passed"] is True and
         receipt["route"]==c["route"] and receipt["native_job"]==warm["native_job"] and
         receipt["request"]["git_blob"]==warm["native_request_git"] and
         receipt["cohort_gzip"]==warm["cohort"] and receipt["audit_gzip"]==warm["audit"] and
         receipt["all_output_bytes_received_and_verified"] is True,"whole ROOT-frozen actual original independent receipt")
    study=parse(bodies["J2_REQUEST.json"])
    need(study["route"]==c["route"] and study["registration_sha256"]==sha(bodies["J2_REGISTRATION.json"]) and
         request["study_request_sha256"]==sha(bodies["J2_REQUEST.json"]) and
         request["current_checkpoint_sha256"]==study["current_sha256"]==_ALL_INPUTS["CURRENT.f32"][1],
         "unchanged original study and complete current checkpoint")
    manifest_raw=inline(c["declaration"]);manifest=parse(manifest_raw)
    expected={"schema":"hepta-private-input-manifest-v1","owning_task":c["owning_task"],
        "is_private":True,"license_name":"Proprietary","total_bytes":sum(map(len,bodies.values())),
        "files":[{"name":x["name"],"path":str(ROOT/"inputs"/x["name"]),"bytes":x["bytes"],"sha256":x["sha256"]} for x in files]}
    need(manifest==expected,"complete actual sixteen-file declaration")
    return bodies,origins,manifest_raw,manifest

def prepare(c,raw,source,report):
    ctx=_BASE_PREPARE(c,raw,source,report)
    ctx["saved"].append(private_file(ROOT/"source"/"BASE_TRANSPORT.py",_BASE_RAW))
    for name in ("J1_LOADER.py","selected_restore_core.py","J2_ORIGINAL_CALLER.py"):
        size,digest=_ALL_INPUTS[name];body=strict_read(ROOT/"inputs"/name,size,digest,True)
        compile(body,str(ROOT/"inputs"/name),"exec");report["compiled_without_execution"].append(name)
    report.update(input_count=16,phase="J2_cold_qualification",route=c["route"],science_entry_attempts=0,
        base_transport_source=_BASE_PIN,original_J2_study_changed=False,qualification_only=True,
        qualification_registration_sha256=_QUALIFICATION_REG["sha256"])
    report.pop("baseline_science_entry_attempts",None)
    return ctx

import struct
def route_counts(route):
    heads={"identity":0,"selected_overwrite":72,"selected_residual_quarter":72,"numeric_identity_text_head":18}[route]
    return {"initial":1,"policy":9,"pre_flow":36,"post_flow":72,"head":heads,"emit":heads,
            "decode":4+heads,"feedback":292}

def verify_science(stdout,stderr,ctx,report):
    need(len(commands)==1 and commands[0]["returncode"]==0 and commands[0]["reaped"],
         "one successfully completed and solely reaped qualification child")
    lines=stdout.decode("utf-8","strict").splitlines();need(len(lines)==1,"one complete final caller JSON")
    final=parse(lines[0])
    need(final["schema"]=="hepta.j2.cold-forward.v1" and final["exit_code"]==0 and
         final["qualification_execution_completed"] is True and final["status"]=="COLD_FORWARD_COMPLETE" and
         final["all_whole_readback"] is True and final["independent_full_media_decode_pending"] is True,
         "complete separate cold forward, independent decode remains pending")
    expected_work={"hepta-input-attestation.json","hepta-process-resources.json","J2_COLD_RESULT.json",
                   "J2_COLD_MEDIA_0.bin","J2_COLD_MEDIA_1.bin"}
    need({p.name for p in (ROOT/"work").iterdir()}==expected_work,"exact complete cold output inventory")
    rows={};bodies={}
    for name,cap in (("J2_COLD_MEDIA_0.bin",MEDIA_CAP),("J2_COLD_MEDIA_1.bin",MEDIA_CAP),("J2_COLD_RESULT.json",RESULT_CAP)):
        rows[name],bodies[name]=output_row(ROOT/"work"/name,cap)
    need(sum(len(x) for x in bodies.values())<=7317704<7340032,"unchanged whole scientific output cap")
    need(len(final["artifacts"])==3 and {x["name"] for x in final["artifacts"]}==set(rows),"all announced whole cold artifacts")
    for claimed in final["artifacts"]:
        got=rows[claimed["name"]]
        need(claimed["whole_readback"] is True and all(claimed[k]==got[k] for k in ("bytes","sha256")),
             "actual complete cold output matches caller")
    need(final["result"]==next(x for x in final["artifacts"] if x["name"]=="J2_COLD_RESULT.json"),
         "same final whole cold result")
    inner=parse(bodies["J2_COLD_RESULT.json"]);route=cfg["route"]
    request=parse(strict_read(ROOT/"inputs"/"COLD_REQUEST.json",
        next(x["bytes"] for x in cfg["files"] if x["name"]=="COLD_REQUEST.json"),
        next(x["sha256"] for x in cfg["files"] if x["name"]=="COLD_REQUEST.json"),True))
    warm=request["warm"]
    receipt=parse(strict_read(ROOT/"inputs"/"WARM_RECEIPT.json",warm["receipt"]["bytes"],warm["receipt"]["sha256"],True))
    warm_bundle_raw=gunzip(strict_read(ROOT/"inputs"/"WARM_COHORT.json.gz",warm["cohort"]["bytes"],warm["cohort"]["sha256"],True),4194304)
    warm_audit_raw=gunzip(strict_read(ROOT/"inputs"/"WARM_AUDIT.json.gz",warm["audit"]["bytes"],warm["audit"]["sha256"],True),16777216)
    need(pin(warm_bundle_raw)==receipt["cohort_decoded"] and pin(warm_audit_raw)==receipt["audit_decoded"],
         "whole same actual warm gzip and decoded bodies")
    warm_bundle=parse(warm_bundle_raw);warm_audit=parse(warm_audit_raw)
    need(inner["schema"]==final["schema"] and inner["exit_code"]==0 and
         inner["status"]=="COLD_FORWARD_COMPLETE" and inner["qualification_execution_completed"] is True and
         inner["route"]==route and inner["family_id"]=="J2_cold_forward_qualification_v1" and
         inner["qualification_registration_sha256"]==ctx["identity"]["registration_sha256"]==_QUALIFICATION_REG["sha256"],
         "same completed independent qualification")
    need(inner["original_study_registration_sha256"]==_ALL_INPUTS["J2_REGISTRATION.json"][1] and
         inner["original_native_request_git"]==_WARM_NATIVE_REQUESTS[route] and
         inner["warm_native_job"]==warm["native_job"] and inner["warm_receipt"]==warm["receipt"] and
         inner["warm_cohort"]==warm["cohort"] and inner["warm_audit"]==warm["audit"],
         "same completed original study and full qualified warm record")
    need(inner["context_ids"]==TRAIN_IDS and len(inner["contexts"])==len(warm_audit["contexts"])==8,
         "complete ordered original TRAIN8")
    total={k:8*v for k,v in route_counts(route).items()};actual=inner["actual_method_attempt_counters"]
    need(set(actual)=={"actual","proxy"} and set(actual["actual"])<=set(total) and
         all(actual["actual"].get(k,0)==v for k,v in total.items()) and actual["proxy"]=={} and
         inner["completed_actual_calls_with_zero_keys"]==total and
         inner["completed_model_methods"]==sum(total[k] for k in ("initial","policy","pre_flow","post_flow","head")),
         "one exact complete qualification call budget, zero proxy")
    need(all(inner[k]==0 for k in ("new_encoder_calls","new_encoder_VJP_calls","new_gradient_calls","new_parameter_updates","training_runs")) and
         inner["input_validation_codec_decodes"]==64 and inner["original_study_sources_changed"] is False,
         "no training, new encoder, optimizer or changed original science")
    need(inner["runtime"]["single_thread"] is True and inner["runtime"]["actual_affinity_cpus"]==[0] and
         match_runtime(inner["runtime"],cfg["runtime"]) and
         inner["runtime"]["torch_config_sha256"]=="cd818ce1023b8ac3851c5dfc430f9b0c42fcf72d1d3fe1caba197aae9e73e0cc",
         "same actual qualified backend configuration")
    need(inner["actual_process_limits"]=={"RLIMIT_"+k:PROFILE[k] for k in ("CPU","AS","FSIZE","NOFILE","CORE")},
         "unchanged actual scientific process limits")
    need(0<=inner["actual_cpu_seconds"]<=38 and 0<=inner["actual_wall_seconds"]<=48,
         "unchanged publication CPU/wall bounds")
    need(inner["caller_source"]==pin(inline(cfg["caller"])) and
         inner["original_caller_source"]==pin(inline(next(x for x in cfg["files"] if x["name"]=="J2_ORIGINAL_CALLER.py"))),
         "same whole qualification and immutable original caller sources")
    current_pin=receipt["current"]
    need(inner["current_checkpoint"]==current_pin and inner["post_forward_checkpoint"]==current_pin and
         inner["model_parameters_whole_unchanged"] is True and
         inner["original_sphere_transferred_by_exact_checkpoint_identity"] is True and
         receipt["whole_original_sphere"]["inside"] is True,"unchanged whole827123 shared words and preserved original sphere")
    need(inner["input_postimages_whole_equal"] is True and inner["protocol_attestation_and_resources_untouched"] is True and
         inner["all_listed_artifacts_whole_readback"] is True and inner["all_actual_generated_media_raw_bytes_retained"] is True,
         "whole original inputs, protocol files and every cold payload")
    need(inner["independent_full_media_decode_pending"] is True and inner["full_cold_qualification_claimed"] is False and
         inner["historical_warm_raw_bytes_available"] is False,"honest independent decode and historical byte scope")
    expected_inputs=[{k:x[k] for k in ("name","bytes","sha256")} for x in cfg["files"]]
    need(sorted(inner["request_and_source_inputs"],key=lambda x:x["name"])==sorted(expected_inputs,key=lambda x:x["name"]) and
         inner["artifacts"]==[x for x in final["artifacts"] if x["name"]!="J2_COLD_RESULT.json"],
         "all16 original input and actual media artifact readbacks")
    counts=route_counts(route);media_rows=[];all_descriptor_equal=True
    for shard in range(2):
        data=bodies["J2_COLD_MEDIA_"+str(shard)+".bin"];need(data[:16]==MAGIC,"complete cold media binary header")
        at=16;records=0;raw_total=0
        for ci in range(shard*4,shard*4+4):
            tree=warm_audit["contexts"][ci];record=inner["contexts"][ci]
            need(record["context"]==ci and record["video_id"]==tree["video_id"]==TRAIN_IDS[ci] and
                 record["payload_count"]==counts["decode"]==len(tree["payloads"]) and record["actual_counts"]==counts,
                 "same actual complete per-context budget")
            observed_equal=0;context_bytes=0
            for pi,descriptor in enumerate(tree["payloads"]):
                need(at+8<=len(data),"complete cold payload record header")
                got_ci,mode,pid,size=struct.unpack_from("<BBHI",data,at);at+=8
                need(got_ci==ci and mode==descriptor["mode"] and pid==pi and 0<=size<=32768 and (mode==0 or size>0) and at+size<=len(data),
                     "ordered actual complete payload instance")
                raw=data[at:at+size];at+=size;records+=1;raw_total+=size;context_bytes+=size
                observed_equal+=size==descriptor["bytes"] and sha(raw)==descriptor["sha256"]
            need(context_bytes==record["payload_raw_bytes"] and
                 record["warm_audit_sha256"]==sha(science_canonical(tree)) and
                 0<=record["payload_descriptors_equal"]<=counts["decode"] and
                 0<=record["leaf_quality_rows_equal"]<=73,"complete context and actual descriptor comparison fields")
            need(record["complete_native_audit_equal"]==(record["actual_audit_sha256"]==record["warm_audit_sha256"]),
                 "whole native audit comparison is exact canonical identity")
            if record["complete_native_audit_equal"]:
                need(record["payload_descriptors_equal"]==counts["decode"] and
                     record["leaf_quality_rows_equal"]==73 and record["actual_public_histories_equal"] is True and
                     record["actual_root_public_sha256"]==tree["root_public_sha256"] and
                     record["actual_root_state_f32_hex"]==tree["nodes"][0]["state_f32_hex"] and
                     record["actual_child_public_sha256"]==tree["child_public_sha256"] and
                     observed_equal==counts["decode"],"all same warm descriptors, qualities and histories")
            all_descriptor_equal=all_descriptor_equal and observed_equal==counts["decode"]
        need(at==len(data),"no omitted/trailing media bytes")
        media_rows.append({"shard":shard,"records":records,"raw_media_bytes":raw_total,**pin(data)})
    need(inner["media_format"]=={"magic_hex":MAGIC.hex(),"record_header":"<BBHI","shards":2,
         "all_payload_instances":8*counts["decode"],"maximum_each_bytes":MEDIA_CAP},"complete media format/count")
    expected_family=[{"scale":x["scale"],"assessment_sha256":sha(science_canonical(x["assessment"])),
                      "eligible":x["assessment"]["eligible"]} for x in warm_audit["price_family"]]
    need(len(inner["actual_three_price_assessments"])==3 and
         [x["scale"] for x in inner["actual_three_price_assessments"]]==[["1","1"],["1","2"],["1","4"]] and
         inner["all_three_price_assessments_equal"]==(inner["actual_three_price_assessments"]==expected_family),
         "same all three global exact assessment comparisons")
    need(inner["complete_cohort_equal"]==(inner["actual_cohort_sha256"]==sha(warm_bundle_raw)) and
         inner["original_warm_logical_eligible"]==receipt["logical_eligible"],"whole original cohort comparison; eligibility not presumed")
    match=(inner["model_parameters_whole_unchanged"] and inner["complete_cohort_equal"] and
           inner["all_three_price_assessments_equal"] and all(x["complete_native_audit_equal"] for x in inner["contexts"]))
    need(inner["native_warm_match"] is match and final["native_warm_match"] is match,
         "truthful complete cold native equivalence, including negative outcome")
    if match:
        need(inner["public_grouping"]==warm_bundle["public_grouping"] and
             inner["cold_actual_logical_eligible"]==receipt["logical_eligible"] and all_descriptor_equal,
             "complete same histories, exact assessments and actual cold raw byte descriptors")
    report.update(science_completed=True,qualification_execution_completed=True,transport_complete=True,
        native_warm_match=match,route=route,qualification_only=True,original_J2_study_changed=False,
        qualification_registration_sha256=_QUALIFICATION_REG["sha256"],
        original_native_request_git=inner["original_native_request_git"],warm_native_job=inner["warm_native_job"],
        warm_receipt=warm["receipt"],warm_cohort=warm["cohort"],warm_audit=warm["audit"],
        completed_actual_calls_with_zero_keys=total,completed_model_methods=inner["completed_model_methods"],
        actual_method_attempt_counters=actual,child_artifacts=list(rows.values()),media_shards=media_rows,
        all_warm_media_descriptors_equal=bool(all_descriptor_equal),
        original_warm_logical_eligible=receipt["logical_eligible"],cold_actual_logical_eligible=inner["cold_actual_logical_eligible"],
        actual_science_cpu_seconds=inner["actual_cpu_seconds"],actual_science_wall_seconds=inner["actual_wall_seconds"],
        actual_science_peak_rss_bytes=inner["peak_process_rss_bytes"],model_parameters_whole_unchanged=True,
        new_encoder_calls=0,new_gradient_calls=0,new_parameter_updates=0,training_runs=0,
        independent_full_media_decode_pending=True,full_cold_qualification_claimed=False,
        independent_outer_check_scope="Complete fresh raw media and every historical byte descriptor, exact same native audit/cohort/global-assessment hashes and original source/parameter/limits. PNG/WAV/AVI/text decoding and mathematical replay belong to the separate whole-byte JS verifier.")
    return final

def run_once(c,ctx,report):
    need(remaining()>=63,"full unchanged child wall and reap reserve")
    environment={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","LC_ALL":"C.UTF-8","PYTHONDONTWRITEBYTECODE":"1","CUDA_VISIBLE_DEVICES":"","TMPDIR":str(ROOT/"tmp"),**{k:"1" for k in THREADS},"HEPTA_PRIVATE_INPUT_ROOT":str(ROOT/"inputs"),"HEPTA_PRIVATE_INPUT_ATTESTATION":str(ROOT/"work"/"hepta-input-attestation.json"),"HEPTA_ROG_LAUNCH_CONTRACT":str(ROOT/"source"/"CHILD_LAUNCH.json")}
    argv=[c["python"]["requested"],"-I","-B",str(ROOT/"source"/"ROG_CHILD.py"),str(ROOT/"source"/"J1_CALLER.py")]
    report["science_entry_attempts"]=1
    report["outer_peak_rss_before_child_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    code,stdout,stderr=capture("J2_COLD_CHILD",argv,ROOT/"work",60,environment)
    need(code==0,"actual completed qualification child exit0")
    postimages(ctx,report)
    receipt,resources=resource_receipt(ctx,commands[0])
    report["observed_resource_receipt"]=receipt;report["observed_resources"]=resources
    report["final_caller_message"]=verify_science(stdout,stderr,ctx,report)
    outer_check();report["status"]="J2_COLD_FORWARD_COMPLETE"

def retained_outputs(report):
    rows=[];errors=[];total=0
    if commands and commands[0].get("pid") is not None and commands[0].get("reaped") is not True:
        return [],[{"reason":"child leader reap not established; no mutable spool/output is represented as a stable full read"}]
    for relative in ("J2_COLD_CHILD.stdout","J2_COLD_CHILD.stderr","work/hepta-input-attestation.json",
                     "work/hepta-process-resources.json","work/J2_COLD_MEDIA_0.bin","work/J2_COLD_MEDIA_1.bin",
                     "work/J2_COLD_MEDIA_PARTIAL.bin","work/J2_COLD_RESULT.json"):
        path=ROOT/relative
        if not path.exists():continue
        try:
            row,_=output_row(path,MAX_FILE);total+=row["bytes"]
            need(total<=16*1024*1024,"bounded complete retained output aggregate")
            rows.append(row)
        except Exception as error:errors.append({"path":relative,"type":type(error).__name__,"message":str(error)[:1024]})
    return rows,errors

def publish(report):
    outer_check();rows,errors=retained_outputs(report)
    report.update(commands=commands,retained_output_files=rows,retained_output_errors=errors,
        whole_outer_wall_seconds=time.monotonic()-START,whole_outer_cpu_seconds=time.process_time(),
        outer_peak_process_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        retry_performed=False,local_only=True,provider="local_heptaruntime",host="rog",
        resource_scope="Same child RLIMIT and60wall; extra H512MiB aggregate,100percent CPU,120wall unchanged.",
        count_scope="One fixed TRAIN8 cold forward for the same original route. This is additional qualification work, not a training run. Failure counters are attempts and do not certify completion.",
        historical_warm_raw_bytes_available=False,independent_full_media_decode_pending=True,
        full_cold_qualification_claimed=False,
        original_native_terminal_and_ROOT_whole_reception_required_before_qualification_closure=True)
    if errors:report.update(status="OUTPUT_READBACK_INCOMPLETE",transport_complete=False)
    result=private_file(ROOT/"ROG_RESULT.json",canonical(report))
    manifest={"schema":"hepta-j2-cold-rog-output-manifest-v1","result":result,"owning_task":cfg["owning_task"],
        "run_nonce":cfg["run_nonce"],"route":cfg["route"],"files":rows,
        "all_retained_whole_readback":not errors,"science_completed":report["science_completed"],
        "transport_complete":report["transport_complete"],
        "h_terminal_and_ROOT_full_reception_still_required":True,"independent_full_media_decode_pending":True}
    manifest_row=private_file(ROOT/"ROG_MANIFEST.json",canonical(manifest))
    outer_check();return result,manifest_row

def main():
    global cfg
    os.umask(0o077)
    need(sys.platform=="linux" and os.getuid()==os.geteuid() and os.geteuid()!=0,"ordinary Linux user")
    need(hasattr(os,"WNOWAIT") and signal.getsignal(signal.SIGCHLD)==signal.SIG_DFL,"exclusive child waiter")
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    report={"schema":"hepta-j2-cold-rog-run-v1","status":"NOT_STARTED","science_completed":False,
            "qualification_execution_completed":False,"native_warm_match":False,"transport_complete":False,"root_created":False}
    ctx=None;exit_code=1
    try:
        cfg,source=admit_config(_ENTRY_RAW);report["envelope"]=pin(_ENTRY_RAW)
        ctx=prepare(cfg,_ENTRY_RAW,source,report)
        report["status"]="STAGED_AND_COMPILED_NO_SCIENCE_YET"
        run_once(cfg,ctx,report);exit_code=0
    except Exception as error:
        report.update(status="COLD_QUALIFICATION_INCOMPLETE",science_completed=False,
            qualification_execution_completed=False,native_warm_match=False,transport_complete=False,
            error_type=type(error).__name__,error=str(error)[:2048],traceback=traceback.format_exc()[-8192:])
        if ctx is not None and (not commands or commands[0].get("reaped") is True):
            try:postimages(ctx,report)
            except Exception as post_error:report["postimage_error"]={"type":type(post_error).__name__,"message":str(post_error)[:1024]}
    if not report["root_created"]:
        print(json.dumps({"schema":report["schema"],"status":"NO_FRESH_LOCAL_ROOT","exit_code":1,
            "error_type":report.get("error_type"),"error":report.get("error"),"science_completed":False,
            "retry_performed":False},sort_keys=True),flush=True)
        return 1
    try:
        result,manifest=publish(report)
        if not report["transport_complete"]:exit_code=1
        print(json.dumps({"schema":report["schema"],"status":report["status"],"exit_code":exit_code,
            "science_completed":report["science_completed"],"qualification_execution_completed":report["qualification_execution_completed"],
            "native_warm_match":report["native_warm_match"],"transport_complete":report["transport_complete"],
            "result":result,"manifest":manifest,"whole_output_readback":not report["retained_output_errors"],
            "h_terminal_and_ROOT_full_reception_still_required":True,"independent_full_media_decode_pending":True,
            "full_cold_qualification_claimed":False},sort_keys=True),flush=True)
        outer_check()
    except Exception as error:
        print(json.dumps({"schema":report["schema"],"status":"OUTER_PUBLICATION_INCOMPLETE","exit_code":2,
            "error_type":type(error).__name__,"error":str(error)[:1024],"retry_performed":False},sort_keys=True),flush=True)
        return 2
    return exit_code
if __name__=="__main__":raise SystemExit(main())
