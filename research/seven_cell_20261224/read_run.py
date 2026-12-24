"""Reproduce one non-overlapping batch in a fresh directory from a frozen panel."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from room_data import check,digest,encode
from site_data import read,write
from read_audit import ROOT_PIN

ASSETS=("memory.so","decay_vote.so","decay_update.so","decay_sum.so","decay_term.so",
        "forecast_native.py","mem_pair_native.py")


def run(rust,assets,inputs,out,index):
    check(index in range(4),"batch index")
    tree=Path(rust).resolve(strict=True)
    lab=Path(out).resolve()
    assets,inputs=Path(assets),Path(inputs)
    full=read(inputs/"MANIFEST.json")
    check(digest(encode(full))==ROOT_PIN,"dataset identity")
    lab.mkdir()
    first,end=6*index,6*(index+1)
    for n in range(first,end):
        sub=lab/f"b{n:02}"
        sub.mkdir()
        for f in ASSETS:
            shutil.copyfile(assets/f,sub/f)
        for i in range(10):
            for tag in ("input","0","1"):
                name=f"{i}.{tag}"
                k=f"{sub.name}/{name}"
                data=(inputs/k).read_bytes()
                check(digest(data)==full[k],"input")
                (sub/name).write_bytes(data)
                (sub/name).chmod(0o400)
    env=dict(os.environ,HEPTA_LOOKUP_LAB=str(lab),HEPTA_LOOKUP_FIRST=str(first),HEPTA_LOOKUP_END=str(end))
    log=lab.with_suffix(".log")
    cmd=["just","test","--locked","-p","codex-hepta-agentd","--retries","0","--test-threads","2",
         "--run-ignored","ignored-only","forecast_paired_lookup_qualification"]
    start=time.monotonic_ns()
    with log.open("xb") as f:
        status=subprocess.run(cmd,env=env,cwd=tree,stdout=f,stderr=subprocess.STDOUT).returncode
    write(lab/"BATCH.json",dict(start=first,end=end,elapsed_ns=time.monotonic_ns()-start,status=status,
                               log=digest(log.read_bytes()),mode="public"))
    check(status==0 and len(list(lab.glob("b*/READS.json")))==6,"terminal states")


if __name__=="__main__":
    run(*sys.argv[1:5],int(sys.argv[5]))
