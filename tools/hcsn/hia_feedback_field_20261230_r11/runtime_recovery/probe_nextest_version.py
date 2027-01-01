"""Unwrap the pinned nextest archive and exec only its version command."""
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import tarfile
import time

BASE=Path.home()/"work/hcsn-audit-3c210f35677b/process_record_observer_ee6104_v1"
ARCHIVE=BASE/"nextest_0137_transfer_v1.tar.gz"
EXPECTED="38fd6275e111b200bbbed1bd2ae91cbb0d7edd28504879875cff2b3d96f3f311"
OUT=BASE/"pocket4_nextest_version_v1"
OUT.mkdir(exist_ok=False)
began=time.monotonic()
record={"schema":"hepta.hcsn.observer.nextest-version-input.v1","input_verified":False,
        "archive_sha256":EXPECTED,"archive_unwraps":0,"version_exec_attempted":False,
        "version_passed":None,"compiler_calls":0,"fixture_test_calls":0,"qualification_launches":0,
        "deployments":0,"science_or_hia_replays":0,"failures":[]}
def save():
    (OUT/"INPUT_RECEIPT.json").write_text(json.dumps(record,indent=2)+"\n")
def deadline(_sig,_frame):
    raise TimeoutError("Fixed 15 second nextest input-preparation limit")
try:
    unified=[line.split(":",2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines() if line.startswith("0::")]
    if len(unified)!=1:raise RuntimeError("Unified cgroup unavailable")
    cg=Path("/sys/fs/cgroup")/unified[0].lstrip("/")
    memory=(cg/"memory.max").read_text().strip()
    cpu=(cg/"cpu.max").read_text().split()
    record["actual"]={"memory_max":memory,"cpu_max":cpu,"affinity":sorted(os.sched_getaffinity(0))}
    if memory!="536870912" or len(cpu)!=2 or not all(x.isdigit() for x in cpu) or int(cpu[0])!=int(cpu[1]) or int(cpu[0])<=0 or record["actual"]["affinity"]!=[1]:
        raise RuntimeError("Actual version-probe resource contract differs")
    record["disk_free_before"]=shutil.disk_usage(BASE).free
    if record["disk_free_before"]<6442450944:raise RuntimeError("Unchanged 6 GiB disk gate")
    if ARCHIVE.is_symlink():raise ValueError("Real frozen archive required")
    raw=ARCHIVE.read_bytes()
    if len(raw)!=11729134 or hashlib.sha256(raw).hexdigest()!=EXPECTED:
        raise ValueError("Exact frozen nextest archive differs")
    signal.signal(signal.SIGALRM,deadline)
    remaining=15-(time.monotonic()-began)
    if remaining<=0:raise TimeoutError("Input preparation already exceeded its 15 second inner budget")
    signal.setitimer(signal.ITIMER_REAL,remaining)
    with tarfile.open(ARCHIVE,mode="r:gz") as tf:
        members=[m for m in tf.getmembers() if m.isfile() and m.name.rsplit("/",1)[-1]=="cargo-nextest"]
        if len(members)!=1 or not 1<=members[0].size<=67108864:
            raise ValueError("Unique bounded nextest binary required")
        with tf.extractfile(members[0]) as stream:
            data=stream.read(members[0].size+1)
        if len(data)!=members[0].size:raise ValueError("Exact nextest binary size")
    binary=OUT/"cargo-nextest"
    with binary.open("xb") as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    binary.chmod(0o700)
    record["binary"]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
    record["archive_unwraps"]=1
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()!=EXPECTED:
        raise ValueError("Archive changed after unwrap")
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    record["input_verified"]=True
    record["version_exec_attempted"]=True
    record["input_preparation_seconds"]=time.monotonic()-began
    record["version_argv"]=["cargo-nextest","--version"]
    record["lifecycle"]="exec replaces this same supervised process; H authoritative terminal and stdout determine version compatibility"
    save();print(json.dumps(record),flush=True)
    # The kernel preserves the real-time alarm across exec and resets its caught
    # handler to the default. The independent H supervisor has an outer 20 s bound.
    os.execv(str(binary),[str(binary),"--version"])
except BaseException as exc:
    signal.setitimer(signal.ITIMER_REAL,0)
    record["failures"].append({"type":type(exc).__name__,"message":str(exc)})
    record["elapsed_seconds"]=time.monotonic()-began
    save();print(json.dumps(record),flush=True)
    raise SystemExit(1)
