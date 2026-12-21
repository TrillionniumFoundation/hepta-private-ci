"""One durable scientific claim, one owned child, and complete/unknown cost accounting."""
import hashlib,json,os,signal,sys,time,traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from value_io import need,checked_file,canonical
from contract import KEY,THREAD_ENV,validate_protocol
from parent_control import launch
from terminal_contract import validate_terminals
from durability import sync_directory

def durable(path,value):
    raw=canonical(value)+b"\n"
    with Path(path).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    sync_directory(Path(path).parent)
    return {"path":str(path),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def prefix_state(root):
    path=root/"worker"/"EVENTS.jsonl";confirmed=None;intent=None;last=None;rows=0
    if path.exists():
        try:raw=path.read_bytes()
        except OSError as e:return {"read_error":repr(e),"partial_unconfirmed_calls_claimed_zero":False}
        for line in raw.splitlines():
            try:e=json.loads(line)
            except (ValueError,UnicodeDecodeError):break
            if type(e) is not dict:break
            rows+=1;last=e
            if e.get("kind") in ("ACTOR_BLOCK_BEGIN","ARGMAX_BEGIN","DP_BEGIN"):intent=e
            if e.get("kind") in ("ACTOR_AND_H_PREFIX_DURABLE","ARGMAX_COMPLETE","DP_COMPLETE"):confirmed=e
    return {"complete_event_lines":rows,"last_complete_event":last,"last_operation_intent":intent,
            "last_durable_operation_prefix":confirmed,"partial_unconfirmed_calls_claimed_zero":False}

def main():
    c0=time.process_time();w0=time.monotonic()
    if sys.flags.optimize!=0:raise ValueError("assertions must remain enabled")
    path=Path(sys.argv[1]).resolve();pin={"path":str(path),"bytes":int(sys.argv[2]),"sha256":sys.argv[3]}
    p=json.loads(checked_file(pin));validate_protocol(p)
    need(p["source_pins"]["run_once.py"]["path"]==str(Path(__file__).resolve()),"this pinned parent")
    checked_file(p["Python_binary"])
    for item in p["source_pins"].values():checked_file(item)
    for item in p["all_input_pins"]:checked_file(item)
    for item in p["numeric_dependency_pins"]:checked_file(item)
    root=Path(p["execution_root"])
    need(root.is_absolute() and not root.exists() and not root.is_symlink(),"unused unique execution directory")
    need(Path(p["scientific_output_root"])==root/"worker","fixed worker output")
    need(set(p["limits"]["CPU_affinity"])<=os.sched_getaffinity(0),"declared available CPU")
    space=os.statvfs(root.parent);free=space.f_bavail*space.f_frsize
    need(free>=p["limits"]["prelaunch_free_bytes"],"actual preclaim evidence space gate")
    def interrupted(signum,frame):raise InterruptedError("parent signal "+str(signum))
    for sig in (signal.SIGTERM,signal.SIGINT,signal.SIGHUP):signal.signal(sig,interrupted)
    root.mkdir(mode=0o700);sync_directory(root.parent);sync_directory(root)
    claim=durable(root/"CLAIM.json",{"scientific_key":KEY,"protocol":pin,"claim_unix_ns":time.time_ns(),
        "maximum_child_executions":1,"maximum_Actor_calls":76984,"maximum_DP_calls":354,
        "maximum_DP_state_updates":153968,"new_parameters_or_rounding":0,"automatic_retry":False,
        "scientific_calls_before_claim":0,"preclaim_free_bytes":free,
        "preclaim_minimum_free_bytes":p["limits"]["prelaunch_free_bytes"]})
    argv=[p["Python_binary"]["path"],"-B","-I",p["source_pins"]["entry.py"]["path"],str(path),str(pin["bytes"]),pin["sha256"]]
    env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","TZ":"UTC",**{k:"1" for k in THREAD_ENV}}
    terminal=None;errors=[];entry=None;worker=None;unchanged=False;records=[];admission=None
    try:
        durable(root/"PARENT_INTENT.json",{"claim":claim,"argv":argv,"environment":env,"limits":p["limits"],
            "working_directory":p["workspace_root"],"process_started_before_intent":False})
        terminal=launch(argv,env,p["workspace_root"],p["limits"],root/"stdout.log",root/"stderr.log")
    except BaseException as e:
        errors.append({"phase":"launch_control","error":repr(e),"traceback":traceback.format_exc()})
    finally:
        for sig in (signal.SIGTERM,signal.SIGINT,signal.SIGHUP):signal.signal(sig,signal.SIG_IGN)
    for name in ("ENTRY_RESULT.json","worker/RESULT.json"):
        q=root/name
        if q.exists():
            try:
                need(q.stat().st_size<=p["limits"]["file_bytes"],"bounded terminal read")
                v=json.loads(q.read_bytes());need(type(v) is dict,"terminal mapping required")
                if name=="ENTRY_RESULT.json":entry=v
                else:worker=v
            except BaseException as e:errors.append({"phase":"terminal_read","path":name,"error":repr(e)})
    try:
        checked_file(pin)
        for item in p["source_pins"].values():checked_file(item)
        for item in p["all_input_pins"]:checked_file(item)
        for item in p["numeric_dependency_pins"]:checked_file(item)
        unchanged=True
    except BaseException as e:errors.append({"phase":"postrun_input_binding","error":repr(e)})
    try:admission=validate_terminals(entry,worker,pin)
    except BaseException as e:
        admission={"passed":False,"errors":[repr(e)],"unknown_partial_work":True}
        errors.append({"phase":"terminal_schema","error":repr(e)})
    ok=bool(type(terminal) is dict and terminal["reaped"] is True
        and type(terminal["exit_code"]) is int and terminal["exit_code"]==0
        and terminal["timed_out"] is False and terminal["error"] is None
        and admission["passed"] is True and unchanged and not errors)
    for q in sorted(root.rglob("*")):
        try:
            need(not q.is_symlink(),"no output symlink")
            if q.is_file():
                need(q.stat().st_size<=p["limits"]["file_bytes"],"individual saved output cap")
                raw=q.read_bytes();records.append({"path":str(q.relative_to(root)),"bytes":len(raw),
                                                  "sha256":hashlib.sha256(raw).hexdigest()})
        except BaseException as e:ok=False;errors.append({"phase":"output_inventory","path":str(q),"error":repr(e)})
    result={"scientific_key":KEY,"protocol":pin,"claim":claim,"scientific_completed":ok,
        "status":"COMPLETE_N2_FIXED177_ACTUAL_VALUE_DIAGNOSTIC" if ok else "FAILED_OR_INCOMPLETE_DIAGNOSTIC",
        "terminal":terminal,"entry_result_present":entry is not None,"worker_result_present":worker is not None,
        "worker_counts":worker.get("counts") if worker else None,"durable_prefix":prefix_state(root),
        "terminal_admission":admission,"input_source_bytes_unchanged":unchanged,"errors":errors,
        "files_before_parent_result":records,"parent_CPU_seconds":time.process_time()-c0,
        "parent_wall_seconds":time.monotonic()-w0,"parent_receipt_own_persistence_cost_excluded":True,
        "work_accounting":"complete_result_and_durable_intents" if ok else "unknown_partial_bounded_by_durable_intents_and_protocol",
        "uncertain_work_upper_bounds":{"CPU_soft_seconds":45,"CPU_hard_seconds":46,"Actor_calls":76984,
            "DP_calls":354,"DP_state_updates":153968,"argmax_calls":177,"argmax_rows":76984},
        "parent_wall_threshold_is_entire_job_bound":False,"new_deployment_admission":False,
        "N2_exact_fullsafe_failure_retained":True,"automatic_retry":False,"provider_attestation":False}
    durable(root/"PARENT_RESULT.json",result)
    print(json.dumps({k:result[k] for k in ("status","scientific_completed","parent_CPU_seconds","parent_wall_seconds")}))
    print(json.dumps(terminal));return 0 if ok else 1
if __name__=="__main__":raise SystemExit(main())
