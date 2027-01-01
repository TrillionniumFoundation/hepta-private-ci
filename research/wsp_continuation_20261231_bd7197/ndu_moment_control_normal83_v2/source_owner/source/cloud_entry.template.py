"""Normal PUBLIC_ML90 wrapper. One unchanged 83-case child; raw custody on known failure."""
import time
START=time.monotonic()
import os,sys,signal,resource,threading
if (threading.current_thread() is not threading.main_thread() or threading.active_count()!=1
        or set(os.listdir('/proc/self/task'))!={str(os.getpid())}):
    raise RuntimeError('FRESH_SINGLE_THREAD_USER_PROCESS_REQUIRED_BEFORE_RESOURCE_SETUP')
HARD=START+88.0
def deadline_signal(signum,frame):
    if time.monotonic()>=HARD:
        os._exit(124)
    raise TimeoutError("PUBLIC90_WRAPPER_DEADLINE")
for _sig in (signal.SIGALRM,signal.SIGTERM,signal.SIGXCPU):
    signal.signal(_sig,deadline_signal)
def lower(kind,soft,hard):
    a,b=resource.getrlimit(kind)
    hard=hard if b==resource.RLIM_INFINITY else min(b,hard)
    soft=soft if a==resource.RLIM_INFINITY else min(a,soft)
    resource.setrlimit(kind,(min(soft,hard),hard))
