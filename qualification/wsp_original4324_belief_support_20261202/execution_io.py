"""Bounded durable process accounting and source/runtime identity, no model API."""
from pathlib import Path
import ctypes
import hashlib
import json
import os
import platform
import resource
import signal
import stat
import subprocess
import sys
import time
from inputs import loads, pin, sha, write_bytes, write_json


def file_hash(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle,"sha256").hexdigest()


def source_capture(root, out):
    raw=(root/"SOURCE_SEAL.json").read_bytes()
    seal=loads(raw)
    assert seal["schema"]=="hepta.original4324.belief-actions.source-seal.v1"
    destination=out/"source";destination.mkdir(mode=0o700)
    captured={}
    write_bytes(destination/"SOURCE_SEAL.json",raw)
    captured["SOURCE_SEAL.json"]={"bytes":len(raw),"sha256":sha(raw)}
    for name,item in seal["files"].items():
        assert Path(name).name==name
        blob=pin(root/name,item["sha256"],item["bytes"])
        write_bytes(destination/name,blob);captured[name]=dict(item)
    required={"proposal.py","qualification.py","execution_io.py","inputs.py","plan_math.py",
              "value_audit.py","DESIGN.md","PROTOCOL.json","lp_program.py","parameter_gates.py"}
    assert required<=set(captured)
    assert not (root/"__pycache__").exists()
    write_json(out/"SOURCE_CAPTURE_MANIFEST.json",captured)
    return seal,captured


def source_changes(root,out,captured):
    changes=[]
    for name,item in captured.items():
        for scope,directory in (("live",root),("captured",out/"source")):
            try:
                if file_hash(directory/name)!=item["sha256"]:
                    changes.append({"name":name,"scope":scope})
            except Exception as error:
                changes.append({"name":name,"scope":scope,"error":repr(error)})
    return changes


def runtime_check(protocol):
    runtime=protocol["runtime"]
    receipt=runtime["receipt"]
    raw=pin(receipt["path"],receipt["sha256"],receipt["bytes"])
    parsed=loads(raw)
    assert parsed["source_commit"]==protocol["runtime_source_commit"]
    assert parsed["source_tree"]==protocol["runtime_source_tree"]
    for name,item in runtime["binaries"].items():
        origin=parsed["binaries"]["original" if name=="full" else name]
        assert all(item[key]==origin[key] for key in ("path","bytes","sha256"))
        assert item["implementation_sha256"]==origin["implementation_identities"]["--implementation-sha256"]
        pin(item["path"],item["sha256"],item["bytes"])
    assert runtime["guard_implementation_sha256"]==parsed["binaries"]["original"]["implementation_identities"]["--guard-implementation-sha256"]
    for key in ("libraries","kernel_boot_id","uname","libc","loader_environment"):
        assert runtime[key]==parsed[key]
    for name,item in parsed["serde"].items():
        assert Path(name).name==name
        pin(Path(receipt["path"]).parent/name,item["sha256"],item["bytes"])
    for item in runtime["libraries"]:
        pin(item["path"],item["sha256"],item["bytes"])
    assert Path("/proc/sys/kernel/random/boot_id").read_text().strip()==runtime["kernel_boot_id"]
    assert list(platform.uname())==runtime["uname"]
    assert list(platform.libc_ver())==runtime["libc"]
    assert sys.byteorder=="little" and ctypes.CDLL(None).fegetround()==0
    for name in ("LD_PRELOAD","LD_LIBRARY_PATH","LD_AUDIT","GLIBC_TUNABLES"):
        assert os.environ.get(name)==runtime["loader_environment"][name]
    for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        assert os.environ.get(name)=="1"
    import numpy as np
    import numpy._core._multiarray_umath as kernel
    python_pin=protocol["python_environment"]
    python=loads(pin(python_pin["path"],python_pin["sha256"],python_pin["bytes"]))
    assert sys.version==python["python_version"] and np.__version__==python["numpy_version"]
    for key,actual_path in (("python_executable",sys.executable),("numpy_init",np.__file__),
                            ("numpy_ufunc_kernel",kernel.__file__)):
        item=python[key]
        assert str(Path(actual_path).resolve())==item["path"]
        pin(item["path"],item["sha256"],item["bytes"])
    assert {k:v for k,v in os.environ.items() if k.startswith("NPY_") }==python["npy_environment"]
    tiny=np.asarray([float.fromhex("0x1p-1022")],dtype="<f8")
    assert int(np.multiply(tiny,np.asarray([0.5],dtype="<f8")).view("<u8")[0])==(1<<51)
    one=np.asarray([1.0],dtype="<f8");half_ulp=np.asarray([2.0**-53],dtype="<f8")
    assert np.add(one,half_ulp).tobytes()==one.tobytes()
    assert np.subtract(-one,half_ulp).tobytes()==(-one).tobytes()
    import importlib
    import scipy
    old_solver_pin=protocol["solver_environment_source"]
    old_solver=loads(pin(old_solver_pin["path"],old_solver_pin["sha256"],old_solver_pin["bytes"]))["runtime"]
    assert sys.version==old_solver["python"] and scipy.__version__==old_solver["scipy"]
    for module_name,expected in old_solver["modules"].items():
        module=importlib.import_module(module_name)
        item=expected["file"]
        assert str(Path(module.__file__).resolve())==item["path"]
        pin(item["path"],item["sha256"],item["bytes"])
        for symbol,value in expected["version_symbols"].items():
            assert str(getattr(module,symbol))==value
    return parsed


