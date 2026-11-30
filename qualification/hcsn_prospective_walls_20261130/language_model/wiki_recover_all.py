"""Finish all registered fits after host-level interruption, logging every new attempt."""
import argparse
import datetime
import fcntl
import json
import os
from pathlib import Path
import pickletools
import signal
import subprocess
import sys
import time
import zipfile
from wiki_runs import LANES


def current_state(path):
    if not path.is_file():return None
    with zipfile.ZipFile(path) as archive:
        name=next(n for n in archive.namelist() if n.endswith("/data.pkl"))
        ops=iter(pickletools.genops(archive.read(name)))
        scalars={}
        for op,arg,pos in ops:
            if op.name not in ("BINUNICODE","SHORT_BINUNICODE") or arg not in ("updates","seconds"):continue
            for inner,value,_ in ops:
                if inner.name in ("BINPUT","LONG_BINPUT","MEMOIZE"):continue
                if inner.name in ("BININT","BININT1","BININT2","BINFLOAT"):
                    scalars[arg]=value
                break
        return scalars


def available(key):
    with key.open("a") as f:
        try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return False
    return True


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("data",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    basedir=Path(__file__).resolve().parent
    runtime=Path(os.getenv("TMPDIR","/tmp"))/"037661-editing-runtime"/"restart"
    core={job:k for k,lane in enumerate(LANES) for job in lane}
    priority=[(arm,seed) for seed in (17,41,73) for arm in ("hybrid","reference","transformer","physical","lif")]
    log=a.out/"superseding-attempts.jsonl";recent={}
    def record(event):
        with log.open("a") as f:f.write(json.dumps(event,allow_nan=False)+"\n")
    while True:
        missing=[j for j in priority if not (a.out/f"{j[0]}-{j[1]}.json").is_file()]
        if not missing:break
        candidates=[j for j in missing if available(a.out/"worker_locks"/f"{j[0]}-{j[1]}.lock") and
                    time.monotonic()-recent.get(j,-1e8)>45]
        if not candidates:
            time.sleep(3);continue
        arm,seed=candidates[0];addr=(arm,seed);tag=f"{arm}-{seed}";path=a.out/(tag+".json")
        restart=runtime/(tag+".pt")
        cmd=["taskset","-c",str(core[addr]),sys.executable,str(basedir/"wiki_train.py"),
             str(a.data),str(basedir/"receiver.json"),arm,str(seed),str(path)]
        begin=time.monotonic();record({"event":"launch","utc":utc(),"arm":arm,"seed":seed,"checkpoint_before":current_state(restart)})
        with (a.out/f"superseding-{tag}.log").open("a") as output:
            rc=subprocess.run(cmd,stdout=output,stderr=output).returncode
        record({"event":"return","utc":utc(),"arm":arm,"seed":seed,"returncode":rc,
                "elapsed_including_slot_queue":time.monotonic()-begin,"checkpoint_after":current_state(restart)})
        recent[addr]=time.monotonic()
        if rc not in (0,-signal.SIGKILL):
            raise RuntimeError(f"Fit {tag} returned {rc}; inspect its log")
