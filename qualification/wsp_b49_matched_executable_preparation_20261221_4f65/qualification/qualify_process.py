"""Frozen supervisor fault fixtures. Fake children do no numerical work."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
from unittest import mock

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"source"));sys.dont_write_bytecode=True
import matched_io as io
import run_once as supervisor


def main():
    frozen_path=ROOT/"qualification/PROCESS_PROTOCOL_FROZEN.json"
    raw=frozen_path.read_bytes();frozen=json.loads(raw)
    io.need(io.pin(Path(__file__).read_bytes())==frozen["test_source"],"frozen process-test source")
    for name,item in frozen["source_pins"].items():io.checked({"path":str(ROOT/"source"/name),**item})
    output=ROOT/"qualification/process_execution_v1";output.mkdir();io.sync_dir(output.parent)
    io.save(output/"CLAIM.json",{"key":frozen["key"],"protocol_sha256":io.pin(raw)["sha256"]})
    started=time.monotonic();cpu=time.process_time();checks=[];children=0;success=False
    def check(value,message):io.need(value,message);checks.append(message)
    def fixture(name,mode):
        nonlocal children
        folder=output/name;folder.mkdir()
        source="import json,sys,time\nfrom pathlib import Path\np=Path(sys.argv[-1])\n"
        if mode in ("timeout","receipt_error","launch_error"):source+="time.sleep(10)\n"
        else:
            result={"scientific_completed":mode!="partial","exit_code":0,
                    "counts":{"synthetic_started":1,"synthetic_completed":0 if mode=="mismatch" else 1}}
            source+="(p/'WORK_EVENTS.jsonl').write_text("+repr('{"event":"SYNTHETIC_INTENT","maximum":1}\n')+")\n"
            source+="(p/'RESULT.json').write_text("+repr(json.dumps(result))+")\n"
        worker=folder/"FAKE_WORKER.py";worker.write_text(source)
        protocol={"scientific_key":"functional-b49-control-"+name,"CPU_affinity":min(os.sched_getaffinity(0)),
                  "resources":{"direct":{"cpu_soft_seconds":2,"cpu_hard_seconds":3,
                        "wait_timeout_seconds":.05 if mode=="timeout" else 3,"memory_bytes":256<<20}},
                  "work_bounds":{"direct":{"synthetic_work_upper_bound":1,"real_scientific_calls":0}}}
        protocol_path=folder/"PROTOCOL.json";io.save(protocol_path,protocol)
        protocol_sha=io.file_pin(protocol_path)["sha256"]
        if mode=="launch_error":
            with mock.patch.object(supervisor.subprocess,"Popen",side_effect=OSError("injected Popen failure")):
                receipt=supervisor.run_stage(protocol,"direct",folder,protocol_path,protocol_sha,worker_file=worker)
        elif mode=="receipt_error":
            original=io.save
            def failed_save(path,value):
                if Path(path).name=="CHILD_LAUNCH.json":raise OSError("injected launch receipt failure")
                return original(path,value)
            with mock.patch.object(io,"save",side_effect=failed_save):
                receipt=supervisor.run_stage(protocol,"direct",folder,protocol_path,protocol_sha,worker_file=worker)
            children+=1
        else:
            receipt=supervisor.run_stage(protocol,"direct",folder,protocol_path,protocol_sha,worker_file=worker)
            children+=1
        for item in receipt["artifacts"]:
            check(io.file_pin(folder/"direct"/item["name"])=={k:item[k] for k in ("bytes","sha256")},name+" retained "+item["name"])
        return receipt
    try:
        rejected=output/"UNREVIEWED_PROTOCOL.json";io.save(rejected,{"automatic_retry":False,"review_complete":False})
        with mock.patch.object(supervisor,"run_stage") as calls:
            try:supervisor.main(rejected,io.file_pin(rejected)["sha256"])
            except ValueError:pass
            else:raise ValueError("unreviewed protocol was not rejected")
            check(calls.call_count==0,"unreviewed protocol cannot start any stage")
        r=fixture("launch_failure","launch_error")
        check(not r["child_reaped"] and r["exit_code"] is None and r["work_accounting"].startswith("unknown"),"Popen failure preserved as unknown")
        r=fixture("receipt_failure","receipt_error")
        check(r["child_reaped"] and r["failure"]["type"]=="OSError","post-Popen receipt failure reaps observed child")
        try:os.kill(r["pid"],0)
        except ProcessLookupError:checks.append("receipt-failure child no longer exists")
        else:raise ValueError("receipt-failure child still alive")
        r=fixture("timeout","timeout")
        check(r["child_reaped"] and r["timed_out"] and r["work_accounting"].startswith("unknown"),"timeout reaps and retains unknown work")
        r=fixture("partial_result","partial")
        check(r["exit_code"]==0 and not r["complete"] and r["work_accounting"].startswith("unknown"),"existing incomplete result does not imply zero work")
        r=fixture("mismatched_counts","mismatch")
        check(not r["complete"] and r["unmatched_started_completed"]==["synthetic_started"],"unmatched started/completed remain unknown")
        r=fixture("complete_result","complete")
        check(r["complete"] and r["child_reaped"] and not r["failure"],"complete fake result and reaped child accepted")
        success=True
    except BaseException as error:
        io.write(output/"EXCEPTION.txt",traceback.format_exc().encode());checks.append("FAILED: "+repr(error))
    finally:
        result={"key":frozen["key"],"status":"PASS" if success else "FAIL","checks":checks,
                "independent_scenarios":7,"fake_python_children_started":children,
                "real_input_reads":0,"real_solver_model_training_calls":0,"real_weight_candidates":0,
                "CPU_seconds":time.process_time()-cpu,"wall_seconds":time.monotonic()-started}
        io.save(output/"RESULT.json",result);print(json.dumps(result,sort_keys=True),flush=True)
    raise SystemExit(0 if success else 1)


if __name__=="__main__":main()
