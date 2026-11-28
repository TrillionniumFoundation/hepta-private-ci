"""Advance both follow-ups at the actual training/verification file events on Linux."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

KEYS = [f"{arm}-{seed}" for arm in ("stationary","irreversible","returning","lif","sdpa") for seed in (137,311,557)]
RUNGS = {"epoch1","time120","time900","time2600"}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def original_ready(run):
    return all((run/key/"progress.json").is_file() and
               RUNGS.issubset(json.loads((run/key/"progress.json").read_text())["history"]) for key in KEYS)


def sealed(run):
    return all((run/name).is_file() for name in (
        "seal.json","terminal.json","verification.json","strict_verification.json"))


def main(code,data,cal_script,swap_script,cal,swap):
    run=code/"run"
    cal.mkdir(parents=True,exist_ok=True)
    # Queue events before examining readiness so publication during a check is observed.
    libc=ctypes.CDLL(None,use_errno=True)
    fd=libc.inotify_init1(os.O_CLOEXEC)
    if fd<0:
        raise OSError(ctypes.get_errno(),"inotify_init1")
    events=0x00000008|0x00000080|0x00000100
    for directory in [run]+[run/k for k in KEYS]:
        if libc.inotify_add_watch(fd,os.fsencode(directory),events)<0:
            raise OSError(ctypes.get_errno(),str(directory))
    try:
        while not original_ready(run):
            os.read(fd,65536)
        print("all 60 development endpoints available",flush=True)
        subprocess.run([sys.executable,str(cal_script),str(run),str(data/"data/data.npz"),str(cal),"development"],check=True)
        while not sealed(run):
            os.read(fd,65536)
    finally:
        os.close(fd)
    print("original independent verification available",flush=True)
    subprocess.run([sys.executable,str(cal_script),str(run),str(data/"data/data.npz"),str(cal),"held"],check=True)
    subprocess.run([sys.executable,str(swap_script),str(code),str(data),str(swap),"held"],check=True)
    receipts={str(p):digest(p) for p in (run/"seal.json",run/"terminal.json",run/"strict_verification.json",
              cal/"frozen_temperatures.json",cal/"held.json",swap/"held"/"pairs.npz",swap/"held"/"summary.json",swap/"held"/"progress.json")}
    out=cal/"followup_terminal.json"
    t=out.with_suffix(".partial")
    t.write_text(json.dumps({"utc":time.time(),"sha256":receipts},indent=2)+"\n")
    t.replace(out)
    print("completed calibrated recognition and crossed audiovisual held studies",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for arg in ("code","data","cal_script","swap_script","cal","swap"):
        p.add_argument(arg,type=Path)
    a=p.parse_args()
    main(a.code,a.data,a.cal_script,a.swap_script,a.cal,a.swap)
