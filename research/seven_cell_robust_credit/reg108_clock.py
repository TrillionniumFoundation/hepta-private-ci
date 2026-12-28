"""Measure one Linux child per method from spawn through exit, including imports."""
import os,resource,subprocess,sys,time,json
from pathlib import Path
from reg108_common import ALL,ADAPT,EXTERNAL,digest,check,wire


def budget():
    resource.setrlimit(resource.RLIMIT_CPU,(30,30))


def run():
    check(sys.platform=="linux")
    env=dict(os.environ,OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",
             NUMEXPR_NUM_THREADS="1",BLIS_NUM_THREADS="1",VECLIB_MAXIMUM_THREADS="1")
    receipts={}
    for kind in ALL:
        p=Path("reg108_"+kind+".json")
        with p.open("xb") as dest,Path("reg108_"+kind+".log").open("xb") as err:
            t=time.monotonic_ns()
            child=subprocess.Popen([sys.executable,"-B","reg108_learn.py",kind],
                 stdout=dest,stderr=err,env=env,preexec_fn=budget)
            pid,status,cost=os.wait4(child.pid,0)
            elapsed=time.monotonic_ns()-t
            child.returncode=os.waitstatus_to_exitcode(status)
        check(pid==child.pid)
        record=dict(exit=child.returncode,cpu_us=round((cost.ru_utime+cost.ru_stime)*1000000),
                    rss_kib=cost.ru_maxrss,wall_ns=elapsed,stderr=Path("reg108_"+kind+".log").stat().st_size)
        if not child.returncode:
            result=json.loads(p.read_bytes())
            check(kind==result["method"] and len(result["models"])==9)
            check(p.read_bytes()==wire(result))
            n=3 if kind in ADAPT+EXTERNAL else 1
            trace=[r for v in result["models"] for r in v["trace"]]
            check(len(trace)==72 and all(len(r[5])==n for r in trace))
            record.update(sha=digest(result),size=p.stat().st_size,b_count=sum(r[2] for r in trace)*n,
                          proposals=len(trace)*n,read=sum(r[-1][0]+r[-1][1]+r[-1][2]
                          for r in [m["trace"] for m in result["models"]]),c_count=9*184,
                          fallback=sum(m["fallback"] for m in result["models"]))
        receipts[kind]=record
    return receipts


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
