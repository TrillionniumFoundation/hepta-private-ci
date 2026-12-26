"""Bounded read-only continuation of a failed first run; no old scientific imports."""
import time
ENTERED=time.monotonic()
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from checked_io import write_all,write_bytes,write_json,report_error
from outer_support import checked_manifest,record


class Log:
    def __init__(self,root):
        self.root=root;root.mkdir(parents=True,exist_ok=False);self.sequence=0
        self.fd=os.open(root/"journal.jsonl",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    def event(self,phase,**fields):
        raw=(json.dumps({"sequence":self.sequence,"phase":phase,**fields},sort_keys=True,allow_nan=False)+"\n").encode()
        write_all(self.fd,raw);os.fsync(self.fd);self.sequence+=1
    def save(self,name,value):
        write_json(self.root/name,value)
    def close(self):
        os.fsync(self.fd);os.close(self.fd)


def limits():
    requested={"cpu":[85,90],"address_space":[2<<30,2<<30],"file_size":[4<<20,4<<20],
               "open_files":[64,64],"core":[0,0]}
    kinds={"cpu":resource.RLIMIT_CPU,"address_space":resource.RLIMIT_AS,"file_size":resource.RLIMIT_FSIZE,
           "open_files":resource.RLIMIT_NOFILE,"core":resource.RLIMIT_CORE}
    for name,kind in kinds.items():
        resource.setrlimit(kind,tuple(requested[name]))
    actual={name:list(resource.getrlimit(kind)) for name,kind in kinds.items()}
    affinity=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{affinity[0]})
    return requested,actual,sorted(os.sched_getaffinity(0))


