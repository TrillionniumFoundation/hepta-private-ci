"""Measure after exec without importing the model into the measuring parent."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory,TemporaryFile
from time import perf_counter_ns

from lineage_source import check,wire

ORDER=("MWD","MDW","WMD","WDM","DMW","DWM")


def timed(mode,folder,native,root):
    with TemporaryFile() as out,TemporaryFile() as err:
        start=perf_counter_ns()
        with subprocess.Popen([sys.executable,"-B",str(Path(__file__).with_name("archive_probe.py")),
                               mode,folder,native,root],
                              stdout=out,stderr=err,stdin=subprocess.DEVNULL,cwd=folder) as p:
            pid,status,u=os.wait4(p.pid,0)
            wall=perf_counter_ns()-start
            check(pid==p.pid)
            p.returncode=os.waitstatus_to_exitcode(status)
            if p.returncode:
                err.seek(0)
                raise ValueError(err.read().decode(errors="replace")[-1100:])
        out.seek(0)
        x=json.load(out)
    check(x["mode"]==mode)
    meter=dict(user=round(u.ru_utime*1e6),system=round(u.ru_stime*1e6),
               peak=u.ru_maxrss,wall=wall)
    meter["image"]=x.pop("image")
    return x,meter


def measure(sea,ny,native):
    check(all(os.environ[k]=="1" for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")))
    cpu=sorted(os.sched_getaffinity(0))[-1]
    os.sched_setaffinity(0,{cpu})
    native=native.resolve()
    rows=[]
    with TemporaryDirectory() as name:
        base=Path(name).resolve()
        tool=str(Path(__file__).with_name("archive_probe.py"))
        child=subprocess.check_output([sys.executable,"-B",tool,"prepare",base,sea,ny,native])
        roots,expected=json.loads(child)
        dirs={k:base/k for k in ORDER[0]}
        check("numpy" not in sys.modules)
        for order in (*ORDER,*reversed(ORDER)):
            for key in order:
                data,meter=timed(key,dirs[key],native,roots[key])
                check(data==dict(expected[key],refused=0))
                rows.append([key,meter])
    return dict(records=expected,cpu=cpu,runs=rows)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(measure(*map(Path,sys.argv[1:]))))