def runtime_changes(protocol):
    errors=[]
    try:runtime_check(protocol)
    except Exception as error:errors.append(repr(error))
    return errors


def input_changes(records):
    changes=[]
    for path,item in records.items():
        try:pin(path,item["sha256"],item.get("bytes"))
        except Exception as error:changes.append({"path":str(path),"error":repr(error)})
    return changes


def final_checks(root,out,captured,protocol,records,budget):
    source=source_changes(root,out,captured)
    runtime=runtime_changes(protocol)
    inputs=input_changes(records)
    # Sample the values used by the resource verdict after all identity checks.
    cpu=budget.cpu();wall=budget.wall()
    resource={"passed":not budget.cleanup_unresolved and cpu<=budget.cpu_limit and wall<=budget.wall_limit,
        "cpu_seconds":cpu,"wall_seconds":wall,"cpu_limit_seconds":budget.cpu_limit,
        "wall_limit_seconds":budget.wall_limit,"cleanup_unresolved":budget.cleanup_unresolved}
    return source,runtime,inputs,resource


class Budget:
    def __init__(self,cpu0,child0,wall0,cpu_limit,wall_limit):
        self.cpu0=cpu0;self.child0=child0;self.wall0=wall0
        self.cpu_limit=cpu_limit;self.wall_limit=wall_limit
        self.cleanup_unresolved=False

    def cpu(self):
        child=resource.getrusage(resource.RUSAGE_CHILDREN)
        return time.process_time()-self.cpu0+child.ru_utime+child.ru_stime-self.child0.ru_utime-self.child0.ru_stime

    def wall(self):
        return time.monotonic()-self.wall0

    def check(self):
        if self.cleanup_unresolved:raise RuntimeError("owned process group unresolved; no further request")
        if self.cpu()>self.cpu_limit or self.wall()>self.wall_limit:
            raise TimeoutError("frozen CPU/wall budget exhausted")

    def remaining(self):
        self.check()
        return self.cpu_limit-self.cpu(),self.wall_limit-self.wall()


