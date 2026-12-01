"""One fixed five-arm public CIFAR replay from saved native-F32 endpoints.
The scientific body never downloads, quantizes, edits, dequantizes or trains.
DRAFT cannot execute. One external ordinary owner supplies the declared limits.
"""
import time
_WALL_START=time.monotonic()
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import sys
import traceback

SOURCE_NAMES={"source/run.py","source/support.py","source/saved_inputs.py",
              "source/author_forward.py","source/evaluate_saved.py",
              "author/quant.py","author/data.py","author/evaluate.py"}
LIMITS={"body_cpu_seconds":480,"body_wall_seconds":600,"child_rlimit_cpu":[480,485],
        "child_rlimit_as_bytes":8589934592,"child_rlimit_fsize_bytes":33554432,
        "journal_bytes":25165824,"result_reserve_bytes":8388608,
        "minimum_free_bytes":1073741824}
THREAD_KEYS=("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def runtime(np):
    import contextlib
    import io
    buf=io.StringIO()
    with contextlib.redirect_stdout(buf):
        np.show_config()
    ext=Path(np._core._multiarray_umath.__file__).resolve()
    return {"schema":"hepta.cifar5.observed-numpy-runtime.v1",
            "python":platform.python_version(),"implementation":platform.python_implementation(),
            "machine":platform.machine(),"byteorder":sys.byteorder,"numpy":np.__version__,
            "numpy_metadata":importlib.metadata.version("numpy"),
            "python_executable":pin(Path(sys.executable).resolve().read_bytes()),
            "numpy_extension":pin(ext.read_bytes()),
            "numpy_cpu_features":dict(np._core._multiarray_umath.__cpu_features__),
            "numpy_error_policy":dict(np.geterr()),"numpy_build_configuration":buf.getvalue(),
            "environment_threads":{k:os.environ.get(k) for k in THREAD_KEYS},
            "affinity":sorted(os.sched_getaffinity(0)),
            "author_numeric_profile_reproduced":False,"hardware_RN_gradual_certified":False,
            "compute_backend":"original author NumPy CPU operations; no CUDA implementation"}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--protocol",required=True)
    ap.add_argument("--protocol-sha256",required=True)
    ap.add_argument("--endpoints",required=True)
    ap.add_argument("--data-root",required=True)
    ap.add_argument("--output",required=True)
    args=ap.parse_args()
    protocol_raw=Path(args.protocol).read_bytes()
    if len(protocol_raw)>1048576 or hashlib.sha256(protocol_raw).hexdigest()!=args.protocol_sha256:
        raise ValueError("whole scientific protocol")
    p=json.loads(protocol_raw)
    if p["status"]!="FROZEN_FOR_ONE_PUBLIC_CIFAR_FIVE_ARM_REPLAY":
        raise ValueError("DRAFT is not executable")
    if p["limits"]!=LIMITS or set(p["source_files"])!=SOURCE_NAMES:
        raise ValueError("fixed scientific source and budget")
    if (resource.getrlimit(resource.RLIMIT_CPU)!=(480,485)
            or resource.getrlimit(resource.RLIMIT_AS)!=(8589934592,8589934592)
            or resource.getrlimit(resource.RLIMIT_FSIZE)!=(33554432,33554432)
            or not sys.dont_write_bytecode):
        raise ValueError("external owner child limits and -B")
    root=Path(__file__).resolve().parent.parent
    # Authenticate every local executable and author definition before its import.
    authenticated={}
    for name,q in p["source_files"].items():
        path=root/name
        if path.is_symlink() or not path.is_file() or path.stat().st_size!=q["bytes"]:
            raise ValueError("regular exact source")
        raw=path.read_bytes()
        if pin(raw)!=q: raise ValueError("whole source pin: "+name)
        authenticated[name]=raw
    if "support" in sys.modules: raise ValueError("unexpected preloaded task module")
    import support
    if Path(support.__file__).resolve()!=root/"source/support.py":
        raise ValueError("authenticated support origin")
    out=Path(args.output)
    if out.exists(): raise FileExistsError("create-only scientific output")
    if shutil.disk_usage(out.parent).free<LIMITS["minimum_free_bytes"]:
        raise RuntimeError("fixed free-space gate")
    out.mkdir(mode=0o700)
    support.sync_dir(out.parent)
    journal=support.Journal(out/"RETURNED_ARTIFACTS.jsonl")
    progress={}
    report={"schema":"hepta.cifar5.scientific-result.v1","status":"FAILED",
            "protocol":pin(protocol_raw),"progress":progress,
            "dataset_download_calls_in_scientific_body":0,"new_quantizer_calls":0,
            "new_edit_calls":0,"new_dequantizer_calls":0,"new_writer_calls":0,"training_steps":0}
    before=None; np=None; originals=None
    try:
        def budget():
            if time.process_time()>480 or time.monotonic()-_WALL_START>600:
                raise TimeoutError("fixed scientific CPU/wall ceiling")
        budget()
        journal.save("SOURCE_ORIGINAL_BYTES",authenticated)
        journal.save("SCIENTIFIC_PROTOCOL_ORIGINAL_BYTES",protocol_raw)
        if (platform.python_implementation()!="CPython" or not (3,11)<=sys.version_info[:2]<(3,15)
                or sys.platform!="linux" or platform.machine()!="x86_64" or sys.byteorder!="little"):
            raise ValueError("predeclared platform/API domain")
        if any(name in sys.modules for name in ("saved_inputs","author_forward","evaluate_saved")):
            raise ValueError("unexpected preloaded task module")
        import saved_inputs
        import author_forward
        import evaluate_saved
        for module in (saved_inputs,author_forward,evaluate_saved):
            if Path(module.__file__).resolve()!=root/"source"/(module.__name__+".py"):
                raise ValueError("authenticated module origin")
        if (p["arms"]!=list(saved_inputs.ARMS) or p["endpoints_manifest"]!=saved_inputs.MANIFEST_PIN
                or p["test_examples"]!=10000 or p["batch_size"]!=500 or p["expected_full_forward_calls"]!=100):
            raise ValueError("fixed arm/data/call contract")
        words,test,manifest,endpoint_files,data_receipt = saved_inputs.authenticate(
            Path(args.endpoints),Path(args.data_root),budget,journal.save,progress)
        originals=endpoint_files
        version=importlib.metadata.version("numpy")
        if version.split(".")[0]!="2": raise ValueError("predeclared NumPy 2.x API")
        import numpy as np
        journal.np=np
        before=runtime(np)
        journal.save("NUMERIC_BEFORE",before)
        if (before["numpy"]!=version or len(before["affinity"])!=1
                or any(v!="1" for v in before["environment_threads"].values())):
            raise ValueError("observed NumPy and single-thread CPU profile")
        budget()
        endpoints=saved_inputs.decode(np,words,budget,journal.save,progress)
        author=author_forward.load(np,root/"author",test,Path(args.data_root),progress,journal.save)
        progress["raw_test_load_attempts"]=1
        raw_x,y=author["_load_batches"](Path(args.data_root),["test_batch"])
        progress["raw_test_load_returns"]=1
        journal.save("RAW_TEST_LOAD_RETURNED",{"images":support.array_pin(raw_x),"labels":y})
        if (raw_x.shape!=(10000,3,32,32) or raw_x.dtype.str!="<f4" or not raw_x.flags.c_contiguous
                or not np.isfinite(raw_x).all() or y.shape!=(10000,) or y.dtype.str!="<i8"
                or not ((y>=0)&(y<10)).all()):
            raise ValueError("original test load layout")
        budget()
        progress["normalization_attempts"]=1
        x=author["normalize"](raw_x)
        progress["normalization_returns"]=1
        journal.save("NORMALIZATION_RETURNED",support.array_pin(x))
        if x.shape!=(10000,3,32,32) or x.dtype.str!="<f4" or not x.flags.c_contiguous or not np.isfinite(x).all():
            raise ValueError("original normalized F32 images")
        x.flags.writeable=False; y.flags.writeable=False
        del raw_x
        budget()
        result=evaluate_saved.run(np,author,endpoints,words,x,y,budget,journal.save,progress)
        journal.save("FIVE_ARM_RESULT_RETURNED",result)
        report["replay"]=result
        budget()
        report["status"]="COMPLETE"
    except BaseException as exc:
        report["status"]="FAILED"
        report["error"]={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc(limit=12)}
    finally:
        try:
            if before is not None:
                after=runtime(np)
                journal.save("NUMERIC_AFTER",after)
                report["observed_runtime_unchanged"]=after==before
                if after!=before: raise ValueError("observed runtime changed")
            now={n:support.read_regular(root/n,q) for n,q in p["source_files"].items()}
            report["source_bytes_unchanged"]=now==authenticated
            if now!=authenticated: raise ValueError("source changed")
            if originals is not None:
                end_now={n:support.read_regular(Path(args.endpoints)/n,support.pin(v)) for n,v in originals.items()}
                report["original_endpoint_record_bytes_unchanged"]=end_now==originals
                if end_now!=originals: raise ValueError("saved endpoint records changed")
            if time.process_time()>480 or time.monotonic()-_WALL_START>600:
                raise TimeoutError("final scientific CPU/wall ceiling")
        except BaseException as exc:
            report["status"]="FAILED"
            report["finalization_error"]={"type":type(exc).__name__,"message":str(exc)}
        report["journal"]=journal.prefix()
        report["self_process_cpu_before_result_write"]=time.process_time()
        report["self_wall_before_result_write"]=time.monotonic()-_WALL_START
        report["cost_scope"]="Process CPU includes interpreter entry; wall starts at first import. Final write/exit/owner/export and data-transfer preparation are separately measured; nested CPU is not additive."
        report["external_terminal_verified_here"]=False
        report["Hepta_quality_or_adoption_authority"]=False
        journal.close()
        final=support.json_bytes(report)
        if len(final)>2*1024*1024: raise RuntimeError("result reserve")
        support.write_once(out/"RESULT.json",final)
    print(json.dumps({"status":report["status"],"result":pin(final)},sort_keys=True),flush=True)
    return 0 if report["status"]=="COMPLETE" else 1
if __name__=="__main__":
    raise SystemExit(main())
