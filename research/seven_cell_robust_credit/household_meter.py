"""Launch an isolated training or serving process per method. Keep timing outside the freeze."""
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

from meter_source import HERE,check,packed


def charge():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round((usage.ru_utime+usage.ru_stime)*10**6)


def measure(root,key,stage,args):
    tag = root/(key+"."+stage)
    report = tag.with_suffix("."+stage+".json")
    cost = tag.with_suffix("."+stage+".time")
    check(not report.exists() and not cost.exists(),"new batch")
    env = dict(os.environ,OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",
               PYTHONHASHSEED="0")
    started = time.perf_counter_ns()
    cpu = charge()
    r = subprocess.run([sys.executable,"-B",*args],cwd=HERE,capture_output=True,env=env,timeout=480)
    delta = charge()-cpu
    elapsed = time.perf_counter_ns()-started
    if r.returncode or r.stderr:
        print(r.stderr.decode(errors="replace")[-530:],file=sys.stderr)
        raise ValueError("trial exit")
    result = json.loads(r.stdout)
    check(packed(result)==r.stdout and result["wave"]==int(key[0]) and result["arm"]==key[1],"run key")
    metrics = dict(cpu_us=delta,wall_ns=elapsed,report=sha256(r.stdout).hexdigest())
    with report.open("xb") as out:
        out.write(r.stdout)
    with cost.open("xb") as out:
        out.write(packed(metrics))
    print(key,stage,metrics["report"],delta,elapsed,flush=True)


def main(root,parts,weekly,native,gepa,host,stage):
    check(host in ("rog","pocket") and stage in ("train","serve","cold"),"schedule")
    check(len(os.sched_getaffinity(0))==1,"single core")
    if stage=="train":
        root.mkdir()
    for wave in range(3):
        order = "GH" if (wave+(host=="pocket"))%2==0 else "HG"
        for arm in order:
            key = str(wave)+arm
            if stage=="train":
                args = ["household_train.py",parts,root/key,str(wave),arm,weekly,native,gepa]
            else:
                args = ["household_service.py",root,parts,weekly,key,stage]
            measure(root,key,stage,args)


if __name__=="__main__":
    os.umask(0o077)
    main(*map(Path,sys.argv[1:6]),*sys.argv[6:])
