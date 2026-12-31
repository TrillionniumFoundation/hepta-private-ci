"""One bounded new finite qualification. Model/library/network paths are forbidden."""
import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import traceback
from types import SimpleNamespace

PROFILE={"cpu_soft_seconds":40,"cpu_hard_seconds":45,"wall_seconds":60,
         "address_space_bytes":805306368,"file_bytes":8388608,"affinity_count":1,"nice_at_least":15,
         "nofile":128,"core_bytes":0}
PACKAGES=("torch","transformers","tokenizers","safetensors")


def require(value,code):
    if not value:raise ValueError(code)


def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def pairs(items):
        out={}
        for key,value in items:
            require(key not in out,"QUAL_DUPLICATE_JSON_KEY")
            out[key]=value
        return out
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _:require(False,"QUAL_NONFINITE_JSON"))


def lower(kind,soft,hard):
    a,b=resource.getrlimit(kind)
    cap=lambda old,new:new if old==resource.RLIM_INFINITY else min(old,new)
    hard=cap(b,hard);resource.setrlimit(kind,(min(cap(a,soft),hard),hard))
    return list(resource.getrlimit(kind))


def source_check(freeze,result,stage):
    observed={}
    counts=result["input_reads"].setdefault(stage,{"attempted":0,"returned":0,"bytes_returned":0})
    for path,pin in freeze["files"].items():
        p=Path(path);counts["attempted"]+=1
        require(p.is_absolute() and p.is_file() and not p.is_symlink() and p.stat().st_size==pin["bytes"],
                "QUAL_INPUT_FILE")
        with p.open("rb") as stream:raw=stream.read(262145)
        counts["returned"]+=1;counts["bytes_returned"]+=len(raw)
        observed[path]=identity(raw)
        require(observed[path]==pin and len(raw)<=262144,"QUAL_INPUT_IDENTITY")
    return observed


