"""Bound exactly one decision or scoring phase; no automatic transition or retry."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import traceback


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path,value):
    with Path(path).open("x") as stream:
        json.dump(value,stream,indent=2,allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def execute(args):
    args.receipts.mkdir(parents=True,exist_ok=False)
    tick = time.perf_counter()
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    stamp = lambda:datetime.now(timezone.utc).isoformat()
    write(args.receipts/"CLAIM.json",{"phase":args.phase,"utc":stamp(),"no_retry":True,"pid":os.getpid()})
    result = {"complete":False,"fatal":None,"phase":args.phase,"started_utc":stamp(),
              "child_exit_code":None,"timed_out":False,"new_model_calls":0,"fit_calls":0}
    child,bindings = None,{}
    try:
        if sha(args.protocol)!=args.protocol_sha256 or sha(args.binding)!=args.binding_sha256:
            raise ValueError("Exact source protocol and collected-input binding are required")
        config = json.loads(args.protocol.read_text())
        python = config["runtime"]["python_executable"]
        if (platform.python_version()!="3.12.16" or importlib.metadata.version("numpy")!="2.3.5"
                or Path(sys.executable).resolve()!=Path(python).resolve()):
            raise ValueError("The exact registered local reader runtime is required")
        here = Path(__file__).resolve().parent
        bindings = {here/name:digest for name,digest in config["source_sha256"].items()}
        bindings.update({Path(row["path"]):row["sha256"] for row in config["dependencies"].values()})
        bindings[args.protocol]=args.protocol_sha256
        bindings[args.binding]=args.binding_sha256
        input_record=json.loads(args.binding.read_text())
        bindings[Path(input_record["policy_path"])]=config["policy_sha256"]
        if args.phase=="score" and args.seal is not None:
            bindings[args.seal]=args.seal_sha256
        if any(sha(path)!=digest for path,digest in bindings.items()) or args.output.exists():
            raise ValueError("Sources must match and this phase must have a new output namespace")
        if args.phase=="score" and (args.seal is None or args.seal_sha256 is None):
            raise ValueError("There is no automatic transition across the decision seal")
        command = [python,"-B",str(here/("decide_new.py" if args.phase=="decide" else "score_new.py")),
                   "--protocol",str(args.protocol),"--protocol-sha256",args.protocol_sha256,
                   "--binding",str(args.binding),"--binding-sha256",args.binding_sha256,
                   "--output",str(args.output)]
        if args.phase=="score":
            command.extend(["--seal",str(args.seal),"--seal-sha256",args.seal_sha256])
        limits_config = config["runtime"][args.phase]
        wall,cpu = limits_config["outer_wall_seconds"],limits_config["cpu_seconds"]
        environment = dict(os.environ)
        for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS",
                    "NUMEXPR_NUM_THREADS","BLIS_NUM_THREADS","VECLIB_MAXIMUM_THREADS"):
            environment[key]="1"
        environment["PYTHONDONTWRITEBYTECODE"]="1"
        write(args.receipts/"START.json",{"utc":stamp(),"command":command,"source_sha256":{str(p):d for p,d in bindings.items()},
              "protocol_sha256":args.protocol_sha256,"input_binding_sha256":args.binding_sha256,"limits":limits_config})
        def limit():
            resource.setrlimit(resource.RLIMIT_CPU,(cpu,cpu))
            resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
        with (args.receipts/"STDOUT.raw.txt").open("x") as out,(args.receipts/"STDERR.raw.txt").open("x") as err:
            child=subprocess.Popen(command,env=environment,stdout=out,stderr=err,preexec_fn=limit)
            write(args.receipts/"DISPATCH.json",{"utc":stamp(),"pid":child.pid})
            try:
                result["child_exit_code"]=child.wait(timeout=max(0.01,wall-(time.perf_counter()-tick)))
            except subprocess.TimeoutExpired:
                child.kill()
                result["child_exit_code"]=child.wait(timeout=5)
                result["timed_out"]=True
        name="DECISION_RESULT.json" if args.phase=="decide" else "SCORE_RESULT.json"
        produced=json.loads((args.output/name).read_text()) if (args.output/name).exists() else {}
        complete=(produced.get("complete") is True and result["child_exit_code"]==0
                  and not result["timed_out"] and time.perf_counter()-tick<=wall)
        result.update(complete=complete,result_sha256=sha(args.output/name) if produced else None)
    except BaseException:
        result["fatal"]=traceback.format_exc()
    finally:
        if child is not None and child.poll() is None:
            child.kill()
            result["cleanup_exit_code"]=child.wait(timeout=5)
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        unchanged=bool(bindings) and all(p.is_file() and sha(p)==d for p,d in bindings.items())
        result.update(source_unchanged=unchanged,completed_utc=stamp(),wall_seconds=time.perf_counter()-tick,
                      child_user_cpu_seconds=after.ru_utime-usage.ru_utime,
                      child_system_cpu_seconds=after.ru_stime-usage.ru_stime,child_peak_rss_kib=after.ru_maxrss)
        if not unchanged:
            result["complete"]=False
        write(args.receipts/"END.json",result)
    print(json.dumps(result,allow_nan=False),flush=True)
    return 0 if result["complete"] else 4


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--phase",choices=("decide","score"),required=True)
    for name in ("protocol","binding","output","receipts"):
        parser.add_argument("--"+name,type=Path,required=True)
    for name in ("protocol-sha256","binding-sha256"):
        parser.add_argument("--"+name,required=True)
    parser.add_argument("--seal",type=Path)
    parser.add_argument("--seal-sha256")
    raise SystemExit(execute(parser.parse_args()))
