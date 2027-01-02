"""One external bounded launch of the already frozen, reviewed chain qualification."""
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
FREEZE="62ddb7402d116187cde92337af206cb7d0dd120bf45b39b86fc86a0ff5f63d50"
SEALED=Path("/workspace/scratch/288d085a0982/ndu-differential-v2-draft/actual_v2_c7674a2d/RESULT.json")
HISTORICAL=Path("/workspace/scratch/288d085a0982/ndu-differential-draft/JVP_QUALIFICATION.json")
OUTPUT=ROOT/"actual_62ddb740"
AS_LIMIT=2*1024**3


def identity(path):
    raw=path.read_bytes()
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def write(name,body):
    raw=(json.dumps(body,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with (OUTPUT/name).open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())


def main():
    OUTPUT.mkdir(mode=0o700,exist_ok=False)
    manifest=json.loads((ROOT/"SOURCE_FREEZE.json").read_text())
    if identity(ROOT/"SOURCE_FREEZE.json")["sha256"]!=FREEZE:
        raise ValueError("explicit final frozen source")
    paths={name:ROOT/name for name in manifest["files"]}
    paths.update(SOURCE_FREEZE=ROOT/"SOURCE_FREEZE.json",sealed_candidate=SEALED,
                 historical_reference=HISTORICAL)
    before={name:identity(path) for name,path in paths.items()}
    for name,pin in manifest["files"].items():
        if before[name]!=pin:raise ValueError("source identity "+name)
    pins=json.loads((ROOT/"BASIS_PINS.json").read_text())
    for name in ("sealed_candidate","historical_reference"):
        if before[name]!=pins[name]:raise ValueError("input identity "+name)
    cpus=sorted(os.sched_getaffinity(0))
    if not cpus:raise RuntimeError("no allowed CPU")
    cpu=cpus[0]
    command=[sys.executable,"-I","-B",str(ROOT/"qualify_chain.py"),
        "--freeze-sha256",FREEZE,"--sealed-candidate",str(SEALED),
        "--historical-reference",str(HISTORICAL),"--output",str(OUTPUT/"RESULT.json")]
    write("INVOCATION.json",dict(argv=command,source_freeze_sha256=FREEZE,
        inner_seconds=60,outer_seconds=70,chosen_cpu=cpu,address_space_limit_bytes=AS_LIMIT,
        automatic_retry=False,runner_identity=identity(Path(__file__))))
    def limits():
        os.sched_setaffinity(0,{cpu})
        resource.setrlimit(resource.RLIMIT_AS,(AS_LIMIT,AS_LIMIT))
    started=time.perf_counter();failure=None;proc=None;code=None
    with (OUTPUT/"stdout.log").open("xb") as stdout,(OUTPUT/"stderr.log").open("xb") as stderr:
        try:
            proc=subprocess.Popen(command,stdout=stdout,stderr=stderr,
                start_new_session=True,preexec_fn=limits)
            code=proc.wait(timeout=70)
        except BaseException as error:
            failure=dict(type=type(error).__name__,message=str(error))
            if proc is not None and proc.poll() is None:
                os.killpg(proc.pid,signal.SIGKILL)
                code=proc.wait()
    elapsed=time.perf_counter()-started
    after={name:identity(path) for name,path in paths.items()}
    artifacts={p.name:identity(p) for p in OUTPUT.iterdir() if p.is_file()}
    receipt=dict(schema="hepta.fixed-policy-chain-interval.external-execution.v1",
        source_freeze_sha256=FREEZE,returncode=code,failure=failure,
        elapsed_seconds=elapsed,source_and_inputs_before=before,
        source_and_inputs_after=after,identities_unchanged=before==after,
        reaped_child=proc is not None and proc.returncode is not None,
        cpu_affinity_configured=[cpu],address_space_limit_bytes=AS_LIMIT,
        artifacts_before_receipt=artifacts,automatic_retry=False)
    write("EXECUTION_RECEIPT.json",receipt)
    print(json.dumps(dict(returncode=code,failure=failure,elapsed_seconds=elapsed,
        identities_unchanged=before==after,result=artifacts.get("RESULT.json")),sort_keys=True))
    if code!=0 or failure is not None or before!=after:raise SystemExit(1)


if __name__=="__main__":
    main()

