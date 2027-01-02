"""One create-only bounded launch; no retries and no historical input or root calls."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parent
FREEZE="16da8b169173013069a61bad8d5ceeebc994ae9f78fc6fbdcc2e574c441ec654"
OUTPUT=ROOT/"actual_16da8b16"
AS_LIMIT=2*1024**3


def identity(path):
    raw=path.read_bytes()
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def write(name,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with (OUTPUT/name).open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())


def main():
    OUTPUT.mkdir(mode=0o700,exist_ok=False)
    if identity(ROOT/"SOURCE_FREEZE.json")["sha256"]!=FREEZE:
        raise ValueError("one fixed reviewed source freeze")
    frozen=json.loads((ROOT/"SOURCE_FREEZE.json").read_bytes())
    paths={name:ROOT/name for name in frozen["files"]}
    paths["SOURCE_FREEZE.json"]=ROOT/"SOURCE_FREEZE.json"
    before={name:identity(path) for name,path in paths.items()}
    for name,pin in frozen["files"].items():
        if before[name]!=pin:
            raise ValueError("source identity before launch: "+name)
    cpus=sorted(os.sched_getaffinity(0))
    if not cpus:
        raise RuntimeError("no allowed CPU")
    cpu=cpus[0]
    argv=[sys.executable,"-I","-B",str(ROOT/"qualify_policy.py"),
        "--freeze-sha256",FREEZE,"--output",str(OUTPUT/"RESULT.json")]
    write("INVOCATION.json",{"argv":argv,"source_freeze_sha256":FREEZE,
        "inner_seconds":60,"outer_seconds":70,"chosen_cpu":cpu,
        "address_space_limit_bytes":AS_LIMIT,"cpu_seconds_limit":65,
        "automatic_retry":False,"runner_identity":identity(Path(__file__))})
    def limits():
        os.sched_setaffinity(0,{cpu})
        resource.setrlimit(resource.RLIMIT_AS,(AS_LIMIT,AS_LIMIT))
        resource.setrlimit(resource.RLIMIT_CPU,(65,65))
    began=time.perf_counter();failure=None;proc=None;code=None
    with (OUTPUT/"stdout.log").open("xb") as stdout,(OUTPUT/"stderr.log").open("xb") as stderr:
        try:
            proc=subprocess.Popen(argv,stdout=stdout,stderr=stderr,
                start_new_session=True,preexec_fn=limits)
            code=proc.wait(timeout=70)
        except BaseException as error:
            failure={"type":type(error).__name__,"message":str(error)}
            if proc is not None and proc.poll() is None:
                os.killpg(proc.pid,signal.SIGKILL)
                code=proc.wait()
    elapsed=time.perf_counter()-began
    after={name:identity(path) for name,path in paths.items()}
    artifacts={p.name:identity(p) for p in OUTPUT.iterdir() if p.is_file()}
    receipt={"schema":"hepta.finite-information-policy-frontier.external-execution.v1",
        "source_freeze_sha256":FREEZE,"returncode":code,"failure":failure,
        "elapsed_seconds":elapsed,"source_before":before,"source_after":after,
        "identities_unchanged":before==after,
        "reaped_child":proc is not None and proc.returncode is not None,
        "cpu_affinity_configured":[cpu],"address_space_limit_bytes":AS_LIMIT,
        "cpu_seconds_limit":65,"artifacts_before_receipt":artifacts,
        "automatic_retry":False,"child_source_has_no_subprocess_or_model_calls":True}
    write("EXECUTION_RECEIPT.json",receipt)
    print(json.dumps({"returncode":code,"failure":failure,"elapsed_seconds":elapsed,
        "identities_unchanged":before==after,"result":artifacts.get("RESULT.json")},sort_keys=True))
    if code!=0 or failure is not None or before!=after:
        raise SystemExit(1)


if __name__=="__main__":
    main()
