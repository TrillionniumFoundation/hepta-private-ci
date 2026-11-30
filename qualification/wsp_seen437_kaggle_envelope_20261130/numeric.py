"""Independent seen-world NumPy2.1.3 admission; original caches keep their old profile."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import signal
import subprocess
import sys
import time

READER_CAP=65536


def digest(raw):return hashlib.sha256(raw).hexdigest()
def cpu():
    a,b=resource.getrusage(resource.RUSAGE_SELF),resource.getrusage(resource.RUSAGE_CHILDREN)
    return a.ru_utime+a.ru_stime+b.ru_utime+b.ru_stime


def pin(path,cap):
    with Path(path).open("rb") as stream:raw=stream.read(cap+1)
    if len(raw)>cap:raise ValueError("numeric source/binary/log cap")
    return dict(bytes=len(raw),sha256=digest(raw))


def sync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def record(path,value):
    raw=json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
    if len(raw)>READER_CAP:raise ValueError("bounded numeric record")
    with Path(path).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    sync_dir(Path(path).parent)


def child_limits():
    # Ordinary child in the existing provider-owned group; no setsid/setpgid.
    resource.setrlimit(resource.RLIMIT_FSIZE,(READER_CAP,READER_CAP))
    resource.setrlimit(resource.RLIMIT_CPU,(10,10))


def compile_reader(source,source_sha256,output,work,budget=lambda:None):
    """One compile attempt. Caller owns the directory and authenticates this module."""
    source=Path(source).resolve();out=Path(output)
    if pin(source,4096)["sha256"]!=source_sha256:raise ValueError("new public reader source changed")
    if any(p.exists() for p in (out,out.with_suffix(".stdout"),out.with_suffix(".stderr"),out.with_suffix(".json"))):
        raise ValueError("new create-only numeric compilation; no retry")
    compiler=shutil.which("cc")
    if compiler is None:raise ValueError("fixed cc unavailable; no alternate compiler or profile")
    compiler=str(Path(compiler).resolve());compiler_pin=pin(compiler,64<<20)
    argv=[compiler,"-std=c11","-shared","-fPIC","-O2","-o",str(out),str(source)]
    started=time.monotonic();before=cpu();result=None;error=None
    work["numeric_compile_attempted"]=work.get("numeric_compile_attempted",0)+1;budget()
    try:
        with out.with_suffix(".stdout").open("xb") as stdout,out.with_suffix(".stderr").open("xb") as stderr:
            try:
                result=subprocess.run(argv,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
                    timeout=30,preexec_fn=child_limits,check=False)
            finally:
                stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
    except BaseException as exc:error=dict(type=type(exc).__name__,message=str(exc)[:1024])
    observed=dict(schema="hepta-new-cloud-reader-compilation-v1",source=pin(source,4096),
        compiler=compiler_pin,compiler_resolved_basename=Path(compiler).name,
        flags=["-std=c11","-shared","-fPIC","-O2"],same_provider_process_group=True,
        leader_returncode=None if result is None else result.returncode,
        waited_cpu_prefix_seconds=cpu()-before,wall_seconds=time.monotonic()-started,error=error,
        all_descendant_cpu_complete="UNVERIFIED; normal trusted compiler waits its children; original provider terminal still required",
        old_reader_reused=False,old_numeric_capsule_reused=False)
    observed["stdout"]=pin(out.with_suffix(".stdout"),READER_CAP) if out.with_suffix(".stdout").exists() else None
    observed["stderr"]=pin(out.with_suffix(".stderr"),READER_CAP) if out.with_suffix(".stderr").exists() else None
    observed["binary"]=pin(out,READER_CAP) if out.exists() else None
    record(out.with_suffix(".json"),observed)
    if error or result is None or result.returncode!=0:raise RuntimeError("reader compile failed; no retry")
    with out.open("rb") as stream:os.fsync(stream.fileno())
    sync_dir(out.parent)
    work["numeric_compile_completed"]=work.get("numeric_compile_completed",0)+1
    budget();return observed


def modes(value):
    if type(value) is not int or not 0<=value<1<<32:raise ValueError("actual unsigned MXCSR word")
    if value&0xe040:raise ValueError("round-to-nearest and gradual underflow required")
    return dict(mxcsr_hex=hex(value),mxcsr_mode_bits=value&0xe040,
        round_to_nearest=True,flush_to_zero=False,denormals_are_zero=False)


def observe(reader,expected_binary,work):
    import numpy as np
    if (np.__version__!="2.1.3" or sys.version_info[:2]!=(3,13) or platform.python_implementation()!="CPython"
            or sys.platform!="linux" or platform.machine()!="x86_64" or not sys.dont_write_bytecode
            or len(os.sched_getaffinity(0))!=1
            or any(os.environ.get(k)!="1" for k in
                ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"))):
        raise ValueError("new independent CPython3.13 single-thread NumPy2.1.3 and no bytecode writes")
    if pin(reader,READER_CAP)!=expected_binary:raise ValueError("new compiled reader identity")
    control=ctypes.CDLL(str(Path(reader).resolve()))
    control.hepta_read_mxcsr.argtypes=[];control.hepta_read_mxcsr.restype=ctypes.c_uint
    def check():
        work["numeric_mode_reads_attempted"]=work.get("numeric_mode_reads_attempted",0)+1
        result=modes(int(control.hepta_read_mxcsr()))
        work["numeric_mode_reads_completed"]=work.get("numeric_mode_reads_completed",0)+1
        return result
    capsule=dict(schema="hepta-seen437-numpy213-capsule-v1",python_version=platform.python_version(),python_executable=pin(Path(sys.executable).resolve(),64<<20),
        numpy_version=np.__version__,numpy_extension=pin(np._core._multiarray_umath.__file__,64<<20),
        cpu_affinity=sorted(os.sched_getaffinity(0)),numeric_reader=expected_binary,
        dispatch=np.lib.introspect.opt_func_info(func_name="^(exp|add|subtract|multiply|divide)$",signature="float64"),
        **check(),scope="Independent seen437 NumPy2.1.3 observation; no original NumPy2.3.5 parity qualification")
    return capsule,check


def same(a,b):return {k:v for k,v in a.items() if k!="mxcsr_hex"}=={k:v for k,v in b.items() if k!="mxcsr_hex"}