lower(resource.RLIMIT_CPU,60,61)
lower(resource.RLIMIT_AS,512<<20,512<<20)
lower(resource.RLIMIT_FSIZE,32<<20,32<<20)
lower(resource.RLIMIT_CORE,0,0)
signal.setitimer(signal.ITIMER_REAL,max(.001,HARD-time.monotonic()))
sys.dont_write_bytecode=True
import base64,hashlib,json,stat,subprocess,traceback,zipfile,zlib
from pathlib import Path
RUN="wsp-bd719729-ndu83-public90-tomas-v2"
INNER="wsp-bd719729-ndu-moment-control-finite-v2"
PAYLOAD_B64="__PUBLIC83_PAYLOAD_B64__"
CASE=Path.cwd()/"NDU83_CASE"
FINITE=CASE/"finite_v2"
RAW=FINITE/"actual_once"
ARCHIVE=Path.cwd()/"NDU83_RAW_CUSTODY.zip"
SUMMARY=Path.cwd()/"NDU83_TRANSPORT_SUMMARY.json"
LOG_CAP=1<<20
ARCHIVE_CAP=31<<20
SUMMARY_CAP=1<<20
ARTIFACT_CAP=32<<20
ORIGINAL_PINS=[{"path":"FIXED_CASES.json","bytes":12636,"sha256":"1aa5be79fe4afbef4524f892a6b0e60c7d36139af0d0c8f6825fbd4aa2290d4f"},{"path":"INDEPENDENT_SOURCE_REVIEW.template.json","bytes":422,"sha256":"33970fc04a3b13cb1d89bc0b39371ed7285eb7751556552b2fbab6dc79e913c1"},{"path":"LIFECYCLE_REFINEMENT.json","bytes":1731,"sha256":"41b991beacd883ad66a1dfe4b43315871229393c2c96420ee804c0a112db59f2"},{"path":"NORMAL_ROUTE_REQUEST.template.json","bytes":1627,"sha256":"0767d73f46ba7082acf11ec2c1f1b98bfd1f227dff1af00c7105eee50de065a4"},{"path":"PRESERVATION_MANIFEST.json","bytes":5239,"sha256":"6f8e0417cadbfaf4795eeb2bb3b9f4b62d913ea32282ad00aebbee8e58d9849a"},{"path":"PROTOCOL_ZH.md","bytes":7830,"sha256":"dcd3247680a2494c89119e2f85a7796f676784aa3c3e8360847d636b1efcfbd4"},{"path":"README_ZH.md","bytes":782,"sha256":"3d690425eeba46222a3be972b8163e9b2fbe06107f17d810ed2e2b4a2b605cc6"},{"path":"REMOTE_READBACK.json","bytes":6269,"sha256":"c17868446e5e3280ba88f44eafa7cca233d1f646bb0d673c48308687f69c212b"},{"path":"ROOT_ADMISSION.template.json","bytes":594,"sha256":"17289e090e849585b2b7848e0c49f95acb62f203aeaf0d606f3323a6217bd816"},{"path":"SOURCE_FREEZE.json","bytes":3243,"sha256":"37728332b663af6f854fbbc62ff80c67af92128f77c75208e9b67404f15a2614"},{"path":"history/control_v1/INDEPENDENT_MATHEMATICAL_REVIEW.json","bytes":3190,"sha256":"defc8118e65e437ecec5b811fad9ade5099b00288e37a462bb2986fbd43cc414"},{"path":"history/control_v1/REVIEW_FINDINGS_ZH.md","bytes":3171,"sha256":"86ab70a305a1c3ffb7f9359869f5dade17505759a2abe48ebb2e963f4ba5c985"},{"path":"history/control_v1/THEOREM_ZH.md","bytes":10480,"sha256":"0307c3263b1ce4722a96c3e191d24f539be83a60efac8af432a354555520e47e"},{"path":"history/finite_v1/NORMAL_ROUTE_REQUEST.template.json","bytes":1066,"sha256":"1f26ba3cabfd9b2b430e99b7e2105e5885ccaa0c9424e5c83d5a0e901c47cb5c"},{"path":"history/finite_v1/PROTOCOL_ZH.md","bytes":6432,"sha256":"580cee01e7ccee8941f4959a7d374ff55015e8858c45b4fb395cb4bacad3f2d2"},{"path":"history/finite_v1/ROOT_ADMISSION.template.json","bytes":594,"sha256":"e3f3ae55e6da1afd5e3dd1196a49a4861a34b7c9efd6a5ee538059b760a7142a"},{"path":"history/finite_v1/SOURCE_FREEZE.json","bytes":3080,"sha256":"26cb4a82792dee4d3186034dab2937c16aa7546fc2c693af44e5e7c05523d7ae"},{"path":"history/finite_v1/source/run_once.py","bytes":18413,"sha256":"9121ae37bb4d4721e2682f670f6b97cd8b0256b508c7f2d77f90445cb32a4a57"},{"path":"math/CONTROL_MATHEMATICAL_REVIEW.v2.json","bytes":3178,"sha256":"898217d5ecd71f3698394781d393c447d53ae4c09db40ab358331b8b2c8fc0f5"},{"path":"math/NDU_CLUSTER_MOMENT_EXTREMA_ZH.md","bytes":15889,"sha256":"a55fdc5bdcdffd30e176933883612f59bd246fd07d747f0d4d70f147313ce4f8"},{"path":"math/NDU_GLOBAL_CONTROL_DUAL_ZH.md","bytes":11390,"sha256":"b0164652d1029fe15ae4fd5435d83189aa1c70e110a60481b06a7dd12030f8a3"},{"path":"source/component_checks.py","bytes":21392,"sha256":"da9348e26679e25c1d2c5891d0e3e9bbc54f4c9610fa2accf8c48da456328067"},{"path":"source/moment_region_bounds.py","bytes":10787,"sha256":"5e0c256ccf76a325d7054f085f68378ad5797d5bfc4184b9f1df24ab1d5b98f1"},{"path":"source/run_once.py","bytes":18807,"sha256":"277bb6f65138b3c11862c0cf527c25373abadc888afba4981d22e73bd66cd2fa"}]
ORIGINAL_FREEZE_SHA="37728332b663af6f854fbbc62ff80c67af92128f77c75208e9b67404f15a2614"
ORIGINAL_REVIEW_SHA="0e1126134e98db84388109c99f13080b7a89d642d74cbef4b8e1077f9e0668a4"
FIXTURES_SHA="1aa5be79fe4afbef4524f892a6b0e60c7d36139af0d0c8f6825fbd4aa2290d4f"
COUNTS={"original_file_writes":0,"target_popen_attempted":0,"target_popen_created":0,
        "target_terminal_observed":0,"target_reaped":0,"owned_group_cleanup_attempts":0,
        "raw_math_reexecutions":0,"wrapper_case_calls":0,"wrapper_RNG_calls":0}
