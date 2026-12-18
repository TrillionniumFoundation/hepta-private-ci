"""Finite native qualification against an unlimited-integer oracle."""
from pathlib import Path
import argparse,ctypes,gzip,hashlib,json,os,platform,resource,signal,subprocess,sys,time
ROOT=Path(__file__).resolve().parent
def sha(data): return hashlib.sha256(data).hexdigest()
def load_json(path): return json.loads(path.read_text())
def verify_inputs():
    freeze=load_json(ROOT/"freeze.json")
    for name,spec in freeze["files"].items():
        data=(ROOT/name).read_bytes()
        if len(data)!=spec["bytes"] or sha(data)!=spec["sha256"]:
            raise ValueError("Frozen file mismatch: "+name)
    binding=load_json(ROOT/"native_binding.json")
    if binding["raw_core_sha256"]!=freeze["files"]["core.json"]["sha256"]:
        raise ValueError("Native binding has a different raw source")
    library=ROOT/"finalize_bounded_wide.so"
    if sha(library.read_bytes())!=binding["native_sha256"]:
        raise ValueError("Retained native bytes changed")
    return freeze,binding,library
def child_limits():
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(5,5))
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
def open_native(path):
    lib=ctypes.CDLL(str(path))
    fn=lib.finalize_bounded_wide
    fn.argtypes=[ctypes.c_int64,ctypes.c_int64,ctypes.c_int64]
    fn.restype=ctypes.c_int64
    return lib,fn
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--mode",choices=["all","positive","trap"],default="all")
    parser.add_argument("--trap-index",type=int)
    args=parser.parse_args()
    freeze,binding,library=verify_inputs()
    if args.mode=="positive":
        rows=json.loads(gzip.decompress((ROOT/"positive_cases.json.gz").read_bytes()))
        lib,fn=open_native(library)
        begin=time.perf_counter()
        for row in rows:
            a=list(map(int,row["arguments"]))
            # The oracle constructs the mathematical numerator before division.
            numerator=a[0]+a[1]+a[2]*(1<<24)
            oracle=(1 if numerator>=0 else -1)*(abs(numerator)//(1<<24))
            if oracle!=int(row["expected"]): raise ValueError("Oracle fixture mismatch")
            actual=int(fn(*a))
            row["actual"]=str(actual)
            row["passed"]=actual==oracle
        elapsed=time.perf_counter()-begin
        result={"rows":rows,"ctypes_loop_and_oracle_seconds":elapsed,
                "all_passed":all(r["passed"] for r in rows),"count":len(rows)}
        print(json.dumps(result,sort_keys=True,separators=(",",":")),flush=True)
        return 0 if result["all_passed"] else 2
    if args.mode=="trap":
        rows=load_json(ROOT/"trap_cases.json")
        if args.trap_index is None or not 0<=args.trap_index<len(rows): raise ValueError("Bad trap index")
        lib,fn=open_native(library)
        actual=int(fn(*map(int,rows[args.trap_index]["arguments"])))
        print(json.dumps({"unexpected_return":str(actual)}),flush=True)
        return 3
    if platform.machine()!="x86_64" or sys.platform!="linux":
        raise RuntimeError("This frozen ABI campaign requires Linux x86_64")
    started=time.perf_counter()
    cpu0=resource.getrusage(resource.RUSAGE_CHILDREN)
    command=[sys.executable,str(Path(__file__).resolve())]
    positive=subprocess.run(command+["--mode","positive"],capture_output=True,
                            timeout=10,check=False,preexec_fn=child_limits)
    (ROOT/"positive_child.stdout").write_bytes(positive.stdout)
    (ROOT/"positive_child.stderr").write_bytes(positive.stderr)
    if positive.returncode!=0:
        failure={"stage":"positive","returncode":positive.returncode,
                 "stdout_sha256":sha(positive.stdout),"stderr_sha256":sha(positive.stderr)}
        (ROOT/"FAILED.json").write_text(json.dumps(failure,indent=2)+"\n")
        raise RuntimeError("Positive native campaign failed; raw output retained")
    result=json.loads(positive.stdout)
    if result["count"]!=freeze["positive_cases"] or not result["all_passed"]:
        raise RuntimeError("Positive case completion mismatch")
    traps=load_json(ROOT/"trap_cases.json")
    trap_results=[]
    for index,row in enumerate(traps):
        call=subprocess.run(command+["--mode","trap","--trap-index",str(index)],
                            capture_output=True,timeout=10,check=False,preexec_fn=child_limits)
        trap_results.append({"index":index,"arguments":row["arguments"],"returncode":call.returncode,
          "expected_signal":"SIGABRT","passed":call.returncode==-signal.SIGABRT,
          "stdout_bytes":len(call.stdout),"stdout_sha256":sha(call.stdout),
          "stderr_bytes":len(call.stderr),"stderr_sha256":sha(call.stderr)})
    records={"positive":result,"traps":trap_results,"native_sha256":binding["native_sha256"]}
    data=(json.dumps(records,sort_keys=True,separators=(",",":"))+"\n").encode()
    compressed=gzip.compress(data,mtime=0)
    (ROOT/"execution_records.json.gz").write_bytes(compressed)
    cpu1=resource.getrusage(resource.RUSAGE_CHILDREN)
    groups={}
    for row in result["rows"]: groups[row["group"]]=groups.get(row["group"],0)+1
    summary={"schema":"pft-q24-wide-native-result-v1","native_sha256":binding["native_sha256"],
      "raw_core_sha256":binding["raw_core_sha256"],"freeze_sha256":sha((ROOT/"freeze.json").read_bytes()),
      "python":platform.python_version(),"system":platform.system(),"machine":platform.machine(),
      "groups":groups,"positive_passed":result["count"],"positive_expected":freeze["positive_cases"],
      "traps_passed":sum(x["passed"] for x in trap_results),"traps_expected":len(traps),
      "trap_results":trap_results,"all_passed":all(x["passed"] for x in trap_results),
      "positive_child_stdout_sha256":sha(positive.stdout),"positive_child_stderr_sha256":sha(positive.stderr),
      "records":{"path":"execution_records.json.gz","bytes":len(compressed),"sha256":sha(compressed)},
      "campaign_wall_seconds":time.perf_counter()-started,
      "child_cpu_seconds":(cpu1.ru_utime+cpu1.ru_stime)-(cpu0.ru_utime+cpu0.ru_stime),
      "timing_scope":"includes process startup, Python/ctypes/oracle/record handling; not isolated native timing",
      "scope":"One bounded scalar finalizer; finite execution is not whole-language refinement or training"}
    (ROOT/"execution_summary.json").write_text(json.dumps(summary,sort_keys=True,indent=2)+"\n")
    print(json.dumps(summary,sort_keys=True))
    return 0 if summary["all_passed"] else 2
if __name__=="__main__": raise SystemExit(main())

