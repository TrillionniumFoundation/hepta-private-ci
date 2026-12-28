"""One actual HIA f0 with scientific provenance; distinct from the old A1 artificial gate."""
import sys
sys.dont_write_bytecode = True
import argparse
import ctypes
import os
import pathlib
import platform
import resource
import time
from bindings import require, pinned, pin, sha, put_json, json_bytes
from bounded_bvls_gate import admit_native, admit_sources
from native_retained import LIBRARIES

def guarded(initial):
    body = initial if initial else b"\xa5"
    raw = b"\xd3"*32 + body + b"\x3d"*32
    allocation = ctypes.create_string_buffer(raw,len(raw))
    return allocation,ctypes.c_void_p(ctypes.addressof(allocation)+32),raw

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dispatch",required=True,type=pathlib.Path)
    parser.add_argument("--dispatch-sha256",required=True)
    parser.add_argument("--source-root",required=True,type=pathlib.Path)
    args = parser.parse_args()
    require(__debug__ and platform.system()=="Linux" and platform.machine()=="x86_64",
            "fixed nonoptimized Linux/x86_64 native target")
    selected = pin(args.dispatch,65536)
    require(selected["sha256"] == args.dispatch_sha256,"actual original dispatch")
    dispatch,config = admit_native(selected,args.source_root)
    role = dispatch["role"]
    library_sha,input_size,output_size = LIBRARIES[role]
    raw = pinned(dispatch["input"],8192)
    require(len(raw) == input_size and dispatch["library"]["sha256"] == library_sha,
            "fixed actual library and complete ABI")
    pinned(dispatch["library"],131072)
    clock = dispatch["original_clock"]
    require(clock["kind"] == "CLOCK_MONOTONIC"
            and clock["boot_id"] == pathlib.Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            and clock["time_namespace"] == os.readlink("/proc/self/ns/time")
            and clock["started_ns"] <= time.monotonic_ns() < clock["deadline_ns"],
            "actual same-domain original phase deadline")
    evidence = args.dispatch.parent
    require(pathlib.Path(dispatch["input"]["path"]).parent == evidence
            and pathlib.Path(dispatch["provenance"]["path"]).parent == evidence,
            "same original call directory, no replacement output")
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(5,5))
    resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
    resource.setrlimit(resource.RLIMIT_FSIZE,(1024*1024,1024*1024))
    source,source_pointer,source_before = guarded(raw)
    output,output_pointer,output_before = guarded(b"\xa5"*output_size)
    work,work_pointer,work_before = guarded(b"")
    library = ctypes.CDLL(dispatch["library"]["path"])
    entry = library.f0
    entry.argtypes = [ctypes.c_void_p,ctypes.c_size_t]*3
    entry.restype = ctypes.c_uint32
    put_json(evidence/"F0_BEGIN.json",{
        "schema":"hepta.learn.a1.native-intent.v1","pid":os.getpid(),
        "source_sha256":sha(raw),"source_bytes":len(raw),"library_sha256":library_sha,
        "ctypes_return":"c_uint32","output_length":output_size,"workspace_length":0,
        "source_before_hex":source_before.hex(),"output_before_hex":output_before.hex(),
        "workspace_before_hex":work_before.hex(),"native_calls_planned_here":1,
        "scientific_dispatch":selected,"original_clock":clock,
        "old_A1_artificial_context_reused":False,
    },32768)
    require(time.monotonic_ns() < clock["deadline_ns"],"original deadline before sole native entry")
    wall_start,cpu_start = time.perf_counter_ns(),time.process_time_ns()
    returned = int(entry(source_pointer,len(raw),output_pointer,output_size,work_pointer,0))
    reply = {
        "schema":"hepta.learn.a1.native-reply.v1","return_u32":returned,
        "source_after_hex":bytes(source).hex(),"output_after_hex":bytes(output).hex(),
        "workspace_after_hex":bytes(work).hex(),
        "f0_wall_ns":time.perf_counter_ns()-wall_start,
        "f0_cpu_ns":time.process_time_ns()-cpu_start,"native_confirmed":1,
        "peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
    }
    put_json(evidence/"F0_RETURN.json",reply,32768)
    require(sha(pinned(dispatch["library"],131072)) == library_sha,"same original library after return")
    admit_sources(args.source_root,config["source_manifest"])
    require(time.monotonic_ns() < clock["deadline_ns"],"late native completion is retained but not successful")
    sys.stdout.buffer.write(json_bytes(reply))
    sys.stdout.buffer.flush()

if __name__=="__main__":
    main()
