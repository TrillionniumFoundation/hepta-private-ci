"""One bounded public source/algebra qualification; no private inputs."""
from pathlib import Path
import hashlib,json,os,resource,subprocess,sys,time,traceback
ROOT=Path(__file__).resolve().parent
def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def put(path,raw):
    with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
def limited():
    resource.setrlimit(resource.RLIMIT_CPU,(20,21))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
def main():
    t,c=time.monotonic(),time.process_time()
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    p=(ROOT/"PROTOCOL.json").read_bytes();doc=json.loads(p)
    for name,expected in doc["files"].items():
        if pin((ROOT/name).read_bytes())!=expected:raise ValueError("complete source pin "+name)
    put(ROOT/"STARTED.json",(json.dumps({"protocol":pin(p),"attempts":1})+"\n").encode())
    code=None;error=None
    try:
        child=subprocess.run([sys.executable,"-B",str(ROOT/"check_boundaries.py")],
          cwd=ROOT,timeout=30,preexec_fn=limited,capture_output=True,check=False)
        code=child.returncode
        put(ROOT/"CONTROL_STDOUT.log",child.stdout);put(ROOT/"CONTROL_STDERR.log",child.stderr)
    except BaseException as exc:
        error=repr(exc);put(ROOT/"OWNER_ERROR.txt",traceback.format_exc().encode())
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
    wall=time.monotonic()-t
    result_path=ROOT/"CONTROL_RESULT.json";result_pin=None;ok=False
    if result_path.exists():
        raw=result_path.read_bytes();result=json.loads(raw);result_pin=pin(raw)
        ok=(result["status"]=="PASS" and result["groups_run"]==4
          and result["protocol_sha256"]==hashlib.sha256(p).hexdigest()
          and not result["numpy_imported"] and not result["torch_imported"]
          and all(result[k]==0 for k in ("actual_checkpoints_read","actual_model_forwards",
            "actual_candidate_edits","optimizer_steps","new_worlds")))
    receipt={"schema":"scalenet-source-algebra-bounded-owner-v1",
      "status":"QUALIFIED" if ok and code==0 and cpu<=20 and wall<=30 else "FAILED",
      "protocol":pin(p),"child_exit_code":code,"error":error,"result":result_pin,
      "complete_child_cpu_seconds":cpu,"observed_wall_seconds":wall,
      "owner_process_cpu_seconds":time.process_time()-c,
      "cost_gate_pass":cpu<=20 and wall<=30,"scope":"public AST and scalar algebra only",
      "actual_model_calls":0,"private_inputs":False,"automatic_retry":False}
    raw=(json.dumps(receipt,sort_keys=True,separators=(",",":"))+"\n").encode()
    put(ROOT/"OWNER_RECEIPT.json",raw)
    print(raw.decode(),end="");print(json.dumps({"owner_receipt":pin(raw)}))
    return 0 if receipt["status"]=="QUALIFIED" else 1
if __name__=="__main__":raise SystemExit(main())
