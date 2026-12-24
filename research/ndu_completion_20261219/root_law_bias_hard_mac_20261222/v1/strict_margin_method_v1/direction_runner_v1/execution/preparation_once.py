"""One owner/child preparation phase with full saved verification and an independent terminal."""
import argparse
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import time
import traceback

GATE_SHA="4534a178deed393ca2b85d3456473dbea76dd93fcdcc124f873efcf26bdac701"


def arguments():
    parser=argparse.ArgumentParser()
    for name in ("root","output","cache","receipt"):
        parser.add_argument("--"+name,type=Path,required=True)
    for name in ("freeze-sha256","publication","receipt-sha256"):
        parser.add_argument("--"+name,required=True)
    parser.add_argument("--phase",choices=("directions",),required=True)
    parser.add_argument("--input-receipt",type=Path,required=True)
    parser.add_argument("--input-receipt-sha256",required=True)
    parser.add_argument("--qualification-receipt",type=Path,required=True)
    parser.add_argument("--qualification-receipt-sha256",required=True)
    return parser.parse_args()


def main():
    a=arguments()
    started=time.monotonic()
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    gate=owner=before=after=checked=None
    first=None
    chosen={}
    worker_exit=None
    timed_out=False
    adopted=None
    events=[]
    event_stream=stdout=stderr=None
    snapshots={}
    a.output.mkdir(parents=False,exist_ok=False)
    try:
        raw=(a.root/"execution/preparation_gate.py").read_bytes()
        if hashlib.sha256(raw).hexdigest()!=GATE_SHA:
            raise ValueError("fixed_gate_before_import")
        spec=importlib.util.spec_from_file_location("preparation_gate",a.root/"execution/preparation_gate.py")
        gate=importlib.util.module_from_spec(spec)
        sys.modules["preparation_gate"]=gate
        spec.loader.exec_module(gate)
        gate.cache(a.cache)
        frozen,config,pins,extra,before=gate.snapshot(a.root,a.freeze_sha256,a.publication,
            a.receipt,a.receipt_sha256,a.phase,a.input_receipt,a.input_receipt_sha256,
            a.qualification_receipt,a.qualification_receipt_sha256)
        chosen=frozen["phases"][a.phase]
        gate.need(str(a.output)==chosen["output_root"] and str(a.cache)==chosen["owner_cache"],
                  "fixed_owner_paths")
        resource.setrlimit(resource.RLIMIT_AS,(chosen["memory_bytes"],chosen["memory_bytes"]))
        resource.setrlimit(resource.RLIMIT_FSIZE,(chosen["output_bytes"],chosen["output_bytes"]))
        gate.need(shutil.disk_usage(a.output).free>=chosen["start_free_bytes"],"initial_owner_free_space")
        libc=ctypes.CDLL(None)
        libc.fegetround.argtypes=[]
        libc.fegetround.restype=ctypes.c_int
        gate.need(libc.fegetround()==0,"initial_owner_FE_TONEAREST")
        final_deadline=started+chosen["final_seconds"]
        child_deadline=started+chosen["child_seconds"]
        def checkpoint():
            gate.need(time.monotonic()<final_deadline,"parent_final_deadline")
            gate.need(shutil.disk_usage(a.output).free>=chosen["keep_free_bytes"],"parent_keep_free")
        event_stream=(a.output/"OWNER_EVENTS.jsonl").open("xb")
        event_bytes=0
        def emit(event):
            nonlocal event_bytes
            raw=(json.dumps(event,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
            gate.need(event_bytes+len(raw)<=2<<20,"bounded_owner_events")
            event_stream.write(raw);event_stream.flush();os.fsync(event_stream.fileno())
            event_bytes+=len(raw);events.append(event)
        owner_module=gate.load("ownership",a.root/"execution/ownership.py")
        owner=owner_module.Owner(emit)
        owner.prepare()
        command=[sys.executable,"-I","-S","-B","-X","pycache_prefix="+chosen["child_cache"],
            str(a.root/"execution/preparation_child.py"),"--root",str(a.root),
            "--output",str(a.output/"worker"),"--cache",chosen["child_cache"],
            "--receipt",str(a.receipt),"--freeze-sha256",a.freeze_sha256,
            "--publication",a.publication,"--receipt-sha256",a.receipt_sha256,
            "--phase",a.phase,"--deadline",str(child_deadline)]
        if a.input_receipt is not None:
            command+=["--input-receipt",str(a.input_receipt),
                      "--input-receipt-sha256",a.input_receipt_sha256]
        if a.qualification_receipt is not None:
            command+=["--qualification-receipt",str(a.qualification_receipt),
                      "--qualification-receipt-sha256",a.qualification_receipt_sha256]
        gate.save(a.output/"LAUNCH.json",dict(command=command,phase=a.phase,source=before["source"],
            limits=chosen,deadline=child_deadline,launch_scope="one owned child; no retry"))
        gate.modules(a.root,before["runtime"])
        stdout=(a.output/"CHILD.stdout").open("xb")
        stderr=(a.output/"CHILD.stderr").open("xb")
        owner.launch(command,stdout,stderr)
        polls=0
        while True:
            info=owner.observe_leader();polls+=1
            if info is not None:
                break
            if time.monotonic()>=started+chosen["owner_seconds"]:
                timed_out=True
                break
            checkpoint()
            gate.need((a.output/"CHILD.stdout").stat().st_size<=1<<20
                      and (a.output/"CHILD.stderr").stat().st_size<=1<<20,"bounded_child_streams")
            amount=0
            for path in a.output.rglob("*"):
                gate.need(not path.is_symlink() and (path.is_file() or path.is_dir()),"ordinary_owned_output")
                if path.is_file():
                    amount+=path.stat().st_size
            gate.need(amount<=chosen["output_bytes"],"sampled_owner_output_cap")
            time.sleep(0.05)
        emit(dict(event="owner_observed_leader",polls=polls,timed_out=timed_out))
        owner.terminate_group_once()
        worker_exit=owner.reap_leader()
        adopted=owner.drain_adopted()
        for stream in (stdout,stderr):
            stream.flush();os.fsync(stream.fileno());stream.close()
        stdout=stderr=None
        gate.need(worker_exit==0 and not timed_out and adopted["complete"] is True
                  and adopted["final_waitid"]=="ECHILD","actual_child_and_kernel_cleanup")
        worker=a.output/"worker"
        inventory=gate.inventory(worker)
        manifest=gate.read_json(worker/"MANIFEST.json")
        gate.need(manifest["files"]=={k:v for k,v in inventory.items() if k!="MANIFEST.json"}
             and manifest["actual_bytes"]==sum(v["bytes"] for v in manifest["files"].values()),
             "complete_child_output_manifest")
        driver=gate.read_json(worker/"DRIVER_RESULT.json")
        result=gate.read_json(worker/"RESULT.json")
        gate.need(driver["schema"]=="hepta.strict-margin.direction-child.v1" and driver["phase"]==a.phase
             and driver["passed"] is True and driver["first_error"] is None
             and driver["worker_called"] is True and driver["source_and_runtime_unchanged"] is True
             and driver["before"]==driver["after"]==before
             and result["passed"] is True and result["failure"] is None,"child_complete_claims_and_identity")
        gate.need((a.output/"CHILD.stderr").read_bytes()==b"" and
            json.loads((a.output/"CHILD.stdout").read_bytes())==
            dict(passed=True,worker_called=True,first_error_type=None),"complete_child_raw_streams")
        sys.path[:0]=[str(a.root/"source"),str(a.root/"execution")]
        from saved_streams import io_report
        verify_started=time.perf_counter_ns(),time.process_time_ns()
        from saved_strict_directions import verify
        checked=verify(gate,worker,config,pins,result,checkpoint)
        checked["IO"]=io_report(gate,worker,result,driver,checkpoint)
        checked["wall_ns"]=time.perf_counter_ns()-verify_started[0]
        checked["cpu_ns"]=time.process_time_ns()-verify_started[1]
        snapshots["child_output"]=inventory
        checkpoint()
    except BaseException as error:
        first=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    finally:
        try:
            if owner is not None and owner.process is not None and not owner.reaped:
                if not owner.group_attempted:
                    owner.terminate_group_once()
                worker_exit=owner.reap_leader()
                adopted=owner.drain_adopted()
        except BaseException as error:
            if first is None:
                first=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
        for stream in (stdout,stderr,event_stream):
            if stream is not None:
                try:
                    stream.flush();os.fsync(stream.fileno());stream.close()
                except BaseException as error:
                    if first is None:
                        first=dict(type=type(error).__name__,message=str(error))
        if gate is not None:
            try:
                gate.need(before is not None and checked is not None,"full_parent_verification_present")
                after=gate.snapshot(a.root,a.freeze_sha256,a.publication,a.receipt,a.receipt_sha256,
                    a.phase,a.input_receipt,a.input_receipt_sha256,
                        a.qualification_receipt,a.qualification_receipt_sha256)[-1]
                gate.need(before==after,"all_phase_source_runtime_inputs_unchanged")
                snapshots["modules"]=gate.modules(a.root,before["runtime"])
                gate.need(time.monotonic()<final_deadline and libc.fegetround()==0,"final_parent_time_rounding")
                gate.need(gate.inventory(a.output/"worker")==snapshots["child_output"],"saved_outputs_unchanged")
            except BaseException as error:
                if first is None:
                    first=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
            try:
                usage=resource.getrusage(resource.RUSAGE_SELF)
                report=dict(schema="hepta.strict-margin.direction-parent.v1",phase=a.phase,
                    passed=first is None,first_error=first,child_exit_code=worker_exit,
                    timed_out=timed_out,adopted=adopted,source_and_runtime_unchanged=before==after and before is not None,
                    before=before,after=after,verification=checked,snapshots=snapshots,
                    wall_through_checks_ns=time.perf_counter_ns()-wall,
                    parent_CPU_through_checks_ns=time.process_time_ns()-cpu,
                    kernel_parent_rusage=dict(inblock=usage.ru_inblock,oublock=usage.ru_oublock,maxrss=usage.ru_maxrss),
                    kernel_children_rusage=dict(user_seconds=resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime,
                        system_seconds=resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
                        maxrss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss),
                    cost_scope="Parent CPU excludes child; saved algebra verification included; final writes/H excluded.")
                gate.save(a.output/"PARENT_RESULT.json",report)
                files=gate.inventory(a.output)
                gate.need(sum(pin["bytes"] for pin in files.values())<=chosen["output_bytes"],
                          "complete_parent_output_cap")
                gate.save(a.output/"MANIFEST.json",dict(files=files,actual_bytes=sum(v["bytes"] for v in files.values())))
                gate.need(sum(v["bytes"] for v in gate.inventory(a.output).values())<=chosen["output_bytes"],
                          "owner_cap_including_manifest")
            except BaseException as error:
                if first is None:
                    first=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
        else:
            raw=(json.dumps(dict(passed=False,first_error=first),allow_nan=False)+"\n").encode()
            with (a.output/"FAILED_SETUP.json").open("xb") as stream:
                stream.write(raw);stream.flush();os.fsync(stream.fileno())
    if first is None:
        gate.need(time.monotonic()<final_deadline and libc.fegetround()==0,"final_parent_after_manifest")
    print(json.dumps(dict(passed=first is None,phase=a.phase,child_exit_code=worker_exit,
        first_error_type=None if first is None else first["type"]),sort_keys=True),flush=True)
    if first is None:
        gate.need(time.monotonic()<final_deadline and libc.fegetround()==0,"final_parent_after_stdout")
    return 0 if first is None else 1


if __name__=="__main__":
    raise SystemExit(main())