def need(ok,message):
    if not ok: raise ValueError(message)
def wire(v):
    return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def desc(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def unique(raw):
    def pairs(xs):
        out={}
        for k,v in xs:
            need(k not in out,"DUPLICATE_JSON_KEY");out[k]=v
        return out
    def bad(v): raise ValueError("NONFINITE_JSON")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
def now_ok():
    need(time.monotonic()<HARD,"WRAPPER_88S_SUCCESS_BOUND")
def syncdir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)
def write_new(p,b,maximum=8<<20):
    need(len(b)<=maximum,"OUTPUT_SIZE")
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,"wb",closefd=False) as f:
            need(f.write(b)==len(b),"COMPLETE_WRITE");f.flush();os.fsync(fd)
    finally: os.close(fd)
    syncdir(p.parent)
def read(p,maximum=8<<20):
    need(not p.is_symlink(),"NO_SYMLINK_INPUT")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        a=os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=maximum,"REGULAR_BOUNDED_INPUT")
        with os.fdopen(fd,"rb",closefd=False) as f:b=f.read(maximum+1)
        z=os.fstat(fd);n=p.lstat()
        fields=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode","st_nlink")
        need(len(b)==a.st_size and all(getattr(a,k)==getattr(z,k)==getattr(n,k) for k in fields),
             "STABLE_COMPLETE_READ")
        return b
    finally:os.close(fd)
