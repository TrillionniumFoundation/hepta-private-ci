"""One bounded native/compiler and independent Fraction qualification."""
from pathlib import Path
import hashlib, json, os, resource, signal, subprocess, sys, time, traceback
ROOT=Path(__file__).resolve().parent
OUT=ROOT/"execution"
def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def put(name,raw):
    with (OUT/name).open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
def limits():
    resource.setrlimit(resource.RLIMIT_CPU,(60,65))
    resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
def main():
    t,c=time.monotonic(),time.process_time()
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    protocol=(ROOT/"PROTOCOL.json").read_bytes();doc=json.loads(protocol)
    for name,expected in doc["files"].items():
        if pin((ROOT/name).read_bytes())!=expected:raise ValueError("source pin "+name)
    OUT.mkdir(exist_ok=False)
    put("STARTED.json",(json.dumps({"protocol":pin(protocol),"attempt":1})+"\n").encode())
    calls=[];error=None;ok=False;result_pin=None
    env=dict(os.environ,RUSTUP_TOOLCHAIN="1.95.0",CARGO_NET_OFFLINE="true",
             CARGO_TARGET_DIR=str(OUT/"target"),PYTHONDONTWRITEBYTECODE="1")
    def run(name,args):
        remaining=120-(time.monotonic()-t)
        if remaining<=0:raise TimeoutError("whole wall budget")
        proc=subprocess.Popen(args,cwd=ROOT,env=env,stdout=subprocess.PIPE,
              stderr=subprocess.PIPE,start_new_session=True,preexec_fn=limits)
        timed_out=False
        try:stdout,stderr=proc.communicate(timeout=remaining)
        except BaseException:
            timed_out=True
            try:os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            stdout,stderr=proc.communicate()
        put(name+".stdout.txt",stdout);put(name+".stderr.txt",stderr)
        calls.append({"name":name,"returncode":proc.returncode,"timeout_or_interruption":timed_out,
                      "stdout":pin(stdout),"stderr":pin(stderr)})
        if timed_out or proc.returncode!=0:raise RuntimeError("child failed "+name)
        return stdout
    try:
        version=run("RUST_VERSION",["rustc","-Vv"]).decode()
        if not version.startswith("rustc 1.95.0 "):raise ValueError("exact Rust version")
        tests=run("RUST_TESTS",["cargo","test","--offline","--","--test-threads=1"]).decode()
        if "test result: ok. 3 passed; 0 failed;" not in tests:raise ValueError("Rust groups")
        run("RUST_BUILD",["cargo","build","--release","--offline"])
        binary=OUT/"target/release/selector-affine"
        run("FRACTION_CONTROLS",[sys.executable,"-B",str(ROOT/"controls.py"),str(binary)])
        raw=(OUT/"CONTROL_RESULT.json").read_bytes();result=json.loads(raw);result_pin=pin(raw)
        ok=(result["status"]=="PASS" and result["groups_run"]==3
          and result["native_calls"]==8 and result["exact_affine_coordinate_checks"]==192
          and result["positive_native_calls"]==2 and result["negative_native_calls"]==6
          and result["protocol_sha256"]==hashlib.sha256(protocol).hexdigest()
          and not result["numpy_imported"] and not result["torch_imported"]
          and all(result[k]==0 for k in ("actual_checkpoints_read","actual_pooled_rows_read",
            "actual_model_forwards","candidate_quality_evaluations","gradient_updates","new_entropy")))
        for name,expected in doc["files"].items():
            if pin((ROOT/name).read_bytes())!=expected:raise ValueError("source changed "+name)
    except BaseException as exc:
        error=repr(exc);put("OWNER_ERROR.txt",traceback.format_exc().encode())
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
    wall=time.monotonic()-t
    receipt={"schema":"selector-affine-bounded-manufactured-owner-v1",
      "status":"QUALIFIED" if ok and cpu<=90 and wall<=120 and error is None else "FAILED",
      "protocol":pin(protocol),"control_result":result_pin,"error":error,"calls":calls,
      "complete_child_tree_cpu_seconds":cpu,"observed_wall_seconds":wall,
      "owner_process_cpu_seconds":time.process_time()-c,
      "cost_gate_pass":cpu<=90 and wall<=120,"automatic_retry":False,
      "toolchain_installation_cost_included":False,"actual_inputs":False,
      "scope":"native F32 word compiler, synthetic Fraction and wire controls; no actual inference"}
    raw=(json.dumps(receipt,sort_keys=True,separators=(",",":"))+"\n").encode()
    put("OWNER_RECEIPT.json",raw)
    print(raw.decode(),end="");print(json.dumps({"owner_receipt":pin(raw)}))
    return 0 if receipt["status"]=="QUALIFIED" else 1
if __name__=="__main__":raise SystemExit(main())
