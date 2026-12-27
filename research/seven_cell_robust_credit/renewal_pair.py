"""Measure both unchanged native qualification scripts with all original gates."""
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time


def check(ok):
    if not ok:
        raise ValueError("qualification receipt mismatch")


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def verify(before,head):
    pin=json.loads(Path(__file__).with_name("renewal_pins.json").read_bytes())
    for f,h in pin["files"].items():
        check(digest(head/f)==h)
    art=head/pin["root"]/"hia_renewal"
    check(sha256(base64.b64decode((art/"renewal.so.base64").read_bytes().strip(),
                                  validate=True)).hexdigest()==pin["elf"])
    name="native_renewal.py"
    old=before/pin["root"]/"hia_renewal"/name
    check(digest(old)==pin["old"])
    return art,{"original":old,"durable":art/name}


def run(before,head,out,variant,first):
    os.umask(0o077)
    check(first in ("original","durable") and variant in ("core","torch"))
    art,paths=verify(before,head)
    out.mkdir()
    stats={}
    keys=["native_calls","native_integer_max_word_error","maximum_state_errors",
          "independent_rk4_affine_max_error","maximum_observed_linear_row_sum",
          "trajectory_sha256","invalid_inputs_rejected_before_ffi","native_sha256",
          "uniform_analytic_state_error_bound"]
    if variant=="torch":
        keys.append("upstream_consumer_comparison")
    for label in sorted(paths,key=lambda k:k!=first):
        folder=out/label
        args=[sys.executable,"-B","-I",paths[label],"--output",folder,"--directory",art]
        if variant=="torch":
            args.extend(["--source-root",head])
        raw=[out/(label+"."+s) for s in ("out","err")]
        def cpu():
            item=resource.getrusage(resource.RUSAGE_CHILDREN)
            return item.ru_utime+item.ru_stime
        with raw[0].open("xb") as stdout,raw[1].open("xb") as stderr:
            t=time.monotonic_ns()
            c=cpu()
            proc=subprocess.run(args,stdout=stdout,stderr=stderr,timeout=2100)
            used=cpu()-c
            wall=time.monotonic_ns()-t
        record=dict(exit=proc.returncode,wall_ns=wall,cpu_us=round(used*1e6),
                    streams=[[p.stat().st_size,digest(p)] for p in raw],
                    files={p.name:[p.stat().st_size,digest(p)] for p in folder.iterdir()})
        with (out/(label+".json")).open("x") as stream:
            json.dump(record,stream,sort_keys=True)
        check(proc.returncode==0 and not (folder/"FAILURE.json").exists())
        report=json.loads((folder/"QUALIFICATION.json").read_bytes())
        check(report==json.loads(raw[0].read_bytes()) and report["passed"] is True)
        check(report["runtime_source_sha256"]==digest(paths[label]))
        check(report["trajectory_sha256"]==digest(folder/"TRAJECTORIES.json"))
        check(report["native_calls"]==(12852 if variant=="torch" else 12544))
        check(report["native_integer_max_word_error"]==0 and report["invalid_inputs_rejected_before_ffi"]==12)
        record["numbers"]={k:report[k] for k in keys}
        stats[label]=record
    check(stats["original"]["numbers"]==stats["durable"]["numbers"])
    verify(before,head)
    return dict(mode=variant,first=first,runs=stats)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:4]),*sys.argv[4:]),sort_keys=True,separators=(",",":")))
