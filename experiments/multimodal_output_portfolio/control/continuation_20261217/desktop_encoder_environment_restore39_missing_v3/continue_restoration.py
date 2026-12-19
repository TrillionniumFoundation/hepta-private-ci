"""Explicit missing-only continuation of a failed fixed39 restoration; no model import."""
import hashlib, json, os, platform, re, resource, signal, stat, sys, time, traceback
from pathlib import Path
START=time.monotonic()
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-encoder-science-restore-missing-20261218-v3")
PREVIOUS=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-encoder-science-restore-missing-20261218-v2")
OLD=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-encoder-science-restore-20261218-v1")
TARGET=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv")
BASE="/usr/bin/python3.12"
BASE_SHA="665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a"
HELPER=OLD/"sources/restore_environment.py"
HELPER_SHA="54990b9c3d6c8ac0549b979719c1b82b2c8946e1371dae5c8df401173b0f1f28"
CHILD=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-fixed39-missing-wheel-download-20261218-v3.py")
CHILD_SHA="0572ee36d73a9f9ec07b3d6b0236b00f21d2764d9cadd68b29a94936443b1521"
H={}
R={"schema":"hepta.encoder.fixed39-environment-restoration-continuation.v2","commands":[],
   "environment_restored":False,"model_imported":False,"model_downloaded":False,"encoder_accepted":False,
   "science_executed":False,"automatic_next_stage":False,"retries":0,
   "command_deadline_seconds":840,"outer_timeout_requested_seconds":900}
EVIDENCE=None

def need(ok,code):
    if not ok:raise RuntimeError(code)

def check():
    need(time.monotonic()-START<840,"COMMAND_CHECKPOINT_DEADLINE")

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}