def payload():
    need(len(PAYLOAD_B64)<=262144,"PUBLIC_PAYLOAD_CAP")
    compressed=base64.b64decode(PAYLOAD_B64,validate=True)
    decoder=zlib.decompressobj()
    raw=decoder.decompress(compressed,(1<<20)+1)
    need(len(raw)<=1<<20 and decoder.eof and not decoder.unused_data and
         not decoder.unconsumed_tail,"ONE_COMPLETE_BOUNDED_PUBLIC_ZLIB_STREAM")
    need(decoder.flush()==b"","NO_UNCONSUMED_DECOMPRESSION_OUTPUT")
    p=unique(raw)
    need(set(p)=={"schema","execution_id","files","scientific_admission","transport_admission",
                 "control_review","template_sha256","control_freeze_sha256"} and
         p["schema"]=="hepta.ndu83-public90.cloud-payload.v1" and p["execution_id"]==RUN,"PAYLOAD_SCOPE")
    need(type(p["files"]) is list and len(p["files"])==25,"EXACT_25_PUBLIC_ORIGINALS")
    wanted={x["path"]:x for x in ORIGINAL_PINS}
    wanted["INDEPENDENT_SOURCE_REVIEW.json"]={"bytes":14628,"sha256":ORIGINAL_REVIEW_SHA}
    values={}
    for x in p["files"]:
        need(type(x) is dict and set(x)=={"path","data_base64"} and x["path"] in wanted
             and x["path"] not in values,"PUBLIC_MEMBER_SET")
        raw=base64.b64decode(x["data_base64"],validate=True)
        need(desc(raw)=={k:wanted[x["path"]][k] for k in ("bytes","sha256")},"PUBLIC_MEMBER_IDENTITY")
        values[x["path"]]=raw
    need(set(values)==set(wanted),"COMPLETE_PUBLIC_SOURCE_SET")
    documents={}
    for name in ("scientific_admission","transport_admission","control_review"):
        raw=base64.b64decode(p[name],validate=True);need(len(raw)<=65536,"BOUND_ADMISSION")
        documents[name]=(raw,unique(raw))
    ar,ad=documents["scientific_admission"]
    need(ad.get("schema")=="hepta.ndu-moment-control.root-admission.v1" and
         ad.get("execution_id")==INNER and ad.get("scientific_execution_admitted") is True and
         ad.get("production_adoption_admitted") is False and ad.get("normal_route")=="COLAB_PUBLIC_ML" and
         ad.get("provider_external_wall_s")==90 and
         ad.get("runtime_policy")=="CPYTHON_3_12_TO_3_14_STDLIB_EXACT_INTEGER" and
         ad.get("source_freeze_sha256")==ORIGINAL_FREEZE_SHA and
         ad.get("source_review_sha256")==ORIGINAL_REVIEW_SHA and ad.get("fixed_cases_sha256")==FIXTURES_SHA,
         "UNCHANGED_ORIGINAL_SCIENTIFIC_ADMISSION")
    cr,review=documents["control_review"]
    need(review.get("schema")=="hepta.ndu83-public90.source-review.v1" and review.get("review_pass") is True
         and review.get("cloud_entry_template_sha256")==p["template_sha256"]
         and review.get("control_source_freeze_sha256")==p["control_freeze_sha256"],"NEW_CONTROL_REVIEW")
    tr,admission=documents["transport_admission"]
    need(admission.get("schema")=="hepta.ndu83-public90.root-admission.v1" and
         admission.get("execution_id")==RUN and admission.get("account")=="tomas" and
         admission.get("normal_execution_admitted") is True and
         admission.get("production_adoption_admitted") is False and
         admission.get("automatic_retry") is False and admission.get("provider_wall_seconds")==90 and
         admission.get("resource_profile")=="public-ml-600s-work1g-art32m-v1" and
         admission.get("control_source_freeze_sha256")==p["control_freeze_sha256"] and
         admission.get("source_review_sha256")==desc(cr)["sha256"] and
         admission.get("scientific_admission_sha256")==desc(ar)["sha256"],"ROOT_NEW_NORMAL_ROUTE_ADMISSION")
    return p,values,documents
def snapshot():
    rows=[]
    for p in sorted(CASE.rglob("*"),key=lambda p:p.as_posix()):
        now_ok()
        st=p.lstat()
        need(not p.is_symlink(),"NO_RAW_SYMLINK")
        if stat.S_ISDIR(st.st_mode):continue
        need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"RAW_REGULAR_FILES_ONLY")
        b=read(p);rows.append({"path":p.relative_to(CASE).as_posix(),**desc(b)})
        need(len(rows)<=96,"RAW_MEMBER_COUNT")
    return rows
