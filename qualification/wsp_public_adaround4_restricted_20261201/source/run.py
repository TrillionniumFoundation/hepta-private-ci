"""DRAFT ordinary single public AdaRound4 body. No downloader or automatic run."""
import time
STARTED = time.monotonic()
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import pickle
import resource
import signal
import stat
import sys
import traceback

IDENTITY = "wsp-public-adaround4-20261201-4cbd-v1"
FROZEN = "FROZEN_FOR_ONE_PUBLIC_ADAROUND4_RESTRICTED_EXECUTION"
CPU = 1800
WALL = 1800
MAX_RSS = 12 << 30


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        s = os.fstat(fd)
        if not stat.S_ISREG(s.st_mode) or s.st_size > cap:
            raise ValueError("bounded fixed source")
        with os.fdopen(fd, "rb", closefd=False) as f:
            raw = f.read(cap + 1)
        a = os.fstat(fd)
        if len(raw) != s.st_size or any(getattr(a,k) != getattr(s,k)
                for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")):
            raise ValueError("source changed")
        return raw
    finally:
        os.close(fd)


def budget():
    usage = resource.getrusage(resource.RUSAGE_SELF)
    if usage.ru_utime + usage.ru_stime > CPU or time.monotonic() - STARTED > WALL:
        raise TimeoutError("cumulative body CPU/wall")
    if usage.ru_maxrss * 1024 > MAX_RSS:
        raise MemoryError("observed host RSS ceiling; not a cgroup hard limit")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--protocol", required=True)
    p.add_argument("--protocol-sha256", required=True)
    p.add_argument("--inputs", required=True)
    p.add_argument("--archive", required=True)
    p.add_argument("--output", required=True)
    a = p.parse_args()
    if not sys.dont_write_bytecode or sys.byteorder != "little":
        raise ValueError("little-endian Python -B")
    protocol_path = Path(a.protocol)
    root = protocol_path.parent
    raw = read(protocol_path, 131072)
    if hashlib.sha256(raw).hexdigest() != a.protocol_sha256:
        raise ValueError("exact scientific protocol")
    protocol = json.loads(raw)
    if protocol["status"] != FROZEN or protocol["request_id"] != IDENTITY:
        raise ValueError("DRAFT cannot dispatch")
    originals = {}
    for name, expected in protocol["source_files"].items():
        body = read(root/name, 1048576)
        if pin(body) != expected:
            raise ValueError("source identity: " + name)
        originals[name] = body
    if (resource.getrlimit(resource.RLIMIT_CPU) != (1800,1805) or
        resource.getrlimit(resource.RLIMIT_AS) != (resource.RLIM_INFINITY,resource.RLIM_INFINITY) or
        resource.getrlimit(resource.RLIMIT_FSIZE) != (64 << 20,64 << 20) or
        len(os.sched_getaffinity(0)) != 1):
        raise ValueError("literal CUDA child rlimits/affinity")
    if any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS","MKL_NUM_THREADS",
                                             "OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS")):
        raise ValueError("fixed thread environment")
    sys.path.insert(0,str(root/"source"))
    from retention import Retention
    sink = Retention(Path(a.output), budget)
    progress = {"input_auth_started": False, "input_auth_complete": False,
                "array_decode_started": False, "array_decode_complete": False,
                "training_started": False, "training_returned": False,
                "test_started": False, "test_returned": False,
                "original_batch_pickle_opens": 0}
    result = {"schema":"hepta.adaround.restricted-result.v1","request_id":IDENTITY,
              "status":"FAILED","progress":progress,"training":None,"test":None}
    torch = np = profile = None
    def alarm(_signal,_frame):
        raise TimeoutError("cooperative original body wall alarm")
    signal.signal(signal.SIGALRM,alarm)
    signal.setitimer(signal.ITIMER_REAL,max(.001,WALL-(time.monotonic()-STARTED)))
    try:
        sink("SOURCE_AUTHENTICATED",{"protocol":pin(raw),"sources":protocol["source_files"]})
        sink("PACKAGE_METADATA_BEFORE_IMPORT",{k:importlib.metadata.version(k) for k in ("torch","numpy")})
        budget()
        import numpy as np
        import torch
        import torch.nn.functional as F
        sink.bind(np,torch)
        from runtime_profile import configure_and_admit, finish
        profile = configure_and_admit(torch,np,sink)
        from public_inputs import authenticate, decode_weights, memory_open
        progress["input_auth_started"] = True
        public, batches = authenticate(a.inputs,a.archive,budget,sink)
        progress["input_auth_complete"] = True
        for name, body in public.items():
            sink("ORIGINAL_PUBLIC_SMALL_BYTES",{"name":name,"raw":body})
        progress["array_decode_started"] = True
        fl,rtn,val_idx = decode_weights(np,public,budget,sink)
        progress["array_decode_complete"] = True
        from author_subset import extract
        data_root = Path("/authenticated-cifar-memory")
        namespace = {"np":np,"torch":torch,"F":F,"Path":Path,"pickle":pickle,
                     "open":memory_open(batches,data_root,progress)}
        _,record = extract({name:originals["author/"+name] for name in
                            ("quant.py","data.py","evaluate.py","ptq_calibrated.py")},namespace)
        sink("ORIGINAL_AST_DEFINITIONS_EXECUTED",record)
        x_train,y_train = namespace["_load_batches"](data_root,["data_batch_"+str(i) for i in range(1,6)])
        # The returned large training array is identified, not claimed as retained.
        from restricted_loop import words, run
        sink("TRAINING_DATA_RETURNED",{"images_identity":words(np,x_train),
                                      "labels_identity":words(np,y_train)})
        budget()
        if (x_train.shape != (50000,3,32,32) or x_train.dtype != np.dtype("<f4") or
            y_train.shape != (50000,) or y_train.dtype != np.dtype("<i8")):
            raise ValueError("author returned training shapes")
        progress["training_started"] = True
        endpoint,training = run(np,torch,F,namespace,fl,rtn,x_train,val_idx,budget,sink)
        result["training"] = training
        progress["training_returned"] = True
        sink("TRAINING_RETURNED",training)
        x_test,y_test = namespace["_load_batches"](data_root,["test_batch"])
        sink("TEST_RAW_RETURNED",{"images_identity":words(np,x_test),
                                 "labels":y_test})
        normalized = namespace["normalize"](x_test)
        sink("TEST_NORMALIZED_IDENTITY",{"identity":words(np,normalized)})
        budget()
        progress["test_started"] = True
        from test_endpoint import evaluate_once
        test = evaluate_once(np,namespace,endpoint,normalized,y_test,budget,sink)
        result["test"] = test
        progress["test_returned"] = True
        sink("TEST_RETURNED",test)
        if progress["original_batch_pickle_opens"] != 6:
            raise ValueError("six original batches opened once in author order")
        finish(torch,np,profile,sink)
        for name,expected in protocol["source_files"].items():
            if pin(read(root/name,1048576)) != expected:
                raise ValueError("source changed after science")
        budget()
        result["status"] = "COMPLETE"
    except BaseException as exc:
        result["status"] = "FAILED"
        result["error"] = {"type":type(exc).__name__,"message":str(exc),
                           "traceback":traceback.format_exc(limit=12)}
        try:
            sink("BODY_FAILED_PREFIX",{"error":result["error"],"progress":dict(progress),
                                       "retention":sink.summary()})
        except BaseException as tail:
            result["failure_metadata_error"] = {"type":type(tail).__name__,"message":str(tail)}
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result["cost_before_final_retention"] = {"self_CPU_seconds":usage.ru_utime+usage.ru_stime,
        "wall_seconds":time.monotonic()-STARTED,"peak_host_RSS_bytes":usage.ru_maxrss*1024,
        "includes":"imports,source/input hashes,decode,training,test,all completed observation/copies/fsync",
        "final_retention_write_and_process_tail_included":False,
        "GPU_active_kernel_time_measured":False,"backward_counter":"source-implied from completed Adam step"}
    result["retention_before_final_write"] = sink.summary()
    result["scientific_counts_if_early_failure"] = "Only returned saved counts; unreturned tail is unknown"
    result["author_runtime_parity"] = False
    result["CIFAR5_original_unknown_unchanged"] = True
    if result["cost_before_final_retention"]["self_CPU_seconds"] > CPU or result["cost_before_final_retention"]["wall_seconds"] > WALL:
        result["status"] = "FAILED"
        result["final_budget_exceeded"] = True
    sink.finish(result)
    print(json.dumps({"status":result["status"],"request_id":IDENTITY,
                      "test":result["test"],"cost":result["cost_before_final_retention"]},sort_keys=True),flush=True)
    return 0 if result["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