def encode(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def exact_original(raw,expected):
    need(type(raw) is str and type(expected) is dict and set(expected)=={"bytes","sha256","git_blob"},
         "EXACT_ORIGINAL_TYPES")
    body=raw.encode();need(pin(body)==expected,"EXACT_ORIGINAL_IDENTITY")
    return body,json.loads(body)

def helper():
    fd=os.open(HELPER,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        before=os.fstat(fd)
        need(HELPER.resolve()==HELPER and stat.S_ISREG(before.st_mode)
             and before.st_nlink==1 and before.st_size==29914,"FROZEN_HELPER_FILE")
        raw=b""
        while len(raw)<=29914:
            check();block=os.read(fd,29915-len(raw))
            if not block:break
            raw+=block
        after=os.fstat(fd)
        fields=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        need(len(raw)==29914 and hashlib.sha256(raw).hexdigest()==HELPER_SHA
             and fields(before)==fields(after)==fields(os.stat(HELPER,follow_symlinks=False)),
             "FROZEN_HELPER_IDENTITY")
    finally:os.close(fd)
    namespace={"__name__":"fixed39_reviewed_definitions","__file__":str(HELPER)}
    exec(compile(raw,str(HELPER),"exec"),namespace)
    namespace["START"]=START
    return namespace,raw

def prepare_input(raw):
    need(len(raw)<=1048576,"CONTINUATION_INPUT_BOUND")
    data=json.loads(raw)
    need(set(data)=={"schema","fixed_input_original","continuation_plan_original","history_originals",
                     "download_record_originals","verified_copy_summary_original",
                     "previous_continuation_plan_original","previous_history_originals",
                     "previous_download_record_originals"}
         and data["schema"]=="hepta.encoder.fixed39-missing-input.v2","CONTINUATION_INPUT_SCHEMA")
    fixed_raw=data["fixed_input_original"].encode()
    need(hashlib.sha256(fixed_raw).hexdigest()=="d66a5fc4dfd3dbdabcdb91a33f7edc1ed4cc33f97814dc7594baa3075ac75627",
         "ORIGINAL_FIXED_INPUT")
    fixed,fixed_plan_raw,observed,lock=H["validated_input"](fixed_raw)
    plan_raw=data["continuation_plan_original"].encode();plan=json.loads(plan_raw)
    need(plan["schema"]=="hepta.encoder.fixed39-missing-continuation-plan.v2"
         and plan["root"]==str(ROOT) and plan["previous_root"]==str(OLD)
         and plan["target_venv"]==str(TARGET),"CONTINUATION_PATHS")
    need(set(data["history_originals"])=={"start","status","receipt"}==set(plan["history"]),
         "COMPLETE_FAILED_HISTORY")
    history={}
    for key,expected in plan["history"].items():
        body,value=exact_original(data["history_originals"][key],expected);history[key]=(body,value)
    prior=history["receipt"][1];terminal=history["status"][1];started=history["start"][1]
    need(pin(history["receipt"][0])=={"bytes":13289,
         "sha256":"ac7a7eb6203afd553a009e24a9aec43166c8c45fdcd831fc0f88c8ff5e44dedf",
         "git_blob":"cf7216148c84db6002205e4f85d3c1b1c212ddf5"},"FIXED_FAILED_RECEIPT")
    need(terminal["job_id"]=="1a28c698725-774e-7343" and terminal["state"]=="failed"
         and terminal["exit_code"]==1 and terminal["timed_out"] is False
         and terminal["output_complete"] is True and terminal["output_durable"] is True
         and terminal["terminal_publication_confirmed"] is True,"ACTUAL_FAILED_TERMINAL")
    need(started["job"]["id"]==terminal["job_id"] and
         started["job"]["request_digest"]=="ab1abfae27e3c39b050483ac458d75c8d1bdae312efa1adcd22dfdbed6c621de",
         "SAME_ORIGINAL_JOB")
    need(prior["environment_restored"] is False and prior["unsafe_child_group"] is False
         and len(prior["commands"])==1 and prior["commands"][0]["name"]=="01_download"
         and prior["commands"][0]["timeout"] is True and prior["commands"][0]["group_absent"] is True
         and prior["commands"][0]["leader_returncode_after_cleanup"]==-15,"FAILED_BEFORE_INSTALL")
    need(prior["input"]==pin(fixed_raw) and prior["plan"]==pin(fixed_plan_raw)
         and prior["source"]["sha256"]==HELPER_SHA,"ORIGINAL_SOURCE_INPUT_PLAN")
    limits=plan["limits"]
    need(limits["outer_seconds"]==900 and limits["command_deadline_seconds"]==840
         and limits["download_seconds"]==limits["install_seconds"]==360
         and limits["network_threads"]==4 and limits["socket_seconds"]==20
         and limits["range_max_bytes"]==8388608 and limits["largest_whole_file_bytes"]==196253677
         and limits["cgroup_memory_bytes"]==4294967296 and limits["cpu_quota_percent"]==100,
         "UNCHANGED_PHYSICAL_AND_TIME_LIMITS")
    return data,plan,plan_raw,fixed,fixed_plan_raw,fixed_raw,observed,lock,history,prior

def old_inputs(data,plan,fixed,prior):
    records=data["download_record_originals"]
    paths={p for p in prior["evidence"] if p.startswith("download_records/")}
    need(type(records) is dict and set(records)==paths and len(paths)==62,"ALL_PUBLISHED_OLD_RECORDS")
    by_id={p["id"]:p for p in fixed["parts"]};accepted={}
    for rel in sorted(paths):
        check();body=records[rel].encode();identity=pin(body)
        need({k:identity[k] for k in ("bytes","sha256")}==prior["evidence"][rel],
             "FAILED_RECEIPT_RECORD_PIN")
        need(H["exact"](OLD/rel,identity,262144)==body,"OLD_RECORD_BODY_CHANGED")
        row=json.loads(body);spec=by_id.get(row.get("id"))
        need(spec is not None and rel=="download_records/"+spec["id"]+".json"
             and all(row.get(k)==v for k,v in spec.items()),"ORIGINAL_RECORD_SPEC")
        H["save_raw"]("old_"+spec["id"]+".original.json",body)
        if row.get("complete") is not True:
            continue
        w=next(w for w in fixed["packages"] if w["name"]==spec["name"])
        headers=row["response"]["headers"]
        need(row.get("attempted") is True and row.get("response_admitted") is True
             and row.get("partial_identity_verified") is True and row.get("request_attempts")==1
             and row.get("read_bytes")==row.get("written_bytes")==spec["bytes"] and "error" not in row,
             "COMPLETE_ORIGINAL_PART")
        need(row["response"]["final_url"]==w["url"] and headers["Content-Length"]==[str(spec["bytes"])]
             and headers["Content-Encoding"] in ([],["identity"]) and not headers["Transfer-Encoding"],
             "ORIGINAL_HTTP_IDENTITY")
        need((spec["method"]=="range_get" and row["response"]["status"]==206 and headers["Content-Range"]==
              ["bytes %d-%d/%d"%(spec["first"],spec["last"],w["bytes"])]) or
             (spec["method"]=="full_get" and row["response"]["status"]==200 and not headers["Content-Range"]),
             "ORIGINAL_HTTP_RANGE")
        need(w["etag"] is None or headers["ETag"]==[w["etag"]],"ORIGINAL_ETAG")
        need(w["last_modified"] is None or headers["Last-Modified"]==[w["last_modified"]],
             "ORIGINAL_LAST_MODIFIED")
        path=OLD/"parts"/(spec["id"]+".part")
        need(row["retained_path"]==str(path),"ORIGINAL_PART_PATH")
        found,_=H["file_read"](path,spec["bytes"])
        need(all(found[k]==row["disk_identity"][k] for k in ("bytes","sha256","stat")),
             "CURRENT_FULL_ORIGINAL_PART_IDENTITY")
        accepted[spec["id"]]={"spec":spec,"path":str(path),"identity":found,"original_record":identity}
    selected=[p["id"] for p in fixed["parts"] if p["id"] in accepted]
    need(selected==plan["reused_original_part_ids"] and
         sum(x["identity"]["bytes"] for x in accepted.values())==plan["reused_original_part_bytes"],
         "EXPLICIT_REUSE_SET_NO_FALLBACK")
    copy_raw=data["verified_copy_summary_original"].encode()
    need({k:pin(copy_raw)[k] for k in ("bytes","sha256")}==
         prior["evidence"]["evidence/verified_copy_summary.json"],"COPIED_19_SUMMARY_PIN")
    need(H["exact"](OLD/"evidence/verified_copy_summary.json",pin(copy_raw),262144)==copy_raw,
         "COPIED_19_SUMMARY_CURRENT")
    copies=json.loads(copy_raw)
    expected={w["name"] for w in fixed["packages"] if w["origin"]=="verified_v6_wheel_copy"}
    need(set(copies)==expected and len(expected)==19,"COMPLETE_19_COPY_SET")
    observed_copies={}
    for w in fixed["packages"]:
        if w["name"] not in expected:continue
        row=copies[w["name"]];path=OLD/"wheelhouse"/w["filename"]
        need(row["path"]==str(path),"COPIED_WHEEL_OWNED_PATH")
        found,_=H["file_read"](path,w["bytes"])
        need(found==row["copy_identity"] and found["bytes"]==w["bytes"] and found["sha256"]==w["sha256"],
             "CURRENT_FULL_COPIED_WHEEL_IDENTITY")
        observed_copies[w["name"]]={"path":str(path),"identity":found}
    H["save_raw"]("old_verified_copy_summary.original.json",copy_raw)
    H["save"]("current_reuse_validation.json",{"parts":accepted,"wheels":observed_copies,
        "all_reads_full":True,"current_observation_is_not_immutable_lease":True,
        "unlisted_or_incomplete_old_files_read":False})
    return accepted,observed_copies

def previous_attempt(data,plan,fixed_raw,fixed_plan_raw):
    previous_raw,previous=exact_original(data["previous_continuation_plan_original"],
                                          plan["previous_continuation_plan"])
    need(pin(previous_raw)=={"bytes":15261,"sha256":"21a03f7f91902751e27f9bafb35a5c261076d836d8bc3f4d73033e87e228235c",
         "git_blob":"7630e2e47c4c370d19d83a761887410da881c3d0"}
         and previous["root"]==plan["previous_continuation_root"]==str(PREVIOUS),
         "FIXED_SECOND_PLAN_AND_ROOT")
    need(H["exact"](PREVIOUS/"evidence/continuation_plan.original.json",pin(previous_raw),262144)==previous_raw,
         "SECOND_PLAN_CURRENT_BYTES")
    originals=data["previous_history_originals"]
    need(set(originals)=={"start","status","receipt"}==set(plan["previous_history"]),"SECOND_HISTORY_SET")
    history={k:exact_original(originals[k],v) for k,v in plan["previous_history"].items()}
    prior=history["receipt"][1];terminal=history["status"][1];started=history["start"][1]
    need(pin(history["receipt"][0])=={"bytes":19194,
         "sha256":"70e28ea7c7d580a4ac8614770d98400f732ca8a3c28b9a5cf3a5bdb53fbdaed4",
         "git_blob":"9256c9d4541eff96cb95fe46553546c525810671"},"FIXED_SECOND_FAILED_RECEIPT")
    need(terminal["job_id"]=="1a28c891074-774e-74a8" and terminal["state"]=="failed"
         and terminal["exit_code"]==1 and terminal["timed_out"] is False
         and terminal["output_complete"] is True and terminal["output_durable"] is True
         and terminal["terminal_publication_confirmed"] is True,"SECOND_FAILED_TERMINAL")
    need(started["job"]["id"]==terminal["job_id"] and started["job"]["request_digest"]==
         "9a2ab5f564feaf51ee26f05159c75593df2ec61700f0f867da9d0504ca3fa66c","SECOND_JOB_BINDING")
    need(prior["environment_restored"] is False and prior["unsafe_child_group"] is False
         and len(prior["commands"])==1 and prior["commands"][0]["name"]=="01_missing_download"
         and prior["commands"][0]["timeout"] is True and prior["commands"][0]["group_absent"] is True
         and prior["commands"][0]["leader_returncode_after_cleanup"]==-15,"SECOND_BEFORE_INSTALL")
    need(prior["source"]=={"bytes":23359,"sha256":"7413e2b60f6a7557fde0cb070ec94125015465c3e5a08d1828699a88dba541e1",
         "git_blob":"8e9759910f434c0885eb925b1d0fbdae28f1f355"} and prior["fixed_input"]==pin(fixed_raw)
         and prior["fixed_plan"]==pin(fixed_plan_raw) and prior["continuation_plan"]==pin(previous_raw)
         and prior["prior_failed_attempt"]==plan["history"],"SECOND_SOURCE_AND_ORIGINAL_HISTORY")
    prior_input=H["exact"](PREVIOUS/"evidence/input.original.json",prior["input"],1048576)
    need(pin(prior_input)=={"bytes":513415,"sha256":"9d682116cafd671d7da709c2b7f024f0acb0a979c75bdce1ba2dd4c915ba0ba6",
         "git_blob":"5f100405bc8aca8502342ad6fa9c9a3b65bc5eb9"},"SECOND_INPUT_FIXED_IDENTITY")
    original=json.loads(prior_input)
    expected={k:data[k] for k in ("fixed_input_original","history_originals",
              "download_record_originals","verified_copy_summary_original")}
    expected.update(schema="hepta.encoder.fixed39-missing-input.v1",
                    continuation_plan_original=data["previous_continuation_plan_original"])
    need(original==expected,"FLAT_ORIGINAL_INPUT_CONTENT_UNCHANGED")
    need(H["exact"](PREVIOUS/"evidence/environment_receipt.json",pin(history["receipt"][0]),262144)==
         history["receipt"][0],"SECOND_RECEIPT_CURRENT_BYTES")
    return previous,previous_raw,history,prior

def previous_inputs(data,plan,fixed,previous,prior):
    records=data["previous_download_record_originals"]
    paths={p for p in prior["evidence"] if p.startswith("download_records/")}
    need(type(records) is dict and set(records)==paths and len(paths)==24,"ALL_SECOND_PUBLISHED_RECORDS")
    by_id={p["id"]:p for p in previous["network_requests"]};accepted={}
    for rel in sorted(paths):
        check();body=records[rel].encode();identity=pin(body)
        need({k:identity[k] for k in ("bytes","sha256")}==prior["evidence"][rel]
             and H["exact"](PREVIOUS/rel,identity,262144)==body,"SECOND_RECORD_CURRENT_PIN")
        row=json.loads(body);spec=by_id.get(row.get("id"))
        need(spec is not None and rel=="download_records/"+spec["id"]+".json"
             and all(row.get(k)==v for k,v in spec.items()),"SECOND_ORIGINAL_REQUEST_SPEC")
        H["save_raw"]("second_"+spec["id"]+".original.json",body)
        w=next(w for w in fixed["packages"] if w["name"]==spec["name"]);headers=row["response"]["headers"]
        need(row.get("complete") is True and row.get("attempted") is True and row.get("response_admitted") is True
             and row.get("partial_identity_verified") is True and row.get("request_attempts")==1
             and row.get("read_bytes")==row.get("written_bytes")==spec["bytes"] and "error" not in row,
             "COMPLETE_SECOND_PART")
        need(row["response"]["final_url"]==w["url"] and headers["Content-Length"]==[str(spec["bytes"])]
             and headers["Content-Encoding"] in ([],["identity"]) and not headers["Transfer-Encoding"],
             "SECOND_HTTP_IDENTITY")
        need((spec["method"]=="range_get" and row["response"]["status"]==206 and headers["Content-Range"]==
              ["bytes %d-%d/%d"%(spec["first"],spec["last"],w["bytes"])]) or
             (spec["method"]=="full_get" and row["response"]["status"]==200 and not headers["Content-Range"]),
             "SECOND_HTTP_RANGE")
        need(w["etag"] is None or headers["ETag"]==[w["etag"]],"SECOND_ETAG")
        need(w["last_modified"] is None or headers["Last-Modified"]==[w["last_modified"]],
             "SECOND_LAST_MODIFIED")
        path=PREVIOUS/"parts"/(spec["id"]+".part")
        need(row["retained_path"]==str(path),"SECOND_OWNED_PART_PATH")
        found,_=H["file_read"](path,spec["bytes"])
        need(all(found[k]==row["disk_identity"][k] for k in ("bytes","sha256","stat")),
             "CURRENT_FULL_SECOND_PART_IDENTITY")
        accepted[spec["id"]]={"spec":spec,"path":str(path),"identity":found,"original_record":identity}
    selected=[p["id"] for p in previous["network_requests"] if p["id"] in accepted]
    need(selected==plan["reused_continuation_request_ids"] and len(selected)==24
         and sum(x["identity"]["bytes"] for x in accepted.values())==
         plan["reused_continuation_request_bytes"]==168127699,"EXPLICIT_SECOND_REUSE_NO_FALLBACK")
    H["save"]("current_second_reuse_validation.json",{"parts":accepted,"all_reads_full":True,
        "current_observation_is_not_immutable_lease":True,"unlisted_or_incomplete_old_files_read":False})
    return accepted

def copy_whole(w,row):
    source=Path(row["path"]);partial=ROOT/"wheelhouse"/(w["filename"]+".partial")
    with partial.open("xb") as output:
        found,_=H["file_read"](source,w["bytes"],target=output)
        need(found==row["identity"],"REUSED_WHEEL_CHANGED_AFTER_PREFLIGHT")
        output.flush();os.fsync(output.fileno())
    result,_=H["file_read"](partial,w["bytes"])
    need(result["bytes"]==w["bytes"] and result["sha256"]==w["sha256"],"NEW_WHOLE_COPY_FULL_HASH")
    final=ROOT/"wheelhouse"/w["filename"];os.rename(partial,final);final.chmod(0o444)
    result["stat"]=H["stamp"](final.stat())
    return {"source_path":str(source),"source_identity":found,"path":str(final),"whole_identity":result}

def assemble(w,segments):
    partial=ROOT/"wheelhouse"/(w["filename"]+".partial");count=0;sha=hashlib.sha256();originals=[]
    with partial.open("xb") as target:
        for item in sorted(segments,key=lambda x:x["spec"]["first"]):
            spec=item["spec"]
            need(spec["name"]==w["name"] and spec["first"]==count and spec["last"]+1==count+spec["bytes"],
                 "ASSEMBLY_COMPLETE_CONTIGUOUS_COVERAGE")
            found,raw=H["file_read"](Path(item["path"]),spec["bytes"],collect=True)
            need(found==item["identity"],"ASSEMBLY_CURRENT_FULL_PART_IDENTITY")
            need(target.write(raw)==len(raw),"ASSEMBLY_WRITE")
            sha.update(raw);count+=len(raw)
            originals.append({"spec":spec,"path":item["path"],"identity":found,"original_record":item["original_record"]})
        target.flush();os.fsync(target.fileno())
    need(count==w["bytes"] and sha.hexdigest()==w["sha256"],"FULL_WHEEL_SOURCE_HASH")
    found,_=H["file_read"](partial,w["bytes"])
    need(found["bytes"]==w["bytes"] and found["sha256"]==w["sha256"],"INDEPENDENT_WHOLE_WHEEL_READBACK")
    final=ROOT/"wheelhouse"/w["filename"];os.rename(partial,final);final.chmod(0o444)
    found["stat"]=H["stamp"](final.stat())
    return {"path":str(final),"whole_identity":found,"segments":originals}

def main():
    global H,EVIDENCE
    need(len(sys.argv)==3 and all(re.fullmatch("[0-9a-f]{64}",x) for x in sys.argv[1:]),"BOUND_ARGUMENTS")
    need(sys.executable==BASE and sys.version_info[:3]==(3,12,3) and sys.platform=="linux"
         and platform.machine()=="x86_64","SYSTEM_PYTHON_IDENTITY")
    H,helper_raw=helper()
    source=Path(__file__);source_raw=H["exact"](source,{"sha256":sys.argv[1]},65536)
    raw=sys.stdin.buffer.read(1048577)
    need(hashlib.sha256(raw).hexdigest()==sys.argv[2],"STDIN_SHA")
    data,plan,plan_raw,fixed,fixed_plan_raw,fixed_raw,observed,lock,history,prior=prepare_input(raw)
    previous,previous_raw,second_history,second_prior=previous_attempt(data,plan,fixed_raw,fixed_plan_raw)
    child_raw=H["exact"](CHILD,{"sha256":CHILD_SHA},16384)
    H.update(ROOT=ROOT,START=START,R=R,ACTIVE=None,UNSAFE=False)
    R.update(source=pin(source_raw),input=pin(raw),continuation_plan=pin(plan_raw),
        fixed_input=pin(fixed_raw),fixed_plan=pin(fixed_plan_raw),loaded_helper=pin(helper_raw),
        prior_failed_attempt={k:pin(v[0]) for k,v in history.items()},
        prior_job_id="1a28c698725-774e-7343",prior_elapsed_seconds=prior["elapsed_seconds"],
        prior_usage=prior["usage"],prior_returncode=1,prior_timeout_command_seconds=360,
        original_failed_attempt_rewritten=False,actual_new_network_body_bytes=None,network_attempted=False,
        original_completed_parts_redownloaded=False,old_incomplete_payload_read=False,
        previous_continuation_failed_attempt={k:pin(v[0]) for k,v in second_history.items()},
        previous_continuation_job_id="1a28c891074-774e-74a8",
        previous_continuation_elapsed_seconds=second_prior["elapsed_seconds"],
        previous_continuation_usage=second_prior["usage"],previous_continuation_returncode=1,
        both_failed_attempts_preserved=True,unrecorded_previous_network_bytes=None)
    R["system_python"]=H["file_read"](Path(BASE),8014048)[0]
    need(R["system_python"]["bytes"]==8014048 and R["system_python"]["sha256"]==BASE_SHA,"SYSTEM_BINARY_PIN")
    R["resources_before"]=H["resource_state"]()
    soft=resource.getrlimit(resource.RLIMIT_FSIZE)[0]
    need(soft==resource.RLIM_INFINITY or soft>=196253677,"WHOLE_FILE_FSIZE_ADMISSION")
    need(ROOT.parent.resolve()==ROOT.parent and TARGET.parent.resolve()==TARGET.parent
         and TARGET.parent.is_dir() and not os.path.lexists(ROOT) and not os.path.lexists(TARGET),
         "FRESH_TASK_AND_ABSENT_SCIENCE_TARGET")
    ROOT.mkdir(mode=0o700)
    for name in ("evidence","sources","parts","download_records","wheelhouse","tmp","cache"):
        (ROOT/name).mkdir(mode=0o700)
    EVIDENCE=ROOT/"evidence";H["EVIDENCE"]=EVIDENCE
    H["save_raw"]("input.original.json",raw);H["save_raw"]("continuation_plan.original.json",plan_raw)
    H["save_raw"]("fixed_plan.original.json",fixed_plan_raw)
    H["save_raw"]("previous_continuation_plan.original.json",previous_raw)
    for key,(body,value) in second_history.items():H["save_raw"]("second_"+key+".original.json",body)
    for key,(body,value) in history.items():H["save_raw"]("prior_"+key+".original.json",body)
    for name,body in (("continue_restoration.py",source_raw),("download_missing.py",child_raw),
                      ("fixed39_base.original.py",helper_raw)):
        path=ROOT/"sources"/name
        with path.open("xb") as target:
            need(target.write(body)==len(body),"SOURCE_WRITE");target.flush();os.fsync(target.fileno())
        need(H["exact"](path,pin(body),65536)==body,"STAGED_SOURCE_IDENTITY")
    accepted,copies=old_inputs(data,plan,fixed,prior)
    second_accepted=previous_inputs(data,plan,fixed,previous,second_prior)
    R.update(reused_continuation_request_count=len(second_accepted),
        reused_continuation_request_bytes=sum(x["identity"]["bytes"] for x in second_accepted.values()))
    R.update(reused_original_part_count=len(accepted),
        reused_original_part_bytes=sum(x["identity"]["bytes"] for x in accepted.values()),
        reused_copied_whole_wheels=len(copies),reused_copied_whole_bytes=sum(x["identity"]["bytes"] for x in copies.values()))
    whole={}
    for w in fixed["packages"]:
        if w["name"] in copies:whole[w["name"]]=copy_whole(w,copies[w["name"]])
    H["save"]("copied_whole_wheels.json",whole)
    env={k:v for k,v in os.environ.items() if not k.startswith("PIP_")}
    env.update(PIP_CONFIG_FILE=os.devnull,PIP_KEYRING_PROVIDER="disabled",PIP_NO_INPUT="1",
        TMPDIR=str(ROOT/"tmp"),XDG_CACHE_HOME=str(ROOT/"cache"),PYTHONDONTWRITEBYTECODE="1",
        OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1")
    duration=min(360,840-(time.monotonic()-START))
    need(duration>0,"DOWNLOAD_WINDOW_REMAINING")
    child=ROOT/"sources/download_missing.py"
    R["network_attempted"]=True
    H["run"]("01_missing_download",[BASE,"-I","-S","-B","-u",str(child),CHILD_SHA,
                 pin(plan_raw)["sha256"],str(int(duration*1000))],duration,env)
    download_raw=H["exact"](ROOT/"download_records/receipt.json",{},262144)
    need(download_raw==(EVIDENCE/"01_missing_download.stdout").read_bytes(),"DOWNLOAD_STDOUT_RECEIPT")
    download=json.loads(download_raw)
    requests=plan["network_requests"]
    need(download["schema"]=="hepta.encoder.fixed39-missing-download.v2" and download["complete"] is True
         and download["plan_sha256"]==pin(plan_raw)["sha256"] and download["source_sha256"]==CHILD_SHA
         and download["logical_requests"]==len(requests) and download["written_bytes"]==plan["network_body_bytes"]
         and [x["id"] for x in download["parts"]]==[x["id"] for x in requests],
         "EXACT_MISSING_DOWNLOAD_COMPLETE")
    segments=list(accepted.values())+list(second_accepted.values())
    for spec,declared in zip(requests,download["parts"]):
        need(declared["complete"] is True and declared["request_attempts"]==1,"NEW_PART_SUMMARY")
        row_raw=H["exact"](ROOT/"download_records"/(spec["id"]+".json"),declared["record"],262144)
        row=json.loads(row_raw);path=ROOT/"parts"/(spec["id"]+".part")
        need(all(row.get(k)==v for k,v in spec.items()) and row["complete"] is True
             and row["response_admitted"] is True and row["partial_identity_verified"] is True
             and row["request_attempts"]==1 and row["written_bytes"]==spec["bytes"]
             and row["retained_path"]==str(path),"NEW_PART_COMPLETE_RECORD")
        found,_=H["file_read"](path,spec["bytes"])
        need(all(found[k]==row["disk_identity"][k] for k in ("bytes","sha256","stat")),
             "NEW_PART_DISK_REVALIDATION")
        segments.append({"spec":spec,"path":str(path),"identity":found,"original_record":declared["record"]})
    R["actual_new_network_body_bytes"]=download["written_bytes"]
    R["new_logical_GET_requests"]=download["logical_requests"]
    for w in fixed["packages"]:
        if w["origin"]=="official_fixed_url":
            whole[w["name"]]=assemble(w,[x for x in segments if x["spec"]["name"]==w["name"]])
    H["save"]("all_assembled_wheels.json",whole)
    need({p.name for p in (ROOT/"wheelhouse").iterdir()}=={w["filename"] for w in fixed["packages"]},
         "EXACT_39_WHEELHOUSE")
    meta_paths={}
    for w in fixed["packages"]:
        path=ROOT/"wheelhouse"/w["filename"];found,_=H["file_read"](path,w["bytes"])
        need(found["bytes"]==w["bytes"] and found["sha256"]==w["sha256"],"PREINSTALL_FULL_WHEEL")
        meta_paths[w["name"]]=H["wheel_metadata"](path,w)
    TARGET.mkdir(mode=0o700)
    H["run"]("02_venv",[BASE,"-I","-S","-B","-m","venv","--without-pip","--copies",str(TARGET)],60,env)
    for name in ("python","python3","python3.12"):
        need(H["identity"](TARGET/"bin"/name,8014048)=={"bytes":8014048,"sha256":BASE_SHA},"COPIED_PYTHON")
    py=str(TARGET/"bin/python");pipwheel=next(w for w in fixed["packages"] if w["name"]=="pip")
    H["save_raw"]("pip.lock",(str(ROOT/"wheelhouse"/pipwheel["filename"])+" --hash=sha256:"+pipwheel["sha256"]+"\n").encode())
    H["save_raw"]("remaining.lock",("\n".join(str(ROOT/"wheelhouse"/w["filename"])+" --hash=sha256:"+w["sha256"]
        for w in fixed["packages"] if w["name"]!="pip")+"\n").encode())
    pip_flags=["--disable-pip-version-check","--no-cache-dir","--retries","0","--timeout","20"]
    install_flags=["install","--no-index","--no-deps","--no-compile","--only-binary=:all:",
                   "--require-hashes","--progress-bar","off"]
    end=time.monotonic()+360
    H["run"]("03_pip",[py,"-I","-B",str(ROOT/"wheelhouse"/pipwheel["filename"])+"/pip"]+pip_flags+
        install_flags+["--report",str(EVIDENCE/"pip_install.original.json"),"-r",str(EVIDENCE/"pip.lock")],60,env)
    remaining=end-time.monotonic();need(remaining>0,"SHARED_INSTALL_WINDOW_REMAINING")
    H["run"]("04_install",[py,"-I","-B","-m","pip"]+pip_flags+install_flags+
        ["--report",str(EVIDENCE/"install.original.json"),"-r",str(EVIDENCE/"remaining.lock")],remaining,env)
    need(time.monotonic()<=end,"SHARED_INSTALL_WINDOW")
    H["run"]("05_check",[py,"-I","-B","-m","pip"]+pip_flags+["check"],20,env)
    H["run"]("06_layout",[py,"-I","-B","-c",H["LAYOUT"]],10,env)
    layout=json.loads((EVIDENCE/"06_layout.stdout").read_bytes())
    need(layout=={"prefix":str(TARGET),"purelib":str(TARGET/"lib/python3.12/site-packages"),
         "platlib":str(TARGET/"lib/python3.12/site-packages"),"executable":py,
         "version":[3,12,3],"model_modules":[]},"ACTUAL_TARGET_LAYOUT")
    R["runtime_lock"]=H["verify_installed"](fixed["packages"],meta_paths,observed,lock)
    need(H["exact"](source,pin(source_raw),65536)==source_raw
         and H["exact"](HELPER,pin(helper_raw),65536)==helper_raw,"SOURCE_CLOSURE_UNCHANGED")
    R["resources_after"]=H["resource_state"]();check()
    R.update(environment_restored=True,new_python=py,installed_package_count=39,
        final_whole_wheel_count=39,final_whole_wheel_bytes=289775794,old_V6_evidence_modified=False,
        old_failed_task_modified=False,ABI_or_model_loading_tested=False,power_loss_durability_proven=False)

def stop(signum,frame):
    raise TimeoutError("PARENT_SIGNAL:"+str(signum))

if __name__=="__main__":
    code=1
    for sig in (signal.SIGTERM,signal.SIGINT):signal.signal(sig,stop)
    try:
        main();code=0
    except BaseException as exc:
        R.update(error=repr(exc),traceback=traceback.format_exc(),environment_restored=False)
    finally:
        R["elapsed_seconds"]=time.monotonic()-START
        own,children=resource.getrusage(resource.RUSAGE_SELF),resource.getrusage(resource.RUSAGE_CHILDREN)
        R["usage"]={"parent_cpu_seconds":own.ru_utime+own.ru_stime,
            "reaped_children_cpu_seconds":children.ru_utime+children.ru_stime,
            "aggregate_cpu_seconds":own.ru_utime+own.ru_stime+children.ru_utime+children.ru_stime,
            "parent_maxrss_bytes":own.ru_maxrss*1024,"children_maxrss_bytes":children.ru_maxrss*1024,
            "maxrss_values_are_not_additive":True}
        if R.get("network_attempted") is False:R["actual_new_network_body_bytes"]=0
        R["unsafe_child_group"]=bool(H.get("UNSAFE",False))
        if R["unsafe_child_group"]:R["environment_restored"]=False;code=1
        if EVIDENCE is not None:
            try:
                files=[p for name in ("evidence","sources","download_records")
                       for p in sorted((ROOT/name).iterdir()) if p.is_file()]
                R["evidence"]={str(p.relative_to(ROOT)):H["identity"](p) for p in files}
                R["evidence_bytes_before_receipt"]=sum(x["bytes"] for x in R["evidence"].values())
                need(R["evidence_bytes_before_receipt"]<=8388608,"POSTOBSERVED_EVIDENCE_BOUND")
                H["save"]("environment_receipt.json",R)
            except BaseException as exc:
                R.update(environment_restored=False,publication_error=repr(exc));code=1
        print(encode(R).decode(),end="")
    sys.exit(code)