def preserve_raw(rows):
    # No omitted raw members, truncation, recomputed scientific records or success-ZIP-only custody.
    manifest=wire({"schema":"hepta.ndu83-public90.raw-custody-index.v1","execution_id":RUN,
         "all_case_files":rows,"raw_actual_directory":"finite_v2/actual_once",
         "all_present_actual_files_included":True,
         "original_missing_names":[n for n in ("INTENT.json","RUNTIME_OBSERVATION.json","RECORDS.jsonl",
             "RESULT.json","ARTIFACT_MANIFEST.json","TERMINAL.json","FAILURE.json") if not (RAW/n).exists()],
         "missing_originals_are_not_recreated":True,"includes_unchanged_original_science_zip_if_present":True,
         "zip_member_times_are_deterministic_metadata":True})
    # ZIP_STORED: pre-computable header overhead, no compression-dependent budget assumption.
    estimated=sum(x["bytes"]+76+2*len(x["path"].encode()) for x in rows)+len(manifest)+1024
    need(estimated<=ARCHIVE_CAP,"COMPLETE_RAW_CUSTODY_WOULD_EXCEED_PUBLIC31M")
    with ARCHIVE.open("xb") as f:
        with zipfile.ZipFile(f,"w",compression=zipfile.ZIP_STORED,allowZip64=False) as z:
            for x in rows:
                now_ok();b=read(CASE/x["path"]);need(desc(b)=={k:x[k] for k in ("bytes","sha256")},"RAW_CHANGED")
                info=zipfile.ZipInfo(x["path"],(1980,1,1,0,0,0))
                info.create_system=3;info.external_attr=(stat.S_IFREG|0o600)<<16
                z.writestr(info,b)
            zi=zipfile.ZipInfo("RAW_CUSTODY_INDEX.json",(1980,1,1,0,0,0))
            zi.create_system=3;zi.external_attr=(stat.S_IFREG|0o600)<<16;z.writestr(zi,manifest)
        f.flush();os.fsync(f.fileno())
    need(ARCHIVE.stat().st_size<=ARCHIVE_CAP,"PUBLIC_ARCHIVE31M_CAP")
    with zipfile.ZipFile(ARCHIVE) as z:
        need(len(z.infolist())==len(rows)+1 and z.testzip() is None,"COMPLETE_RAW_ZIP_CRC")
        for x in rows:
            now_ok();need(desc(z.read(x["path"]))=={k:x[k] for k in ("bytes","sha256")},"RAW_ZIP_IDENTITY")
        need(z.read("RAW_CUSTODY_INDEX.json")==manifest,"RAW_INDEX_IDENTITY")
    need(snapshot()==rows,"FINAL_RAW_STAT_AND_BYTES")
    syncdir(ARCHIVE.parent)
    return desc(read(ARCHIVE,ARCHIVE_CAP))
