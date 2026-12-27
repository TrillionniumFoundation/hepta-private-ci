"""Five sequential nextest processes per step. Each test owns all active months."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from room_data import check,digest,encode
from site_data import read,write
from read_audit import ROOT_PIN
from read_run import ASSETS

PHASES=("issue","first","fallback","settle","redeliver")
CMD=("just","test","--locked","-p","codex-hepta-agentd","--retries","0","--test-threads","2",
     "--run-ignored","ignored-only","forecast_partition_process_qualification")


def start(assets,inputs,output):
    table=read(inputs/"MANIFEST.json")
    check(len(table)==720 and digest(encode(table))==ROOT_PIN,"fixed input")
    output.mkdir()
    for name in ("state","pins","commands"):
        (output/name).mkdir()
    for n in range(24):
        name=f"b{n:02}"
        sub=output/"state"/name
        sub.mkdir()
        with (output/"pins"/name).open("xb") as f:
            os.fsync(f.fileno())
        for k in ASSETS:
            shutil.copyfile(assets/k,sub/k)
        for i in range(10):
            for k in ("input","0","1"):
                item=f"{i}.{k}"
                data=(inputs/name/item).read_bytes()
                check(digest(data)==table[name+"/"+item],"view")
                with (sub/item).open("xb") as f:
                    f.write(data)
                (sub/item).chmod(0o400)
    for directory in (output/"pins",output):
        fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def run(tree,assets,inputs,out):
    root=Path(out).resolve()
    start(Path(assets),Path(inputs),root)
    env=dict(os.environ,HEPTA_READ_STATE=str(root/"state"),HEPTA_READ_PINS=str(root/"pins"))
    pids=set()
    for i in range(10):
        live=[n for n in range(24) if not (root/"state"/f"b{n:02}"/"STOP").exists()]
        for phase in PHASES:
            name=f"{i}.{phase}"
            base=root/"commands"/name
            log=Path(str(base)+".log")
            t=time.monotonic_ns()
            with log.open("xb") as f:
                status=subprocess.run(CMD,cwd=tree,stdout=f,stderr=subprocess.STDOUT,
                        env=dict(env,HEPTA_READ_PHASE=phase,HEPTA_READ_INDEX=str(i))).returncode
            elapsed=time.monotonic_ns()-t
            meta=dict(index=i,phase=phase,elapsed_ns=elapsed,log=digest(log.read_bytes()),status=status)
            write(str(base)+".json",meta)
            print(name,status,round(elapsed/1e9,3),len(live),flush=True)
            check(status==0,"phase failed")
            report=read(root/"state"/(name+".json"))
            pid=report["pid"]
            check(report==dict(index=i,phase=phase,blocks=live,pid=pid) and
                  type(pid)==int and pid>0 and pid not in pids,"distinct successful processes")
            pids.add(pid)
    check(len(pids)==50,"process count")


if __name__=="__main__":
    run(*sys.argv[1:])
