"""Independent stdlib child; complete closure needs parent plus actual H receipts."""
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
    parser.add_argument("--deadline",type=float,required=True)
    parser.add_argument("--input-receipt",type=Path,required=True)
    parser.add_argument("--input-receipt-sha256",required=True)
    parser.add_argument("--qualification-receipt",type=Path,required=True)
    parser.add_argument("--qualification-receipt-sha256",required=True)
    return parser.parse_args()


def main():
    a=arguments()
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    gate=out=result=before=None
    first=None
    after=None
    worker_called=False
    final_modules={}
    chosen={}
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
        gate.need(str(a.output)==str(Path(chosen["output_root"])/"worker")
                  and str(a.cache)==chosen["child_cache"],"fixed_child_paths")
        resource.setrlimit(resource.RLIMIT_AS,(chosen["memory_bytes"],chosen["memory_bytes"]))
        resource.setrlimit(resource.RLIMIT_CPU,(chosen["child_seconds"]+2,chosen["child_seconds"]+2))
        resource.setrlimit(resource.RLIMIT_FSIZE,(chosen["output_bytes"],chosen["output_bytes"]))
        gate.need(shutil.disk_usage(a.output).free>=chosen["start_free_bytes"],"initial_free_space")
        libc=ctypes.CDLL(None)
        libc.fegetround.argtypes=[]
        libc.fegetround.restype=ctypes.c_int
        gate.need(libc.fegetround()==0,"initial_FE_TONEAREST")
        def checkpoint():
            gate.need(time.monotonic()<a.deadline,"bounded_child_deadline")
            gate.need(shutil.disk_usage(a.output).free>=chosen["keep_free_bytes"],"retained_free_space")
        checkpoint()
        sys.path.insert(0,str(a.root/"source"))
        from preparation_io import Output
        from prepare_strict import execute
        gate.modules(a.root,before["runtime"])
        out=Output(a.output,checkpoint,chosen["output_bytes"]-(32<<20))
        out.json("START.json",dict(phase=a.phase,deadline=a.deadline,source=before["source"],
            runtime_files=len(before["runtime"]),input_files=len(before["inputs"]),
            scope="child preparation; parent recheck and H closure are separate"))
        worker_called=True
        result=execute(config,pins,out,checkpoint)
        checkpoint()
        gate.need(result["passed"] is True and result["failure"] is None,"worker_complete")
        gate.need(libc.fegetround()==0,"worker_FE_TONEAREST")
    except BaseException as error:
        first=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    finally:
        if gate is not None:
            try:
                if out is not None:
                    out.close()
                if result is not None:
                    gate.save(a.output/"RESULT.json",result)
                if before is not None:
                    after=gate.snapshot(a.root,a.freeze_sha256,a.publication,a.receipt,a.receipt_sha256,
                        a.phase,a.input_receipt,a.input_receipt_sha256,
                        a.qualification_receipt,a.qualification_receipt_sha256)[-1]
                    gate.need(after==before,"complete_child_input_source_runtime_unchanged")
                    final_modules=gate.modules(a.root,before["runtime"])
                    gate.need(time.monotonic()<a.deadline and libc.fegetround()==0,"final_child_time_rounding")
                gate.need(out is not None and result is not None,"worker_result_present")
                io=out.report()
                gate.need(not io["errors"] and not io["open_streams"],"complete_child_IO")
            except BaseException as error:
                if first is None:
                    first=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
            try:
                report=dict(schema="hepta.strict-margin.direction-child.v1",phase=a.phase,
                    passed=first is None,first_error=first,worker_called=worker_called,
                    source_and_runtime_unchanged=before is not None and before==after,
                    before=before,after=after,modules=final_modules,
                    output=None if out is None else out.report(),
                    wall_through_final_checks_ns=time.perf_counter_ns()-wall,
                    cpu_through_final_checks_ns=time.process_time_ns()-cpu,
                    kernel_child_rusage=dict(maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                        inblock=resource.getrusage(resource.RUSAGE_SELF).ru_inblock,
                        oublock=resource.getrusage(resource.RUSAGE_SELF).ru_oublock),
                    cost_scope="Child entry through checks; terminal JSON and OS/H cleanup excluded.")
                gate.save(a.output/"DRIVER_RESULT.json",report)
                files=gate.inventory(a.output)
                gate.need(sum(pin["bytes"] for pin in files.values())<=chosen["output_bytes"],
                          "final_worker_directory_bytes")
                gate.save(a.output/"MANIFEST.json",dict(files=files,actual_bytes=sum(p["bytes"] for p in files.values())))
                gate.need(sum(v["bytes"] for v in gate.inventory(a.output).values())<=chosen["output_bytes"],
                          "worker_cap_including_manifest")
            except BaseException as error:
                if first is None:
                    first=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
        else:
            raw=(json.dumps(dict(passed=False,first_error=first),allow_nan=False)+"\n").encode()
            with (a.output/"FAILED_SETUP.json").open("xb") as stream:
                stream.write(raw);stream.flush();os.fsync(stream.fileno())
    if first is None:
        gate.need(time.monotonic()<a.deadline and libc.fegetround()==0,"final_child_after_manifest")
    print(json.dumps(dict(passed=first is None,worker_called=worker_called,
        first_error_type=None if first is None else first["type"]),sort_keys=True),flush=True)
    if first is None:
        gate.need(time.monotonic()<a.deadline and libc.fegetround()==0,"final_child_after_stdout")
    return 0 if first is None else 1


if __name__=="__main__":
    raise SystemExit(main())