def main():
    owned=False;proc=None;streams=[];error=None;child={};documents=None;case_bytes=None
    archive_identity=None;source_postcheck=False;raw_rows=None
    try:
        need(sys.platform=="linux" and sys.byteorder=="little" and
             sys.implementation.name=="cpython" and (3,12)<=sys.version_info[:2]<=(3,14),
             "PORTABLE_STDLIB_RUNTIME")
        p,case_bytes,documents=payload()
        need(not CASE.exists() and not CASE.is_symlink() and not ARCHIVE.exists() and not SUMMARY.exists(),
             "NEW_CLOUD_NAMESPACE_NO_REPLAY")
        CASE.mkdir(mode=0o700);owned=True;FINITE.mkdir(mode=0o700)
        for name,b in case_bytes.items():
            rel=Path(name);need(not rel.is_absolute() and ".." not in rel.parts,"RELATIVE_FROZEN_SOURCE")
            target=FINITE/rel;target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            write_new(target,b);COUNTS["original_file_writes"]+=1
        for name,(raw,_) in documents.items():
            target=(FINITE/"ROOT_ADMISSION.json") if name=="scientific_admission" else CASE/(name+".json")
            write_new(target,raw)
        write_new(CASE/"WRAPPER_RUNTIME.json",wire({"execution_id":RUN,"version":sys.version,
             "nominal_executable":sys.executable,"resolved_executable":str(Path(sys.executable).resolve()),
             "prefix":sys.prefix,"base_prefix":sys.base_prefix,"platform":sys.platform,
             "public_artifact_cap_bytes":ARTIFACT_CAP,"public_work_file_cap_bytes":1<<30,
             "cloud_physical_memory_limit_claimed":False,"wrapper_RLIMIT_AS":list(resource.getrlimit(resource.RLIMIT_AS)),
             "wrapper_RLIMIT_CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
             "original_math_success_wall":60,"original_math_alarm_trigger":65,
             "external_provider_wall":90,"independent_83_child_executions_planned":1}))
        need(time.monotonic()<START+8,"PREPARE_BEFORE_RESERVED_CHILD_WINDOW")
        for suffix in ("stdout","stderr"):
            fd=os.open(CASE/("child."+suffix),os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            streams.append(os.fdopen(fd,"wb",buffering=0))
        admission_sha=desc(documents["scientific_admission"][0])["sha256"]
        argv=[sys.executable,"-I","-B",str(FINITE/"source/run_once.py"),admission_sha]
        child.update({"argv":argv,"attempted":True,"reaped":False,"automatic_retry":False})
        write_new(CASE/"CHILD_INTENT.json",wire(child))
        COUNTS["target_popen_attempted"]+=1
        signals={signal.SIGALRM,signal.SIGTERM,signal.SIGXCPU}
        mask=signal.pthread_sigmask(signal.SIG_BLOCK,signals)
        try:
            need(not mask.intersection(signals),"DEADLINE_SIGNALS_ORIGINALLY_UNBLOCKED")
            def unmask():
                signal.pthread_sigmask(signal.SIG_SETMASK,mask)
            proc=subprocess.Popen(argv,cwd=str(FINITE),stdin=subprocess.DEVNULL,stdout=streams[0],
                 stderr=streams[1],start_new_session=True,close_fds=True,shell=False,preexec_fn=unmask)
            COUNTS["target_popen_created"]+=1
            child.update({"pid":proc.pid,"pgid":proc.pid,"popen_created":True,
                          "spawn_monotonic":time.monotonic(),"spawn_mask_window_closed":True})
        finally:signal.pthread_sigmask(signal.SIG_SETMASK,mask)
        write_new(CASE/"CHILD_STARTED.json",wire(child))
        end=min(child["spawn_monotonic"]+67,START+75)
        signal.setitimer(signal.ITIMER_REAL,max(.001,end-time.monotonic()))
        while True:
            need(time.monotonic()<end,"ORIGINAL_CHILD_EXTERNAL_CUTOFF")
            need(all(os.fstat(s.fileno()).st_size<=LOG_CAP for s in streams),"CHILD_LOG_LIMIT")
            obs=os.waitid(os.P_PID,proc.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)
            if obs is not None:
                at=time.monotonic();need(at<end,"FIRST_TERMINAL_BEFORE_CHILD_DEADLINE")
                COUNTS["target_terminal_observed"]+=1
                child.update({"first_terminal_monotonic":at,"terminal_observed":True,
                              "terminal_code":obs.si_code,"terminal_status":obs.si_status})
                break
            time.sleep(.02)
    except BaseException as exc:
        error={"type":type(exc).__name__,"message":str(exc)[:2048],
               "traceback":traceback.format_exc()[-12000:]}
    finally:
        signal.setitimer(signal.ITIMER_REAL,max(.001,HARD-time.monotonic()))
        if proc is not None:
            signals={signal.SIGALRM,signal.SIGTERM,signal.SIGXCPU}
            mask=signal.pthread_sigmask(signal.SIG_BLOCK,signals)
            cleanup_end=min(HARD,time.monotonic()+2)
            try:
                COUNTS["owned_group_cleanup_attempts"]+=1
                try:os.killpg(proc.pid,signal.SIGKILL);child["killpg_sent"]=True
                except ProcessLookupError:child["group_already_absent"]=True
                while time.monotonic()<cleanup_end:
                    obs=os.waitid(os.P_PID,proc.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)
                    if obs is not None:
                        pid,status,usage=os.wait4(proc.pid,os.WNOHANG)
                        need(pid==proc.pid,"SAME_CHILD_REAP")
                        proc.returncode=os.waitstatus_to_exitcode(status)
                        COUNTS["target_reaped"]+=1
                        child.update({"reaped":True,"exit_code":proc.returncode,
                             "CPU_user_system_s":usage.ru_utime+usage.ru_stime,"maxrss_KiB":usage.ru_maxrss})
                        break
                    time.sleep(.01)
                need(child.get("reaped") is True,"OWNED_CHILD_NOT_REAPED")
            except BaseException as exc:
                if error is None:error={"type":type(exc).__name__,"message":str(exc)[:2048]}
            finally:
                try:signal.pthread_sigmask(signal.SIG_SETMASK,mask)
                except BaseException as exc:
                    if error is None:error={"type":type(exc).__name__,"message":str(exc)[:2048]}
        elif COUNTS["target_popen_attempted"]:
            child["popen_attempt_without_retained_handle_historical_effect_unknown"]=True
        for stream in streams:
            try:
                need(os.fstat(stream.fileno()).st_size<=LOG_CAP,"FINAL_CHILD_LOG_CAP")
                stream.flush();os.fsync(stream.fileno())
            except BaseException as exc:
                if error is None:error={"type":type(exc).__name__,"message":str(exc)[:2048]}
            finally:stream.close()
        if owned:
            try:
                write_new(CASE/"CHILD_EXTERNAL_TERMINAL.json",wire({"execution_id":RUN,"child":child,
                    "error":error,"counts":COUNTS,"elapsed_before_fsync":time.monotonic()-START,
                    "provider_terminal_separate":True,"native_target_calls":0,"automatic_retry":False}))
                if case_bytes is not None:
                    source_postcheck=all(read(FINITE/k)==b for k,b in case_bytes.items())
                    need(source_postcheck,"ORIGINAL_SOURCE_POSTCHECK")
                raw_rows=snapshot()
                archive_identity=preserve_raw(raw_rows)
            except BaseException as exc:
                if error is None:error={"type":type(exc).__name__,"message":str(exc)[:2048]}
    accepted=False
    try:
        now_ok()
        if error is None and child.get("reaped") is True and child.get("exit_code")==0:
            result=unique(read(RAW/"RESULT.json"))
            packing=unique(read(FINITE/"PACKING_TERMINAL.json"))
            accepted=(result.get("status")=="COMPLETED_FIXED_SYNTHETIC_COMPONENT" and
                result.get("counts",{}).get("cases_completed")==83 and
                result.get("counts",{}).get("records_completed")==1180 and
                packing.get("zip_raw_member_and_CRC_pass") is True and source_postcheck and
                archive_identity is not None)
            need(accepted,"ORIGINAL_COMPLETION_FIELDS")
    except BaseException as exc:
        if error is None:error={"type":type(exc).__name__,"message":str(exc)[:2048]}
        accepted=False
    summary={"schema":"hepta.ndu83-public90.transport-summary.v1","execution_id":RUN,
        "status":"completed_pending_independent_actual_review" if accepted else "failed_or_incomplete_custody",
        "planned_process_exit_code":0 if accepted else 1,"error":error,"child":child,"counts":COUNTS,
        "raw_archive":archive_identity,"complete_raw_custody_pass":archive_identity is not None,
        "original_raw_directory":"NDU83_CASE/finite_v2/actual_once",
        "raw_member_count":len(raw_rows) if raw_rows is not None else None,
        "source_postcheck":source_postcheck,"provider_artifact_max_bytes":ARTIFACT_CAP,
        "raw_parent_kill_before_custody_is_not_claimed_collected":True,
        "no_original_missing_file_reconstruction":True,"no_scientific_retry":True,
        "model_forward_RNG_SDK_native_calls":0,"production_adoption_admitted":False,
        "external_provider_exit_and_release_still_required":True,
        "elapsed_before_summary_fsync":time.monotonic()-START}
    try:
        raw=wire(summary);need(len(raw)<=SUMMARY_CAP,"SUMMARY_CAP")
        need((ARCHIVE.stat().st_size if ARCHIVE.exists() else 0)+len(raw)<=ARTIFACT_CAP,"COMBINED_PUBLIC32M_CAP")
        write_new(SUMMARY,raw,SUMMARY_CAP);now_ok()
        print(json.dumps({"status":summary["status"],"summary":desc(raw),"raw_archive":archive_identity,
                          "elapsed_after_fsync":time.monotonic()-START}),flush=True)
        now_ok()
    except BaseException:
        return 1
    return 0 if accepted else 1
if __name__=="__main__":
    raise SystemExit(main())
