"""Separate processes and complete per-arm costs for a frozen batch."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time


ARMS = ("zero","observed_pd","paced_pd","parent_compact",
        "budget_constant_horizon","hold","mean","split")
HERE = Path(__file__).resolve().parent


def child():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime+usage.ru_stime


def measure(destination, order):
    env = dict(os.environ, OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
               OPENBLAS_NUM_THREADS="1", PYTHONHASHSEED="0", PYTHONNOUSERSITE="1")
    meta = json.loads((HERE/"cross_lock.json").read_bytes())
    for name,digest in meta["files"].items():
        if hashlib.sha256((HERE/name).read_bytes()).hexdigest() != digest:
            raise RuntimeError("changed code or input")
    destination.mkdir()
    arms = ARMS if order == "forward" else ARMS[::-1]
    for arm in arms:
        cpu, wall = child(), time.monotonic_ns()
        task = subprocess.run([sys.executable,"-B","cross_worker.py",arm,
                               str(destination/arm),"frozen"],
                              env=env,cwd=HERE,capture_output=True,timeout=520)
        ns, cost = time.monotonic_ns()-wall, child()-cpu
        print(arm,task.returncode,ns,cost,flush=True)
        if task.returncode:
            print(task.stderr.decode(errors="replace")[-500:],file=sys.stderr)
            task.check_returncode()
        receipt = dict(wall_ns=ns, cpu_seconds=cost, order=order, arm=arm,
                       report=hashlib.sha256((destination/arm/"report.json").read_bytes()).hexdigest())
        with (destination/arm/"cost.json").open("x") as stream:
            json.dump(receipt,stream,sort_keys=True)


if __name__ == "__main__":
    _,folder,order = sys.argv
    if order not in ("forward","reverse"):
        raise ValueError(order)
    measure(Path(folder).resolve(),order)
