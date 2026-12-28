"""Measure one Linux child per method from spawn through exit, including imports."""
import os,resource,subprocess,sys,time,json
from pathlib import Path
from reg112_base import ALL,ADAPT,OTHER,digest,check,wire


def budget():
    resource.setrlimit(resource.RLIMIT_CPU,(30,30))


def run():
    check(sys.platform=="linux")
    env=dict(os.environ,OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",
             NUMEXPR_NUM_THREADS="1",BLIS_NUM_THREADS="1",VECLIB_MAXIMUM_THREADS="1")
    receipts={}
    for kind in ALL:
        p=Path("reg112_"+kind+".json")
        with p.open("xb") as dest,Path("reg112_"+kind+".log").open("xb") as err:
            t=time.monotonic_ns()
            child=subprocess.Popen([sys.executable,"-B","reg120_train.py",kind,sys.argv[1],sys.argv[2]],
                 stdout=dest,stderr=err,env=env,preexec_fn=budget)
            pid,status,cost=os.wait4(child.pid,0)
            elapsed=time.monotonic_ns()-t
            child.returncode=os.waitstatus_to_exitcode(status)
        check(pid==child.pid)
        record=dict(exit=child.returncode,cpu_us=round((cost.ru_utime+cost.ru_stime)*1000000),
                    rss_kib=cost.ru_maxrss,wall_ns=elapsed,stderr=Path("reg112_"+kind+".log").stat().st_size)
        if not child.returncode:
            result=json.loads(p.read_bytes())
            trace=result["trace"]
            check(kind==result["method"] and len(trace)==6 and p.read_bytes()==wire(result))
            n=3 if kind in ADAPT+OTHER else 1
            check(all(len(r["b"])==n for r in trace))
            record.update(sha=digest(result),size=p.stat().st_size,b_count=6*6*4*n,
                          proposals=6*n,read=126*4*4,c_count=6*70*4,retention_count=16,
                          fits=result["stats"]["fits"],fallback=result["stats"]["fallback"],
                          assignments=109+12*n,native=result["native_calls"],within=record["cpu_us"]<=30_000_000 and
                          record["rss_kib"]<=1572864)
        receipts[kind]=record
    return receipts


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
