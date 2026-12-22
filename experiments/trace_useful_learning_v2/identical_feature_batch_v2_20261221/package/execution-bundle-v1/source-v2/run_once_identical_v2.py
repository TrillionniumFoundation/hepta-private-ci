#!/usr/bin/env python3
"""Create-only online numerical qualification. No retry, model or target calls."""
from __future__ import annotations
import argparse
import ast
import dataclasses
import typing
import types
import encodings.cp437
import encodings.utf_8
from fractions import Fraction
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import struct
import sys
import time
import traceback
import zipfile

ID = "online-identical-feature-batch-exact-qualification-d01ae8c518bc-v2"
ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "execution-v1"
CPU_SECONDS, WALL_SECONDS = 45, 60
ADDRESS_SPACE = 512*1024*1024
MAX_OUTPUT, MAX_FILE = 16*1024*1024, 4*1024*1024
CONTROL_RESERVE = 512*1024
MIN_DISK = 128*1024*1024
MIN_MEMORY = 1024*1024*1024
EXPECTED_PYTHON_FLAGS = {"isolated": 1, "no_site": 1, "dont_write_bytecode": 1,
                         "pycache_prefix": "/dev/null"}

class BudgetStop(BaseException):
    pass

def sha(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for data in iter(lambda: handle.read(1024*1024), b""):
            value.update(data)
    return value.hexdigest()

def file_record(path, root=None, external=False):
    path = Path(path).resolve() if external else Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("expected regular single-link file: " + str(path))
    return {"path": str(path.relative_to(root)) if root else str(path),
            "bytes": path.stat().st_size, "sha256": sha(path)}

def check_external(pin):
    path = Path(pin["path"])
    if not path.is_file() or path.stat().st_size != pin["bytes"] or sha(path) != pin["sha256"]:
        raise ValueError("runtime external pin changed: " + str(path))

def parse_cli(argv=None):
    """Metadata calls the same complete ArgumentParser and parse_args path."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute-frozen-once", action="store_true", required=True)
    parser.add_argument("--expected-freeze-sha256", required=True)
    return parser.parse_args(argv)

def native_mappings():
    result = {}
    for line in Path("/proc/self/maps").read_text().splitlines():
        parts = line.split(None, 5)
        if len(parts) == 6 and parts[5].startswith("/") and Path(parts[5]).is_file():
            path = Path(parts[5]).resolve()
            if ".so" in path.name or path == Path(sys.executable).resolve():
                # Runtime distribution files may have hard-link aliases. Identity is bytes.
                result[str(path)] = {"path": str(path), "bytes": path.stat().st_size, "sha256": sha(path)}
    return [result[key] for key in sorted(result)]

def module_pins():
    result = {}
    for name, module in sorted(sys.modules.items()):
        if name == "__main__":
            continue
        private = {
            "online_schur_v1": ROOT / "source-v2/online_schur_v1.py",
            "frozen_identical_feature_v2": ROOT / "source-v2/identical_feature_batch_v2.py",
            "frozen_online_helper_v1": ROOT / "reference/qualify_online_v1.py",
            "frozen_identical_qualification_v2": ROOT / "source-v2/qualify_identical_v2.py",
        }
        if name in private:
            expected = private[name]
            if Path(getattr(module, "__file__", "")).resolve() != expected.resolve():
                raise ValueError("private numerical module path changed")
            freeze = json.loads((ROOT / "EXECUTION_FREEZE.json").read_bytes())
            pin = next(x for x in freeze["files"] if x["path"] == str(expected.relative_to(ROOT)))
            if file_record(expected, ROOT) != pin:
                raise ValueError("private numerical module bytes changed")
            continue
        spec = getattr(module, "__spec__", None)
        origin = getattr(spec, "origin", None)
        path = getattr(module, "__file__", None)
        if path and origin not in ("built-in", "frozen") and Path(path).is_file():
            resolved = Path(path).resolve()
            result[name] = {"path": str(resolved), "bytes": resolved.stat().st_size,
                            "sha256": sha(resolved)}
        elif name in ("sys", "os", "time", "resource", "math", "signal"):
            result[name] = {"origin": origin}
    return result

def runtime_identity():
    executable = Path(sys.executable).resolve()
    return {
        "python": {"path": str(executable), "bytes": executable.stat().st_size,
                   "sha256": sha(executable)},
        "python_version": sys.version, "implementation": sys.implementation.name,
        "cache_tag": sys.implementation.cache_tag,
        "platform_system": platform.system(), "machine": platform.machine(),
        "byteorder": sys.byteorder, "float_mant_dig": sys.float_info.mant_dig,
        "int_max_str_digits": sys.get_int_max_str_digits(),
        "python_flags": {"isolated": sys.flags.isolated, "no_site": sys.flags.no_site,
                         "dont_write_bytecode": sys.flags.dont_write_bytecode,
                         "pycache_prefix": sys.pycache_prefix},
        "modules": module_pins(), "native_mappings": native_mappings(),
        "ld_so_cache": {"path": "/etc/ld.so.cache",
                        "bytes": Path("/etc/ld.so.cache").stat().st_size,
                        "sha256": sha("/etc/ld.so.cache")},
        "ld_so_preload_exists": Path("/etc/ld.so.preload").exists(),
    }

def verify_runtime(expected):
    actual = runtime_identity()
    for key in ("python", "python_version", "implementation", "cache_tag", "platform_system",
                "machine", "byteorder", "float_mant_dig", "int_max_str_digits", "python_flags",
                "ld_so_cache", "ld_so_preload_exists"):
        if actual[key] != expected["identity"][key]:
            raise ValueError("runtime identity differs: " + key)
    if actual["python_flags"] != EXPECTED_PYTHON_FLAGS or actual["ld_so_preload_exists"]:
        raise ValueError("isolation or preload contract differs")
    expected_modules = expected["identity"]["modules"]
    for name, pin in actual["modules"].items():
        if name not in expected_modules or pin != expected_modules[name]:
            raise ValueError("unfrozen imported module: " + name)
    allowed_maps = {p["path"]: p for p in expected["identity"]["native_mappings"]}
    for pin in actual["native_mappings"]:
        if pin["path"] not in allowed_maps or pin != allowed_maps[pin["path"]]:
            raise ValueError("unfrozen native mapping: " + pin["path"])
    unique = {expected["identity"]["python"]["path"]: expected["identity"]["python"],
              expected["identity"]["ld_so_cache"]["path"]: expected["identity"]["ld_so_cache"]}
    for pin in list(expected_modules.values()) + list(allowed_maps.values()):
        if "path" in pin:
            unique[pin["path"]] = pin
    for pin in unique.values():
        check_external(pin)
    return {"unique_external_files_checked": len(unique), "actual_identity": actual,
            "new_modules_or_mappings": False}



def warm_runtime():
    """Only exercise stdlib paths; never import either mathematical module."""
    parse_cli(["--execute-frozen-once", "--expected-freeze-sha256", "0"*64])
    probe = dataclasses.make_dataclass("_MetadataOnly", [
        ("items", typing.Tuple[Fraction, ...]),
        ("counts", typing.Dict[str, int], dataclasses.field(default_factory=dict)),
    ], frozen=True)
    if not dataclasses.is_dataclass(probe(())):
        raise ValueError("stdlib dataclass metadata probe failed")
    traceback.format_stack(limit=1)
    return {"shared_parse_cli_exercised": True, "stdlib_dataclass_path_exercised": True,
            "online_kernel_imported": False, "qualification_module_imported": False,
            "numerical_solver_calls": 0, "model_calls": 0}

def cgroup_limits():
    raw = Path("/proc/self/cgroup").read_text()
    lines = [line.split(":",2) for line in raw.splitlines()]
    unified = [row[2] for row in lines if row[0]=="0" and row[1]==""]
    if len(unified) != 1:
        raise ValueError("require observable cgroup v2 controls")
    cg = Path("/sys/fs/cgroup") / unified[0].lstrip("/")
    cpu = (cg/"cpu.max").read_text().strip()
    mem = (cg/"memory.max").read_text().strip()
    parts = cpu.split()
    if len(parts)!=2 or parts[0]=="max" or mem=="max":
        raise ValueError("unbounded outer quota")
    quota,period,memory = int(parts[0]),int(parts[1]),int(mem)
    if not 0 < quota <= period or not 0 < memory <= ADDRESS_SPACE:
        raise ValueError("outer limits exceed one CPU / 512 MiB")
    return {"proc_cgroup":raw,"path":str(cg),"cpu_max":cpu,"memory_max":mem,
            "at_most_one_cpu_quota":True,"at_most_512_mib_memory_max":True}

def load_frozen_module(name, relative, read):
    path = ROOT / relative
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(read(relative), str(path), "exec"), module.__dict__)
    return module


def verify_bundle(expected_sha, guard):
    freeze_path = ROOT / "EXECUTION_FREEZE.json"
    if sha(freeze_path) != expected_sha:
        raise ValueError("execution freeze SHA differs")
    freeze = json.loads(freeze_path.read_bytes())
    if freeze["experiment_id"] != ID or freeze["scientific_execution_started"] is not False:
        raise ValueError("wrong frozen event")
    expected = {row["path"]: row for row in freeze["files"]}
    if len(expected) != len(freeze["files"]):
        raise ValueError("duplicate freeze member")
    actual = set()
    for path in sorted(ROOT.rglob("*")):
        if path == OUTPUT or OUTPUT in path.parents:
            continue
        if path.is_symlink():
            raise ValueError("frozen bundle symlink")
        if path.is_file() and path != freeze_path:
            actual.add(str(path.relative_to(ROOT)))
    if actual != set(expected):
        raise ValueError("exact bundle roster differs")
    for rel, row in expected.items():
        guard()
        if Path(rel).is_absolute() or ".." in Path(rel).parts:
            raise ValueError("invalid freeze path")
        if file_record(ROOT / rel, ROOT) != row:
            raise ValueError("frozen member changed: " + rel)
    return {"files": len(expected), "bytes": sum(row["bytes"] for row in expected.values()),
            "all_equal": True, "freeze_sha256": expected_sha}

def inventory(output, hashes=False):
    result, total = [], 0
    for path in sorted(output.rglob("*")):
        if path.is_symlink():
            raise ValueError("output symlink")
        if path.is_file():
            size = path.stat().st_size
            if size > MAX_FILE:
                raise BudgetStop("single file output cap")
            total += size
            if hashes:
                result.append(file_record(path, output))
    if total > MAX_OUTPUT:
        raise BudgetStop("aggregate output cap")
    return {"bytes": total, "files": result}

def write_new(path, data, final_control=False):
    if len(data) > MAX_FILE:
        raise BudgetStop("single new file cap")
    limit = MAX_OUTPUT if final_control else MAX_OUTPUT-CONTROL_RESERVE
    if inventory(OUTPUT)["bytes"] + len(data) > limit:
        raise BudgetStop("aggregate control reserve reached")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())

def save_json(path, value, final_control=False):
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    write_new(path, data, final_control)



def main():
    args = parse_cli()
    if OUTPUT.exists():
        raise SystemExit("create-only event already exists; no retry")
    OUTPUT.mkdir()
    wall0, cpu0 = time.monotonic(), time.process_time()
    usage0 = resource.getrusage(resource.RUSAGE_SELF)
    before = after = runtime_before = runtime_after = report = admission = None
    failure = None
    phase = "preflight"
    qualification_started = False
    received_signal = None
    guard_active = True
    reference_index = {}

    def guard():
        if guard_active:
            if time.monotonic()-wall0 >= WALL_SECONDS:
                raise BudgetStop("wall budget reached")
            if time.process_time()-cpu0 >= CPU_SECONDS-0.5:
                raise BudgetStop("CPU control reserve reached")

    def on_signal(signum, frame):
        nonlocal received_signal
        received_signal = signum
        raise BudgetStop("received signal " + str(signum))

    def read_frozen(rel):
        guard()
        part = Path(rel)
        if part.is_absolute() or ".." in part.parts or rel not in reference_index:
            raise ValueError("unfrozen input")
        path = ROOT / part
        expected = reference_index[rel]
        if file_record(path, ROOT) != expected:
            raise ValueError("input bytes changed: " + rel)
        data = path.read_bytes()
        if len(data)!=expected["bytes"] or hashlib.sha256(data).hexdigest()!=expected["sha256"]:
            raise ValueError("input changed while read: " + rel)
        return data

    class Context:
        def __init__(self):
            self.output_bytes = inventory(OUTPUT)["bytes"]
            self.written = {}
            self.events = 0
        def read(self, rel):
            return read_frozen(rel)
        def write(self, rel, data, control=False):
            if not control:
                guard()
            part=Path(rel)
            if part.is_absolute() or ".." in part.parts or rel in self.written:
                raise ValueError("invalid or repeated output")
            cap=MAX_OUTPUT if control else MAX_OUTPUT-CONTROL_RESERVE
            if len(data)>MAX_FILE or self.output_bytes+len(data)>cap:
                raise BudgetStop("output budget")
            path=OUTPUT/part
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open("xb") as handle:
                handle.write(data);handle.flush();os.fsync(handle.fileno())
            self.output_bytes+=len(data)
            self.written[rel]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
        def write_json(self, rel, value, control=False):
            self.write(rel,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode(),control)
        def read_output(self, rel):
            data=(OUTPUT/rel).read_bytes()
            if {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}!=self.written[rel]:
                raise ValueError("output readback differs")
            return data
        def event(self, kind, value):
            guard()
            data=(json.dumps({"kind":kind,"value":value},sort_keys=True,allow_nan=False)+"\n").encode()
            path=OUTPUT/"EVENTS.jsonl"
            size=path.stat().st_size if path.exists() else 0
            if size+len(data)>MAX_FILE or self.output_bytes+len(data)>MAX_OUTPUT-CONTROL_RESERVE:
                raise BudgetStop("event output budget")
            with path.open("ab") as handle:
                handle.write(data);handle.flush()
                if kind=="stage_end":os.fsync(handle.fileno())
            self.output_bytes+=len(data);self.events+=1


    for sig in (signal.SIGALRM,signal.SIGTERM,signal.SIGINT,signal.SIGXCPU):
        signal.signal(sig,on_signal)
    signal.setitimer(signal.ITIMER_REAL,WALL_SECONDS)
    try:
        resource.setrlimit(resource.RLIMIT_CPU,(CPU_SECONDS,CPU_SECONDS+1))
        resource.setrlimit(resource.RLIMIT_AS,(ADDRESS_SPACE,ADDRESS_SPACE))
        resource.setrlimit(resource.RLIMIT_FSIZE,(MAX_FILE,MAX_FILE))
        before=verify_bundle(args.expected_freeze_sha256,guard)
        freeze=json.loads((ROOT/"EXECUTION_FREEZE.json").read_bytes())
        reference_index={row["path"]:row for row in freeze["files"]}
        probe=warm_runtime()
        runtime=json.loads(read_frozen("runtime/RUNTIME_PINNED_V2.json"))
        runtime_before=verify_runtime(runtime)
        memory={}
        for line in Path("/proc/meminfo").read_text().splitlines():
            fields=line.split()
            if fields[0].rstrip(":") in ("MemAvailable","MemTotal"):
                memory[fields[0].rstrip(":")]=int(fields[1])*1024
        st=os.statvfs(ROOT);disk_free=st.f_bavail*st.f_frsize
        affinity=sorted(os.sched_getaffinity(0));cpu=runtime["selected_cpu"]
        lifecycle=[str(p) for p in ROOT.parent.rglob("*")
                   if p.is_file() and any(x in p.name.upper() for x in
                   ("RETIRED","RETIREMENT","CANCELLED","CANCELED"))]
        if memory.get("MemAvailable",0)<MIN_MEMORY or disk_free<MIN_DISK:
            raise ValueError("fresh memory/disk admission failed")
        if cpu not in affinity or lifecycle:
            raise ValueError("CPU or task lifecycle admission failed")
        outer=cgroup_limits()
        os.sched_setaffinity(0,{cpu})
        admission={"memory":memory,"disk_free_bytes":disk_free,
            "load_average":list(os.getloadavg()),"affinity_before":affinity,
            "selected_cpu":cpu,"effective_affinity":sorted(os.sched_getaffinity(0)),
            "outer_limits":outer,"task_local_lifecycle_markers":lifecycle,
            "no_retired_target_access":True,"snapshot_is_not_resource_reservation":True}
        save_json(OUTPUT/"ADMISSION.json",admission)
        save_json(OUTPUT/"SOURCE_BEFORE.json",before)
        save_json(OUTPUT/"RUNTIME_BEFORE.json",runtime_before)
        save_json(OUTPUT/"START.json",{"experiment_id":ID,"pid":os.getpid(),
            "freeze_sha256":args.expected_freeze_sha256,"single_process":True,
            "cpu_seconds":CPU_SECONDS,"wall_seconds":WALL_SECONDS,
            "address_space_bytes":ADDRESS_SPACE,"output_bytes":MAX_OUTPUT,
            "single_file_bytes":MAX_FILE,"automatic_retry":False,"metadata_probe":probe})
        phase="frozen_module_load"
        qualification_started=True
        kernel=load_frozen_module("online_schur_v1",
                  "source-v2/online_schur_v1.py",read_frozen)
        extension=load_frozen_module("frozen_identical_feature_v2",
                  "source-v2/identical_feature_batch_v2.py",read_frozen)
        if extension.v1 is not kernel or extension._Q is not kernel.Q:
            raise ValueError("extension does not share the single frozen V1 module")
        helpers=load_frozen_module("frozen_online_helper_v1",
                  "reference/qualify_online_v1.py",read_frozen)
        driver=load_frozen_module("frozen_identical_qualification_v2",
                  "source-v2/qualify_identical_v2.py",read_frozen)
        expectations=json.loads(read_frozen("plan/QUALIFICATION_EXPECTATIONS_V2.json"))
        phase="exact_identical_feature_qualification"
        report=driver.run(kernel,extension,helpers,expectations,Context())
        save_json(OUTPUT/"RESULT.json",report)
        if report.get("status")!="passed":
            raise ValueError("qualification did not pass")
        phase="post_source_and_runtime"
        after=verify_bundle(args.expected_freeze_sha256,guard)
        save_json(OUTPUT/"SOURCE_AFTER.json",after)
        runtime_after=verify_runtime(runtime)
        save_json(OUTPUT/"RUNTIME_AFTER.json",runtime_after)
        guard()
    except BaseException as error:
        failure=type(error).__name__+": "+str(error)
        try:
            save_json(OUTPUT/"LAUNCH_EXCEPTION.json",{"phase":phase,
                "type":type(error).__name__,"message":str(error),
                "traceback":traceback.format_exc()},final_control=True)
        except BaseException:
            pass


    finally:
        guard_active=False
        signal.setitimer(signal.ITIMER_REAL,0)
        if after is None:
            try:
                after=verify_bundle(args.expected_freeze_sha256,lambda:None)
                save_json(OUTPUT/"SOURCE_AFTER_FAILURE.json",after,final_control=True)
            except BaseException as error:
                after={"all_equal":False,"error":type(error).__name__+": "+str(error)}
        if runtime_before is not None and runtime_after is None:
            try:
                runtime_after=verify_runtime(runtime)
                save_json(OUTPUT/"RUNTIME_AFTER_FAILURE.json",runtime_after,final_control=True)
            except BaseException as error:
                if failure is None:
                    failure="post-runtime: "+type(error).__name__+": "+str(error)
        elapsed,cpu_elapsed=time.monotonic()-wall0,time.process_time()-cpu0
        usage=resource.getrusage(resource.RUSAGE_SELF)
        if (elapsed>WALL_SECONDS or cpu_elapsed>CPU_SECONDS) and failure is None:
            failure="measured budget exceeded"
        result={"experiment_id":ID,"status":"succeeded" if failure is None else "failed",
            "phase":phase,"failure":failure,"received_signal":received_signal,
            "qualification_started":qualification_started,"native_calls":0,"model_calls":0,
            "new_targets":0,"core_status":report.get("status") if report else None,
            "cpu_seconds_before_final_receipt":cpu_elapsed,
            "wall_seconds_before_final_receipt":elapsed,
            "user_seconds":usage.ru_utime-usage0.ru_utime,
            "system_seconds":usage.ru_stime-usage0.ru_stime,
            "max_rss_kib_linux":usage.ru_maxrss,"source_before":before,"source_after":after,
            "runtime_before_qualified":runtime_before is not None,
            "runtime_after_qualified":runtime_after is not None,
            "freeze_sha256":args.expected_freeze_sha256,"automatic_retry":False,
            "failed_prefixes_retained":True,
            "final_small_control_write_cost":"durable H outer job includes cost after this timestamp"}
        save_json(OUTPUT/"LAUNCH_RESULT.json",result,final_control=True)
        inv=inventory(OUTPUT,hashes=True)
        save_json(OUTPUT/"OUTPUT_MANIFEST.json",{"self_excluded":True,
            "files":inv["files"],"file_count":len(inv["files"]),"bytes":inv["bytes"]},
            final_control=True)
        inventory(OUTPUT)
        print(json.dumps({"status":result["status"],"failure":failure,
            "qualification_started":qualification_started,"native_calls":0,
            "cpu_seconds":cpu_elapsed,"wall_seconds":elapsed,
            "result_sha256":sha(OUTPUT/"LAUNCH_RESULT.json"),
            "manifest_sha256":sha(OUTPUT/"OUTPUT_MANIFEST.json")},sort_keys=True))
    return 0 if failure is None else 1

if __name__=="__main__":
    raise SystemExit(main())
