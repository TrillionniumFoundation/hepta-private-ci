"""One exclusive actual-study launch; preserve both scientific and execution failure."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_new(path, value):
    with path.open("x") as stream:
        json.dump(value,stream,indent=2,allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--expected-freeze-sha256",required=True)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}",args.source_commit) or not re.fullmatch("[0-9a-f]{64}",args.expected_freeze_sha256):
        raise ValueError("full source and freeze identities required")
    source = Path(__file__).resolve().parent
    freeze_path = source/"SOURCE_FREEZE.json"
    if digest(freeze_path)!=args.expected_freeze_sha256:
        raise ValueError("published source freeze differs")
    freeze = json.loads(freeze_path.read_text())
    protocol = json.loads((source/"PROTOCOL.json").read_text())
    output,model = args.output.resolve(),args.model.resolve()
    if output.exists():
        raise ValueError("scientific output directory must not exist")
    output.parent.mkdir(parents=True,exist_ok=True)
    claim = Path(str(output)+".run_claim.json")
    receipt_path = Path(str(output)+".execution_receipt.json")
    stdout_path,stderr_path = Path(str(output)+".stdout.log"),Path(str(output)+".stderr.log")
    receipt = {"schema":"pft.functional-kl-actual-execution.v1",
        "source_commit":args.source_commit,"source_freeze_sha256":args.expected_freeze_sha256,
        "started_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "model":str(model),"output":str(output),"started":False,"timed_out":False,
        "execution_complete":False,"scientific_success":False,
        "host_cpu_memory_nice_limits_are_coordinator_enforced":protocol["resource_limit"]}
    write_new(claim,receipt)
    started = time.monotonic()
    stdout,stderr = "",""

    def verify():
        if digest(freeze_path)!=args.expected_freeze_sha256:
            raise ValueError("source freeze changed")
        for section,base in (("files",source),("input_files",source),("model",model)):
            for name,sha in freeze[section].items():
                if digest(base/name)!=sha:
                    raise ValueError("bound bytes changed: "+section+"/"+name)

    try:
        verify()
        command = [sys.executable,str(source/"run_actual_model.py"),"--model",str(model),
                   "--output",str(output),"--source-commit",args.source_commit,
                   "--expected-freeze-sha256",args.expected_freeze_sha256]
        receipt.update(command=command,started=True)
        environment = dict(os.environ)
        environment.update(protocol["environment_overrides"])
        try:
            completed = subprocess.run(command,cwd=source,env=environment,text=True,
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False,
                timeout=protocol["resource_limit"]["whole_process_seconds"])
            stdout,stderr = completed.stdout,completed.stderr
            receipt["returncode"] = completed.returncode
        except subprocess.TimeoutExpired as error:
            receipt.update(timed_out=True,returncode=None)
            stdout,stderr = error.stdout or "",error.stderr or ""
            if isinstance(stdout,bytes): stdout=stdout.decode("utf-8",errors="replace")
            if isinstance(stderr,bytes): stderr=stderr.decode("utf-8",errors="replace")
        verify()
        receipt["source_input_model_bytes_unchanged"] = True
        if (output/"RESULTS.json").exists():
            result = json.loads((output/"RESULTS.json").read_text())
            receipt.update(result_sha256=digest(output/"RESULTS.json"),
                           execution_complete=bool(receipt.get("returncode")==0 and result["complete"]),
                           scientific_success=bool(receipt.get("returncode")==0 and result["scientific_success"]),
                           final_parent_restored=result.get("final_parent_restored"),
                           all_candidates_seal_sha256=result.get("all_candidates_seal_sha256"),
                           transfer_members_read=result.get("transfer_members_read"))
    except BaseException as error:
        receipt["error"] = repr(error)
    finally:
        with stdout_path.open("x") as stream:stream.write(stdout)
        with stderr_path.open("x") as stream:stream.write(stderr)
        used = sum(path.stat().st_size for path in output.rglob("*") if path.is_file()) if output.exists() else 0
        used += sum(path.stat().st_size for path in (claim,stdout_path,stderr_path))
        receipt.update(wall_seconds=time.monotonic()-started,output_bytes_before_receipt=used,
                       finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
        receipt["output_budget_passed"] = used+len(json.dumps(receipt).encode())+4096<=protocol["resource_limit"]["output_bytes"]
        if (receipt.get("error") or receipt["timed_out"] or not receipt["output_budget_passed"]
                or not receipt.get("source_input_model_bytes_unchanged")):
            receipt["execution_complete"]=receipt["scientific_success"]=False
        write_new(receipt_path,receipt)
        print(json.dumps(receipt,allow_nan=False),flush=True)
    return 0 if receipt["execution_complete"] else 1


if __name__=="__main__":
    raise SystemExit(main())
