import os,resource,time,signal
os.sched_setaffinity(0,{0})
resource.setrlimit(resource.RLIMIT_AS,(128*1024**2,128*1024**2))
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.setitimer(signal.ITIMER_REAL,20.0,0)
import hashlib,json,sys,uuid,urllib.request,traceback
from pathlib import Path
begin=time.monotonic()
expected=[{"name":"R13_SAVED_COMPILE_V1.zip","bytes":401661,"sha256":"d95017986cd15285500a0c43d6d78abb18277a23acda2605b0a3aa2422f088e7"},{"name":"fields/PROPOSED_F64.bin","bytes":16,"sha256":"852d902b8605b7815e102d39e2f988ba906aea358bce8d2369a49d069d69083b"},{"name":"fields/PROPOSED_F32.bin","bytes":8,"sha256":"fe67cce0e4d6433e7f2a183c46861b55c4e38fd933081d39a75cfcbec70b34c0"},{"name":"fields/QUALIFIED_F64.bin","bytes":16,"sha256":"852d902b8605b7815e102d39e2f988ba906aea358bce8d2369a49d069d69083b"},{"name":"fields/QUALIFIED_F32.bin","bytes":8,"sha256":"fe67cce0e4d6433e7f2a183c46861b55c4e38fd933081d39a75cfcbec70b34c0"}]
commit="01fb79caddaa509586652b002046642ca4e55218"
base="https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"+commit+"/tools/hcsn/joint_rate_fano_compile_20261231_r13/run_v1/"
out=Path("/home/qian-qi/work/hcsn-audit-3c210f35677b/r13-package-build-20261231-v1/GIT_BINARY_READBACK.json")
if out.exists(): raise RuntimeError("Original readback exists; recover it")
record=dict(execution_id=str(uuid.uuid4()),commit=commit,accepted=False,reads_attempted=0,reads_completed=0,files=[],new_ODE=0,compiler_calls=0)
try:
    for item in expected:
        row=dict(item,status="started");record["files"].append(row);record["reads_attempted"]+=1
        with urllib.request.urlopen(base+item["name"],timeout=8) as response:
            raw=response.read(item["bytes"]+1)
            if response.read(1): raise ValueError("Unexpected trailing bytes")
        row.update(actual_bytes=len(raw),actual_sha256=hashlib.sha256(raw).hexdigest())
        if len(raw)!=item["bytes"] or row["actual_sha256"]!=item["sha256"]: raise ValueError("Binary byte identity")
        if len(raw)<=32: row["actual_hex"]=raw.hex()
        row["status"]="verified";record["reads_completed"]+=1
    record["accepted"]=record["reads_completed"]==5
except BaseException as error:
    record["failure"]=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
record.update(seconds=time.monotonic()-begin,affinity=sorted(os.sched_getaffinity(0)),rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),python=sys.version)
data=(json.dumps(record,indent=2)+"\n").encode()
with out.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
if out.read_bytes()!=data:raise RuntimeError("Receipt readback")
print(data.decode(),end="")
raise SystemExit(0 if record["accepted"] else 1)
