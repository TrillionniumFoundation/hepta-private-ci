"""Fresh single-use metadata or saved-field verification worker; only Root dispatches."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import types

RUN="wsp-bd719729-primary12-hcsn-saved-fields-verifier-v1"
MODULES=("arithmetic","saved_custody","domain_reader","verify_saved_fields")

def hard_exit(signum,frame): os._exit(124 if signum==signal.SIGALRM else (143 if signum==signal.SIGTERM else 152))

def bootstrap_read(path,cap):
    p=Path(path)
    if not p.is_absolute() or str(p.resolve(strict=True))!=str(p):raise ValueError("BOOTSTRAP_PATH")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        st=os.fstat(fd)
        if not 0<=st.st_size<=cap:raise ValueError("BOOTSTRAP_CAP")
        out=b""
        while True:
            b=os.read(fd,min(65536,cap+1-len(out)))
            if not b:break
            out+=b
            if len(out)>cap:raise ValueError("BOOTSTRAP_GROWTH")
        if len(out)!=st.st_size:raise ValueError("BOOTSTRAP_LENGTH")
        return out
    finally:os.close(fd)

def bootstrap_shared(root,freeze_sha):
    raw=bootstrap_read(root/"SOURCE_FREEZE.json",256<<10)
    if hashlib.sha256(raw).hexdigest()!=freeze_sha:raise ValueError("BOOTSTRAP_FREEZE")
    freeze=json.loads(raw)
    items={x["path"]:x for x in freeze["files"]}
    for name in ("source/shared.py","source/worker_once.py"):
        b=bootstrap_read(root/name,256<<10);d=items[name]
        if len(b)!=d["bytes"] or hashlib.sha256(b).hexdigest()!=d["sha256"]:
            raise ValueError("BOOTSTRAP_SOURCE")
    b=bootstrap_read(root/"source/shared.py",256<<10)
    module=types.ModuleType("shared");module.__file__=str(root/"source/shared.py")
    sys.modules["shared"]=module;exec(compile(b,module.__file__,"exec"),module.__dict__)
    return module

def load_task_module(name,raw,path,counters):
    if name in sys.modules:raise ValueError("TASK_MODULE_NAME_ALREADY_LOADED")
    counters["task_module_exec_attempted"]+=1
    module=types.ModuleType(name);module.__file__=str(path)
    sys.modules[name]=module
    exec(compile(raw,str(path),"exec"),module.__dict__)
    counters["task_module_exec_completed"]+=1
    return module

def set_resources(spawned):
    signal.signal(signal.SIGALRM,hard_exit);signal.signal(signal.SIGXCPU,hard_exit)
    signal.signal(signal.SIGTERM,hard_exit)
    resource.setrlimit(resource.RLIMIT_CPU,(39,40))
    resource.setrlimit(resource.RLIMIT_AS,(384<<20,384<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(2<<20,2<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    allowed=os.sched_getaffinity(0)
    if len(allowed)!=1:raise ValueError("EXACTLY_ONE_INHERITED_CPU")
    delay=52-(time.monotonic()-spawned)
    if delay<=0:os._exit(124)
    signal.setitimer(signal.ITIMER_REAL,delay)
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM})

def arguments():
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=("metadata","science"),required=True)
    p.add_argument("--root",required=True);p.add_argument("--freeze-sha256",required=True)
    p.add_argument("--config",required=True);p.add_argument("--config-sha256",required=True)
    p.add_argument("--spawned-monotonic",required=True,type=float)
    p.add_argument("--admission");p.add_argument("--admission-sha256")
    return p.parse_args()

def main():
    args=arguments();spawned=args.spawned_monotonic
    set_resources(spawned)
    root=Path(args.root).resolve(strict=True);S=bootstrap_shared(root,args.freeze_sha256)
    def due():
        if time.monotonic()-spawned>=50:raise TimeoutError("WORK_50_SECONDS_EXHAUSTED")
    def finish_due():
        if time.monotonic()-spawned>=52:raise TimeoutError("FINALIZATION_WINDOW_EXHAUSTED")
    reads=S.Reads(due)
    out=root/("metadata_once" if args.mode=="metadata" else "actual_once")
    out.mkdir(mode=0o700);S.fsync_dir(root)
    journal=None;a=None;status=1;failure=None;result=None;artifacts=[]
    before_runtime=None;source_paths=[];runtime_capture_attempted=False;runtime_capture_completed=False
    calls={"shared_control_exec_completed":1,"task_module_exec_attempted":0,"task_module_exec_completed":0}
    def save(name,raw):
        due();d=S.write_new(out,name,raw);artifacts.append(d);return d
    def capture_after_runtime():
        nonlocal runtime_capture_attempted,runtime_capture_completed
        S.need(not runtime_capture_attempted,"NO_RUNTIME_CAPTURE_RETRY")
        runtime_capture_attempted=True
        previous_due=reads.due;reads.due=finish_due
        try:
            finish_due()
            observed=S.runtime_observation(reads,source_paths)
            S.write_new(out,"RUNTIME_AFTER.private.json",S.json_bytes(observed))
            delta=S.runtime_difference(before_runtime,observed)
            S.write_new(out,"RUNTIME_DIFF.private.json",S.json_bytes(delta))
            runtime_capture_completed=True
            return observed
        except BaseException as capture_error:
            try:
                finish_due()
                S.write_new(out,"RUNTIME_AFTER_CAPTURE_FAILURE.json",S.json_bytes({
                    "schema":"hepta.primary12-hcsn.saved-fields-verifier.runtime-capture-failure.v1",
                    "execution_id":RUN,"exception_type":type(capture_error).__name__,
                    "message":str(capture_error)[:1000],"partial_prefix_retained":True,
                    "automatic_retry":False}))
            except BaseException:pass
            raise
        finally:reads.due=previous_due
    S.write_new(out,"INTENT.json",S.json_bytes({"schema":"hepta.primary12-hcsn.saved-fields-verifier.intent.v1",
        "execution_id":RUN,"mode":args.mode,"freeze_sha256":args.freeze_sha256,
        "config_sha256":args.config_sha256,"PID":os.getpid(),"spawned_monotonic":spawned,
        "automatic_retry":False,"actual_outside_exit_required":True}))
    try:
        preload=S.preload_runtime(reads)
        sources,freeze_d=S.source_bundle(root,args.freeze_sha256,reads)
        config_raw=reads.read(Path(args.config),256<<10)
        S.need(S.sha(config_raw)==args.config_sha256,"EXACT_CONFIG")
        inputs,input_observation=S.input_bundle(config_raw,sources["INPUT_REQUIREMENTS.json"],reads)
        source_paths=[root/name for name in sources if name.endswith(".py")]
        before_runtime=S.runtime_observation(reads,source_paths)
        save("BINDINGS_BEFORE.json",S.json_bytes({"source_freeze":freeze_d,
             "input_config":S.descriptor(config_raw),"inputs":input_observation,
             "runtime":before_runtime,"runtime_preload":preload}))
        if args.mode=="metadata":
            S.need(args.admission is None and args.admission_sha256 is None,"METADATA_NO_SCIENCE_ADMISSION")
            result={"schema":"hepta.primary12-hcsn.saved-fields-verifier.metadata-result.v1","execution_id":RUN,
                "metadata_pass":True,"source_freeze":freeze_d,"input_config":S.descriptor(config_raw),
                "inputs":input_observation,"runtime":before_runtime,"runtime_preload":preload,
                "scientific_modules_imported":0,"shared_control_exec_completed":1,
                "target_arithmetic_calls":0,"scientific_execution_admitted":False}
        else:
            S.need(args.admission is not None and args.admission_sha256 is not None,"ROOT_ADMISSION_REQUIRED")
            admission_raw=reads.read(Path(args.admission),256<<10)
            S.need(S.sha(admission_raw)==args.admission_sha256,"ROOT_ADMISSION_SHA")
            admission=S.parse_json(admission_raw)
            S.need(admission.get("schema")=="hepta.primary12-hcsn.saved-fields-verifier.root-admission.v1" and
                 admission.get("execution_id")==RUN and admission.get("scientific_execution_admitted") is True and
                 admission.get("source_freeze_sha256")==args.freeze_sha256 and
                 admission.get("input_config_sha256")==args.config_sha256,"ROOT_ACTUAL_ADMISSION")
            S.need(admission.get("external_term_seconds")==55 and
                 type(admission.get("external_term_seconds")) is int and
                 admission.get("external_kill_grace_seconds")==1 and
                 type(admission.get("external_kill_grace_seconds")) is int and
                 admission.get("root_dispatcher_owns_external_supervision") is True,
                 "ROOT_BOUND_EXTERNAL_55_PLUS_1")
            review_raw=reads.read(Path(admission["source_review_path"]),256<<10,
                                  admission["source_review"])
            review=S.parse_json(review_raw)
            S.need(review.get("schema")=="hepta.primary12-hcsn.saved-fields-verifier.source-review.v1" and
                 review.get("review_pass") is True and review.get("source_freeze_sha256")==args.freeze_sha256 and
                 review.get("worker_source_sha256")==S.sha(sources["source/worker_once.py"]),"FINAL_SOURCE_REVIEW")
            meta_raw=reads.read(root/"metadata_once/METADATA_RESULT.json",2<<20,admission["metadata_result"])
            meta=S.parse_json(meta_raw)
            S.need(meta.get("metadata_pass") is True and meta.get("execution_id")==RUN and
                 meta.get("source_freeze")==freeze_d and meta.get("input_config")==S.descriptor(config_raw) and
                 meta.get("inputs")==input_observation and meta.get("runtime")==before_runtime and
                 meta.get("runtime_preload")==preload,
                 "ACTUAL_METADATA_EXACT_MATCH")
            external_raw=reads.read(root/"metadata_outer/OBSERVATION.json",256<<10,admission["metadata_external"])
            external=S.parse_json(external_raw)
            S.need(external.get("schema")=="hepta.primary12-hcsn.saved-fields-verifier.outer-observation.v1" and
                 external.get("execution_id")==RUN and external.get("mode")=="metadata" and
                 external.get("returncode")==0 and external.get("child_reaped") is True and
                 external.get("success_exit_observed_before_55s") is True and
                 external.get("final_log_caps_pass") is True,"REAL_METADATA_EXTERNAL_SUCCESS")
            save("ROOT_ADMISSION.private.json",admission_raw)
            save("SOURCE_REVIEW.json",review_raw)
            journal=S.Journal(out)
            modules={}
            for name in MODULES:
                due();modules[name]=load_task_module(name,sources["source/"+name+".py"],
                                                    root/"source"/(name+".py"),calls)
            a=modules["arithmetic"].Arithmetic(due)
            journal.emit("SAVED_FIELDS_VERIFY_INTENT",{"two_saved_fields":True,"domain_rows":379})
            result=modules["verify_saved_fields"].run(inputs,a,journal,save)
            journal.emit("SAVED_FIELDS_VERIFY_RETURN",{"status":result["status"],"counts":a.snapshot()})
            result["entry_counts"]=dict(calls);result["arithmetic"]=a.snapshot()
        after_sources,after_freeze=S.source_bundle(root,args.freeze_sha256,reads)
        S.need(after_sources==sources and after_freeze==freeze_d,"SOURCE_AFTER_UNCHANGED")
        after_config=reads.read(Path(args.config),256<<10)
        S.need(after_config==config_raw,"CONFIG_AFTER_UNCHANGED")
        _,after_inputs=S.input_bundle(after_config,sources["INPUT_REQUIREMENTS.json"],reads)
        S.need(after_inputs==input_observation,"INPUTS_AFTER_UNCHANGED")
        after_runtime=capture_after_runtime()
        S.need(after_runtime==before_runtime,"RUNTIME_AFTER_UNCHANGED")
        save("POSTCHECK.json",S.json_bytes({"source_unchanged":True,"inputs_unchanged":True,
             "runtime_unchanged":True,"read_files":reads.files,"read_bytes":reads.bytes,
             "full_OS_image_identity_claimed":False}))
        result["source_freeze"]=freeze_d;result["input_config"]=S.descriptor(config_raw)
        result["source_inputs_runtime_before_after_equal"]=True
        if journal is not None:result["journal"]=journal.state()
        save("METADATA_RESULT.json" if args.mode=="metadata" else "RESULT.private.json",S.json_bytes(result))
        status=0
    except BaseException as e:
        if before_runtime is not None and not runtime_capture_attempted:
            try:capture_after_runtime()
            except BaseException:pass
        failure={"schema":"hepta.primary12-hcsn.saved-fields-verifier.failure.v1","execution_id":RUN,
            "exception_type":type(e).__name__,"message":str(e)[:1000],"entry_counts":dict(calls),
            "arithmetic":a.snapshot() if a is not None else None,
            "journal":journal.state() if journal is not None else None,
            "earlier_internal_returns_do_not_override_failure":True,"automatic_retry":False,
            "runtime_after_capture_attempted":runtime_capture_attempted,
            "runtime_after_capture_completed":runtime_capture_completed}
        try:
            finish_due()
            if journal is not None:journal.emit("FAILURE",failure)
            S.write_new(out,"FAILURE.private.json",S.json_bytes(failure))
        except BaseException:pass
    finally:
        if journal is not None:
            try:journal.close()
            except BaseException:status=1
    try:
        finish_due()
        terminal={"schema":"hepta.primary12-hcsn.saved-fields-verifier.worker-terminal.v1","execution_id":RUN,
            "mode":args.mode,"intended_exit_code":status,"elapsed_before_final_files":time.monotonic()-spawned,
            "runtime_after_capture_attempted":runtime_capture_attempted,
            "runtime_after_capture_completed":runtime_capture_completed,
            "CPU_seconds_since_process_birth":time.process_time(),"entry_counts":dict(calls),
            "arithmetic":a.snapshot() if a is not None else None,
            "journal":journal.state() if journal is not None else None,"outside_exit_required":True,
            "stdlib_import_initialization_RNG_not_exhaustively_instrumented":True,
            "task_RNG_calls":0,"solver_model_consumer_calls":0}
        S.write_new(out,"WORKER_TERMINAL.json",S.json_bytes(terminal))
        inv=S.inventory(out)
        S.write_new(out,"EVIDENCE_MANIFEST.private.json",S.json_bytes({"schema":"hepta.primary12-hcsn.saved-fields-verifier.manifest.v1",
            "execution_id":RUN,"manifest_excludes_only_itself":True,**inv}))
        final=S.inventory(out);finish_due();S.fsync_dir(out)
        print(json.dumps({"execution_id":RUN,"mode":args.mode,"intended_exit_code":status,
              "elapsed_after_final_fsync":time.monotonic()-spawned,"files":final["file_count"],
              "bytes":final["total_bytes"],"outside_exit_required":True},sort_keys=True),flush=True)
    except BaseException as e:
        status=1
        print(json.dumps({"execution_id":RUN,"finalization_failed":type(e).__name__,
                          "intended_exit_code":1,"outside_exit_required":True}),file=sys.stderr,flush=True)
    return status

if __name__=="__main__":sys.exit(main())