class Invoker:
    def __init__(self,out,budget,protocol,maximum):
        self.out=out/"native";self.out.mkdir(mode=0o700)
        self.budget=budget;self.protocol=protocol;self.maximum=maximum
        self.attempts=[]

    def invoke(self,label,binary,arguments,request_pins,reserved_counts,timeout_cap,output_cap):
        assert len(self.attempts)<self.maximum and "/" not in label
        cpu_remaining,wall_remaining=self.budget.remaining()
        if min(cpu_remaining,wall_remaining)<=5:
            raise TimeoutError("no remaining reserved cleanup window")
        timeout=min(timeout_cap,cpu_remaining-5,wall_remaining-5)
        command=[binary["path"]]+[str(x) for x in arguments]
        request={"label":label,"ordinal":len(self.attempts)+1,"requested_calls":1,
                 "binary_sha256":binary["sha256"],"command":command,
                 "request_pins":request_pins,"reserved_neural_counts":reserved_counts,
                 "timeout_seconds":timeout,"start_new_session":True,
                 "repeated_attempt":False,"completion_claimed":False,
                 "remaining_cpu_seconds":cpu_remaining,"remaining_wall_seconds":wall_remaining}
        write_json(self.out/(label+".REQUESTED.json"),request)
        self.attempts.append({"label":label,"requested":True,"launched":False})
        attempt=self.attempts[-1]
        before=resource.getrusage(resource.RUSAGE_CHILDREN);wall=time.monotonic()
        stdout=self.out/(label+".stdout");stderr=self.out/(label+".stderr")
        process=None;error=None;returncode=None
        cleanup={"requested":False,"leader_reaped":False,"group_absent":None,"error":None}
        try:
            with stdout.open("xb") as so,stderr.open("xb") as se:
                try:
                    process=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=so,stderr=se,
                                             env=dict(os.environ),start_new_session=True)
                    attempt["launched"]=True
                    returncode=process.wait(timeout=timeout)
                    if returncode != 0:raise RuntimeError("native child returned "+str(returncode))
                except BaseException as exception:
                    error=repr(exception)
                    if process is not None:
                        cleanup["requested"]=True
                        deadline=min(time.monotonic()+5,self.budget.wall0+self.budget.wall_limit)
                        try:
                            try:os.killpg(process.pid,signal.SIGKILL)
                            except ProcessLookupError:pass
                            process.wait(timeout=max(0.001,deadline-time.monotonic()))
                            cleanup["leader_reaped"]=True
                            while True:
                                try:os.killpg(process.pid,0)
                                except ProcessLookupError:
                                    cleanup["group_absent"]=True
                                    break
                                if time.monotonic()>=deadline:break
                                time.sleep(min(0.02,max(0,deadline-time.monotonic())))
                        except BaseException as cleanup_error:
                            cleanup["error"]=repr(cleanup_error)
                        if cleanup["group_absent"] is not True:self.budget.cleanup_unresolved=True
                finally:
                    so.flush();os.fsync(so.fileno());se.flush();os.fsync(se.fileno())
        except BaseException as exception:
            error=repr(exception)
            if process is not None and process.poll() is None:self.budget.cleanup_unresolved=True
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        attempt.update({"returncode":returncode,"error":error,"cleanup":cleanup,
            "wall_seconds":time.monotonic()-wall,
            "child_cpu_seconds":after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime})
        for name,path in (("stdout",stdout),("stderr",stderr)):
            if path.exists():
                attempt[name]={"bytes":path.stat().st_size,"sha256":file_hash(path),"path":str(path)}
        write_json(self.out/(label+".RECEIPT.json"),attempt)
        if error is not None or returncode!=0:
            raise RuntimeError("native attempt failed; partial primitive counts require prefix review: "+label)
        assert attempt["stdout"]["bytes"]<=output_cap and attempt["stderr"]["bytes"]<=1024*1024
        self.budget.check()
        return stdout

    def persist(self):
        write_json(self.out/"ATTEMPTS.json",self.attempts)


def final_manifest(out):
    records={str(path.relative_to(out)):{"bytes":path.stat().st_size,"sha256":file_hash(path)}
             for path in sorted(out.rglob("*")) if path.is_file() and path.name!="MANIFEST.json"}
    write_json(out/"MANIFEST.json",records)
    return records
