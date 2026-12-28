"""Reproduce worker messages using two local subprocesses in an empty results directory."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import time

from histogram_mix import run
from histogram_link import source
from histogram_mix_report import SCOPE,read
from histogram_worker import canonical
from context_histogram import NativeHistogram
from context_checks import Full
from massive_panel import body,require

HERE=Path(__file__).resolve().parent


def first(path,job,deadline):
    while not path.is_file():
        if job.poll() is not None or time.monotonic()>deadline:
            raise RuntimeError("worker stopped or marker late")
        time.sleep(.01)
    return path.read_bytes()


def local(panel,hist,bp,inputs,output):
    panel,hist,bp,inputs=map(lambda p: Path(p).resolve(strict=True),(panel,hist,bp,inputs))
    output=Path(output)
    output.mkdir(mode=0o700)
    here=Path.cwd()
    jobs=[]
    try:
        os.chdir(output)
        end=time.monotonic()+1800
        prior=b"null"
        for i in (0,1):
            name=f"prior{i}.json"
            Path(name).write_bytes(prior)
            proc=subprocess.Popen([sys.executable,"-B",str(HERE/"histogram_worker.py"),str(i),
                                   str(inputs/f"node{i}.json"),str(hist),f"w{i}",name])
            jobs.append(proc)
            prior=first(Path(f"w{i}/first.json"),proc,end)
            row=json.loads(prior)
            require(row["node"]==i and row["scope"]==SCOPE and canonical(row)==prior,"marker")
        bridge=Path("w0/peer.tmp")
        bridge.write_bytes(prior)
        bridge.rename("w0/peer.json")
        for i,job in enumerate(jobs):
            require(job.wait(timeout=max(.01,end-time.monotonic()))==0,"worker process")
            shutil.copyfile(f"w{i}/results.json",f"worker{i}.json")
            shutil.copyfile(f"w{i}/weights.bin",f"model{i}.bin")
        run(source(panel),NativeHistogram(hist),Full(bp))
        Path("histogram_mix_report.json").write_bytes(body(read())+b"\n")
    finally:
        for job in jobs:
            if job.poll() is None:
                job.terminate()
                job.wait()
        os.chdir(here)


if __name__=="__main__":
    local(*sys.argv[1:])