def main(args):
    started,cpu=time.monotonic(),time.process_time()
    out=Path(args.out);out.mkdir(mode=0o700,parents=True,exist_ok=False)
    result={"schema":"pft.kl-finite-qualification.v1","status":"entered","passed":False,"input_reads":{},
        "errors":[],"cli_children":[],"events":{"attempted":0,"completed":0,"bytes_written":0},
        "source_before":None,"source_after":None,"controls":None,
        "forbidden":{"model_package_imports":0,"network_events":0,"unexpected_processes":0,
                     "checkpoint_opens":0,"nonfixture_npz_opens":0},
        "allowed_cli_popen_events":0}
    freeze=None;request=None;guards_installed=False;allowed_cli=[None]
    try:
        os.umask(0o077)
        actual={"CPU":lower(resource.RLIMIT_CPU,40,45),"AS":lower(resource.RLIMIT_AS,805306368,805306368),
            "FSIZE":lower(resource.RLIMIT_FSIZE,8388608,8388608),"CORE":lower(resource.RLIMIT_CORE,0,0),
            "NOFILE":lower(resource.RLIMIT_NOFILE,128,128)}
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        if os.nice(0)<15:os.nice(15-os.nice(0))
        result["actual_limits"]={"rlimits":actual,"affinity":sorted(os.sched_getaffinity(0)),"nice":os.nice(0)}
        require(len(result["actual_limits"]["affinity"])==1 and os.nice(0)>=15,"QUAL_ACTUAL_PROFILE")
        raw=Path(args.request).read_bytes()
        require(len(raw)<=65536 and identity(raw)["sha256"]==args.request_sha256,"QUAL_REQUEST_IDENTITY")
        request=parse(raw)
        require(request["schema"]=="pft.kl-finite-qualification-request.v1" and request["profile"]==PROFILE,
                "QUAL_REQUEST_SCHEMA_OR_PROFILE")
        raw=Path(args.freeze).read_bytes()
        require(len(raw)<=65536 and identity(raw)["sha256"]==args.freeze_sha256,"QUAL_FREEZE_IDENTITY")
        freeze=parse(raw)
        require(freeze["schema"]=="pft.kl-finite-qualification-freeze.v1","QUAL_FREEZE_SCHEMA")
        result["source_before"]=source_check(freeze,result,"before")
        source,qualification=Path(request["source_root"]),Path(request["qualification_root"])
        require(str(Path(__file__).resolve())==str(qualification/"run_qualification.py"),"QUAL_EXECUTING_DRIVER")
        require(platform.python_version()==request["local_environment"]["python"] and
                sys.executable==request["local_environment"]["executable"] and
                importlib.metadata.version("numpy")==request["local_environment"]["numpy"],"QUAL_LOCAL_ENVIRONMENT")
        result["local_environment_before"]={"python":platform.python_version(),"executable":sys.executable,
                                           "numpy":importlib.metadata.version("numpy"),"machine":platform.machine()}
        sys.dont_write_bytecode=True
        work=out/"fixtures";work.mkdir()
        def audit(event,values):
            if event=="import" and values and isinstance(values[0],str) and values[0].split(".")[0] in PACKAGES:
                result["forbidden"]["model_package_imports"]+=1
                raise RuntimeError("QUAL_MODEL_PACKAGE_FORBIDDEN")
            if event in ("socket.__new__","socket.connect","socket.connect_ex","socket.getaddrinfo","socket.bind"):
                result["forbidden"]["network_events"]+=1
                raise RuntimeError("QUAL_NETWORK_FORBIDDEN")
            if event=="subprocess.Popen":
                command=values[1] if len(values)>1 else None
                if type(command) in (list,tuple) and list(command)==allowed_cli[0]:
                    result["allowed_cli_popen_events"]+=1
                    require(result["allowed_cli_popen_events"]<=1,"QUAL_ONLY_ONE_CLI")
                else:
                    result["forbidden"]["unexpected_processes"]+=1
                    raise RuntimeError("QUAL_PROCESS_FORBIDDEN")
            if event in ("os.system","os.posix_spawn","os.posix_spawnp") or event.startswith("os.exec"):
                result["forbidden"]["unexpected_processes"]+=1
                raise RuntimeError("QUAL_PROCESS_FORBIDDEN")
            if event=="open" and values and isinstance(values[0],(str,bytes)):
                p=Path(os.fsdecode(values[0]))
                if p.suffix.lower() in (".safetensors",".pt",".pth"):
                    result["forbidden"]["checkpoint_opens"]+=1
                    raise RuntimeError("QUAL_CHECKPOINT_FORBIDDEN")
                if p.suffix.lower()==".npz" and not p.resolve().is_relative_to(work):
                    result["forbidden"]["nonfixture_npz_opens"]+=1
                    raise RuntimeError("QUAL_ORIGINAL_NPZ_FORBIDDEN")
        sys.addaudithook(audit);guards_installed=True
        sys.path.insert(0,str(qualification))
        import qual_common
        import test_kl_controls
        require(Path(qual_common.__file__).resolve()==qualification/"qual_common.py" and
                Path(test_kl_controls.__file__).resolve()==qualification/"test_kl_controls.py","QUAL_TEST_MODULE_PATHS")
        require(test_kl_controls.CASE_IDS==request["case_ids"],"QUAL_CASE_ROSTER")
        spec=importlib.util.spec_from_file_location("pft_kl_qual_cleanup",source/"wire_process_cleanup_v2.py")
        helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
        def event(value):
            raw=(json.dumps(value,sort_keys=True,allow_nan=False,separators=(",",":"))+"\n").encode()
            e=result["events"];e["attempted"]+=1
            require(len(raw)<=65536 and e["bytes_written"]+len(raw)<=1048576,"QUAL_EVENT_CAP")
            with (out/"QUAL_EVENTS.jsonl").open("ab") as stream:
                n=stream.write(raw);e["bytes_written"]+=n
                require(n==len(raw),"QUAL_EVENT_SHORT_WRITE");stream.flush()
            e["completed"]+=1
        def run_cli(template,cwd):
            cwd.mkdir(mode=0o700,parents=True,exist_ok=False)
            command=[sys.executable,"-I","-B",str(template)]
            rec={"kind":"synthetic_invalid_source_cli","process_start_attempted":0,"process_started":0,
                 "child_terminal_received":False,"child_exit_code":None,"timed_out":False,"errors":[],
                 "launch_outcome_unknown":False,"model_or_science_request":False}
            result["cli_children"].append(rec)
            process=None;before=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.monotonic()
            allowed_cli[0]=command
            try:
                with (cwd/"STDOUT.txt").open("xb") as stdout,(cwd/"STDERR.txt").open("xb") as stderr:
                    rec["process_start_attempted"]+=1
                    process=subprocess.Popen(command,cwd=cwd,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
                        start_new_session=True,env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1",
                        "OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1"})
                    rec["process_started"]+=1
                    deadline=start+5
                    while True:
                        waited=os.wait4(process.pid,os.WNOHANG)
                        now=time.monotonic()
                        if helper.observe_terminal(process,rec,waited,"normal_poll"):
                            rec["timed_out"]=now>deadline
                            break
                        if now>=deadline:
                            rec["timed_out"]=True
                            break
                        time.sleep(min(.02,deadline-now))
            except BaseException as error:
                rec["errors"].append({"type":type(error).__name__,"message":str(error)})
                if process is None and rec["process_start_attempted"]:
                    rec["launch_outcome_unknown"]=True
            finally:
                allowed_cli[0]=None
                try:helper.cleanup_child(process,rec)
                except BaseException as error:
                    rec["errors"].append({"stage":"cleanup","type":type(error).__name__,"message":str(error)})
                after=resource.getrusage(resource.RUSAGE_CHILDREN)
                helper.finalize_cost(process,rec,before,after,time.monotonic()-start)
                if rec["launch_outcome_unknown"]:
                    rec.update(complete_child_cost_available=False,whole_child_tree_cpu_seconds=None,
                               waited_process_peak_rss_kib=None,partial_child_work_may_be_unknown=True,
                               terminal_unknown=True)
            return rec

        ctx=SimpleNamespace(source=source,actual=Path(request["actual_source"]),template=Path(request["template_source"]),
                            work=work,event=event,run_cli=run_cli)
        event({"event":"qualification_entered","groups":8,"cases":len(test_kl_controls.CASE_IDS)})
        result["controls"]=test_kl_controls.run_tests(ctx)
        require(result["controls"]["passed"],"QUAL_CONTROL_FAILURE")
        require(result["allowed_cli_popen_events"]==1 and len(result["cli_children"])==1,"QUAL_CLI_EXACTLY_ONCE")
        rec=result["cli_children"][0]
        require(rec["child_terminal_received"] and rec["child_exit_code"]==1 and not rec["timed_out"]
                and not rec["errors"] and rec["cleanup_completed"] and not rec["cleanup_errors"],"QUAL_CLI_TERMINAL")
        require(not any(result["forbidden"].values()),"QUAL_FORBIDDEN_ACTIVITY_OBSERVED")
        result["passed"]=True
    except BaseException as error:
        raw="".join(traceback.format_exception(type(error),error,error.__traceback__))
        result["errors"].append({"type":type(error).__name__,"message":str(error),
                                "traceback_prefix":raw[:32768],"traceback_truncated":len(raw)>32768})
    finally:
        if freeze is not None:
            try:
                result["source_after"]=source_check(freeze,result,"after")
                require(result["source_before"]==result["source_after"],"QUAL_SOURCE_CHANGED")
            except BaseException as error:
                result["passed"]=False
                result["errors"].append({"stage":"source_after","type":type(error).__name__,"message":str(error)})
        try:
            result["local_environment_after"]={"python":platform.python_version(),"executable":sys.executable,
                                               "numpy":importlib.metadata.version("numpy"),"machine":platform.machine()}
            if "local_environment_before" in result:
                require(result["local_environment_before"]==result["local_environment_after"],"QUAL_ENVIRONMENT_CHANGED")
        except BaseException as error:
            result["passed"]=False
            result["errors"].append({"stage":"environment_after","type":type(error).__name__,"message":str(error)})
        result["guards_installed"]=guards_installed
        result["passed"]=bool(result["passed"] and not result["errors"])
        result["status"]="completed_passed" if result["passed"] else "completed_failed"
        self_use=resource.getrusage(resource.RUSAGE_SELF)
        children=resource.getrusage(resource.RUSAGE_CHILDREN)
        result["costs"]={"self_wall_seconds":time.monotonic()-started,"self_cpu_seconds":time.process_time()-cpu,
            "self_peak_rss_kib":self_use.ru_maxrss,"reaped_children_cpu_user_seconds":children.ru_utime,
            "reaped_children_cpu_system_seconds":children.ru_stime,"reaped_children_max_rss_kib":children.ru_maxrss,
            "scope":"driver main entry to before receipt serialization; outer wait4 measures complete child process/tree; do not sum duplicate subsets"}
        result["scope"]={"scientific_execution":False,"old_suite_runs":0,"model_instances":0,"forwards":0,
                         "original_npz_decodes":0,"official_colab_environment_qualified":False}
        try:
            raw=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
            require(len(raw)<=1048576,"QUAL_RESULT_CAP")
            with (out/"CONTROLS.private.json").open("xb") as stream:
                require(stream.write(raw)==len(raw),"QUAL_RESULT_SHORT_WRITE");stream.flush()
            print(json.dumps({"status":result["status"],"passed":result["passed"],"result":identity(raw)},sort_keys=True))
        except BaseException as error:
            print(json.dumps({"status":"result_write_failed","type":type(error).__name__,"message":str(error)},sort_keys=True),
                  file=sys.stderr)
            result["passed"]=False
    return 0 if result["passed"] else 1


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("request","request-sha256","freeze","freeze-sha256","out"):p.add_argument("--"+name,required=True)
    raise SystemExit(main(p.parse_args()))

