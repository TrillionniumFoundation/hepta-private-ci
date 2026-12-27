"""Crash boundaries for the isolated port benchmark. No automatic redispatch."""
import argparse
from collections import Counter
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import bridge
from bridge_cost import HERE, material, worker


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def cut(directory, libraries, at, stop):
    save=bridge.retain
    def instrument(root,name,data):
        if data["index"]==at and name.endswith("return") and stop=="after_call":
            os._exit(72)
        save(root,name,data)
        if data["index"]==at:
            if name.endswith("begin") and stop=="after_begin":
                os._exit(71)
            if name.endswith("return") and stop=="after_return":
                os._exit(73)
    bridge.retain=instrument
    worker(directory,libraries)


def observe(root,reference):
    row=reference[-1]
    target=row["index"]
    begins=list(root.glob("*.begin"))
    replies=list(root.glob("*.return"))
    check(len(begins)==len(reference) and len(replies) in (len(begins)-1,len(begins)),"count")
    for logged in reference:
        idx=logged["index"]
        label=f"{idx:02}"
        header=json.loads((root/(label+".begin")).read_bytes())
        check(header=={k:logged[k] for k in ("index","kernel","before","library")},"wrong request")
        result=root/(label+".return")
        if not result.exists():
            check(idx==target,"hole")
            return "unresolved"
        end=json.loads(result.read_bytes())
        check({k:v for k,v in end.items() if k!="duration_ns"}==
              {k:v for k,v in logged.items() if k!="duration_ns"},"unmatched result")
    return "return_retained_unacknowledged"


def scenario(libs,reference,stop):
    target=reference[-1]["index"]
    with tempfile.TemporaryDirectory() as name:
        root=Path(name)
        proc=subprocess.Popen([sys.executable,"-B",__file__,libs,"--root",root,
                               "--index",str(target),"--stop",stop],
                              stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        # Submit a prefix ending exactly at the chosen crash. No later requests.
        try:
            for row in reference:
                kind,index,payload,expected=material(row)
                proc.stdin.write(json.dumps([kind,index,payload.hex()]).encode()+b"\n")
                proc.stdin.flush()
                got=bytes.fromhex(proc.stdout.readline().decode())
                check(got==(expected if index!=target else b""),"reply")
        finally:
            proc.stdin.close()
            proc.stdout.close()
            exitcode=proc.wait(timeout=15)
        check(exitcode=={"after_begin":71,"after_call":72,"after_return":73}[stop],"child exit")
        def snapshot():
            return {f.name:f.read_bytes() for f in root.iterdir()}
        before=snapshot()
        status=observe(root,reference)
        again=observe(root,reference)
        check(status==again and snapshot()==before,"recovery changed evidence")
        check(status==("return_retained_unacknowledged" if stop=="after_return" else "unresolved"),"status")
        return {"at":target,"kernel":reference[-1]["kernel"],"marker":stop,"observed":status,
                "earlier_replies":target-1,"dispatches_after_exit":0,"files":len(before)}


def study(libs):
    with gzip.open(HERE/"after_worker"/"dual_parent.json.gz") as f:
        calls=json.load(f)["calls"]
    results=[scenario(libs,calls[:i],label) for i in (9,12,20)
             for label in ("after_begin","after_call","after_return")]
    return {"cases":results,"counts":dict(Counter(v["observed"] for v in results)),
            "scope":"instrumented isolated port, retained output does not commit an owner"}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("libs",type=Path)
    p.add_argument("--root",type=Path)
    p.add_argument("--index",type=int)
    p.add_argument("--stop")
    cmd=p.parse_args()
    if cmd.root:
        cut(cmd.root,cmd.libs,cmd.index,cmd.stop)
    else:
        print(json.dumps(study(cmd.libs.resolve()),indent=2,sort_keys=True))