def admit_logger(root, expected_manifest, admission, log):
    files=checked_manifest(root,"FILE_MANIFEST.json",expected_manifest)
    raw=(root/"FILE_MANIFEST.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected_manifest:
        raise ValueError("The logger manifest changed during admission")
    manifest=json.loads(raw);records={}
    for name in ("data/RESULT.json","PROCESS.json","ADMISSION.json"):
        raw=(root/name).read_bytes()
        if name not in files or {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}!=files[name]:
            raise ValueError("A required logger control is not bound by its manifest: "+name)
        records[name]=json.loads(raw)
    log.event("logger_qualification_records_before_assert",manifest=expected_manifest,records=records,
              manifest_finalization_errors=manifest.get("finalization_errors"))
    prior=records["data/RESULT.json"];process=records["PROCESS.json"];observed=records["ADMISSION.json"]
    if (manifest.get("finalization_errors")!=[] or process.get("status")!="PASSED"
            or process.get("role")!="logger" or process.get("error","missing") is not None
            or process.get("finalization_errors")!=[] or (root/"FAILURE.json").exists()):
        raise ValueError("The logger process or finalization did not complete successfully")
    if (prior.get("passed") is not True or prior.get("role")!="logger"
            or prior.get("source_manifest")!=admission["source_manifest"]
            or prior.get("source_commit")!=admission["source_commit"]):
        raise ValueError("Same-source successful logger-only qualification required")
    fields=("source_commit","source_manifest","python","implementation","executable","python_sha256",
            "requested_limits","actual_limits","four_thread_variables","numpy_or_model_imports")
    if observed.get("role")!="logger" or any(observed.get(k)!=admission[k] for k in fields):
        raise ValueError("The logger source, role, environment or actual limits differ")
    affinity=observed.get("affinity")
    if (not isinstance(affinity,list) or len(affinity)!=1 or type(affinity[0]) is not int or affinity[0]<0):
        raise ValueError("The logger did not bind exactly one actual CPU")
    # Root separately authorizes actual outer exit0 and the verified complete archive.
    # These inner records alone cannot establish the outer process exit status.
    log.event("logger_qualification_admitted",manifest=expected_manifest,
              outer_exit_and_archive_require_independent_root_authorization=True)


def finalize(archive,log):
    from retained_originals import Originals
    from retained_arrays import plain
    from recovery_records import anchor,cover,groups
    from recovery_training import family,menu
    from recovery_laws import recover
    import recovery_pins as p
    originals=Originals(archive.read_bytes(),log)
    fixed=anchor(originals);coverage=cover(originals,log);all_values=groups(originals)
    query=family(originals,fixed,all_values["query_training"],"query",log)
    static=family(originals,fixed,all_values["static_training"],"static",log)
    chosen,values,heads=menu(originals,fixed,all_values,query,static,log)
    log.save("COMPLETE_SELECTED_HEAD_WORDS.json",{"anchor_seal":p.ANCHOR_SEAL,"menu":chosen,"heads":plain(heads)})
    laws=recover(originals,fixed,values,log)
    counts=coverage["counts"]
    work=2*(counts["encoder"]+counts["fixed_controller"]+counts["channel_law"]
            +counts["qvi_step"]+2*counts["head"])
    log.event("saved_cost_before_assert",actual_abstract_enumeration_work=work,counts=counts)
    if work!=728:
        raise ValueError("The original complete forward charge differs")
    return {"passed":True,"role":"finalize","status":"RECOVERED_AFTER_ORIGINAL_FAILURE",
        "original_job_exit_code":1,"original_process":originals.process,
        "original_execution":originals.execution,"original_source_commit":p.COMMIT,
        "original_source_manifest":p.SCIENCE,"original_archive":p.ARCHIVE,
        "original_result_existed":False,"original_selection_sealed":False,
        "anchor_seal":p.ANCHOR_SEAL,"qualified_anchor":p.ANCHOR,
        "hard_reference_ce":p.HARD_REFERENCE,"coverage":coverage,"menu":chosen,"laws":laws,
        "query_history":query["history"],"static_history":static["history"],
        "query_accepted_updates":sum(r["accepted"] for r in query["history"]),
        "static_accepted_updates":sum(r["accepted"] for r in static["history"]),
        "query_ndu_iterations":sum(r["phase_name"]=="ndu_feasible" for r in query["history"]),
        "static_ndu_iterations":sum(r["phase_name"]=="ndu_feasible" for r in static["history"]),
        "actual_original_forward_abstract_work":work,"original_decoder_evaluations":99,
        "original_forward_tick_examples":128,"new_model_calls":0,"new_reverse_calls":0,
        "new_optimizer_updates":0,"new_joint_law_atom_rows":420,"confirmation517_reads":0,
        "original_scientific_wall_seconds":None,
        "scope":"Read-only recovery of two already exposed development contexts; no new generalization evidence."}


def main():
    p=argparse.ArgumentParser();p.add_argument("--role",choices=("logger","finalize"),required=True)
    p.add_argument("--source-commit",required=True);p.add_argument("--source-manifest",required=True)
    p.add_argument("--output",type=Path,required=True);p.add_argument("--original-archive",type=Path)
    p.add_argument("--logger-root",type=Path);p.add_argument("--logger-manifest")
    args=p.parse_args();root=args.output.resolve();root.mkdir(parents=True,exist_ok=False)
    log=None;success=False;error=None;final_errors=[]
    try:
        here=Path(__file__).resolve().parent
        checked_manifest(here,"SOURCE_MANIFEST.json",args.source_manifest)
        requested,actual,affinity=limits()
        admission={"source_commit":args.source_commit,"source_manifest":args.source_manifest,
            "role":args.role,"python":platform.python_version(),"implementation":platform.python_implementation(),
            "executable":str(Path(sys.executable).resolve()),"python_sha256":record(Path(sys.executable).resolve())["sha256"],
            "requested_limits":requested,"actual_limits":actual,"affinity":affinity,
            "four_thread_variables":{k:os.environ.get(k) for k in
              ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")},
            "numpy_or_model_imports":0}
        write_json(root/"ADMISSION.json",admission)
        if (admission["python"]!="3.14.4" or admission["implementation"]!="CPython"
                or admission["python_sha256"]!="52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
                or actual!=requested or len(affinity)!=1 or set(admission["four_thread_variables"].values())!={"1"}):
            raise ValueError("Fixed environment/limits")
        log=Log(root/"data");log.event("before_recovery",role=args.role,new_model_calls=0)
        if args.role=="logger":
            if any(x is not None for x in (args.original_archive,args.logger_root,args.logger_manifest)):
                raise ValueError("Logger-only qualification has no original-data input")
            from qualify_log_interface import qualify
            result=qualify(here,log)
        else:
            if any(x is None for x in (args.original_archive,args.logger_root,args.logger_manifest)):
                raise ValueError("Exact failed archive and logger qualification are required")
            admit_logger(args.logger_root,args.logger_manifest,admission,log)
            result=finalize(args.original_archive,log)
        result.update(source_manifest=args.source_manifest,source_commit=args.source_commit,
                      recovery_wall_seconds=time.monotonic()-ENTERED)
        log.save("RESULT.json",result);success=True
    except BaseException as exc:
        error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        try:write_json(root/"FAILURE.json",error)
        except BaseException as e:report_error(final_errors,"failure_record",e)
        try:write_all(2,(error["traceback"]+"\n").encode())
        except BaseException:pass
    finally:
        if log is not None:
            try:log.close()
            except BaseException as e:report_error(final_errors,"journal_close",e)
        try:write_json(root/"PROCESS.json",{"status":"PASSED" if success and not final_errors else "FAILED",
            "role":args.role,"error":error,"finalization_errors":list(final_errors),"wall_seconds":time.monotonic()-ENTERED})
        except BaseException as e:report_error(final_errors,"process_record",e)
        try:
            files={str(x.relative_to(root)):record(x) for x in sorted(root.rglob("*")) if x.is_file()}
            write_json(root/"FILE_MANIFEST.json",{"files":files,"finalization_errors":list(final_errors)})
        except BaseException as e:report_error(final_errors,"manifest_record",e)
    return 0 if success and not final_errors else 1


if __name__=="__main__":
    sys.exit(main())
