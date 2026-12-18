"""Once-only bounded execution of the frozen rank-one quadrature audit."""
import datetime
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
NAMES = ("rank_one.py","verify_rank_one.py","DERIVATION_ZH.md","PROTOCOL.json","execute_once.py")


def save(path, value):
    with path.open("x") as stream:
        json.dump(value,stream,ensure_ascii=False,indent=2)
        stream.write("\n")


def identities():
    return {name:dict(bytes=(ROOT/name).stat().st_size,
                      sha256=hashlib.sha256((ROOT/name).read_bytes()).hexdigest())
            for name in NAMES}


def child(output, core_sha):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    os.nice(10)
    resource.setrlimit(resource.RLIMIT_CPU,(60,61))
    resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE,(32*1024**2,32*1024**2))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    actual = dict(cpu_limit=resource.getrlimit(resource.RLIMIT_CPU),
                  address_space_limit=resource.getrlimit(resource.RLIMIT_AS),
                  file_size_limit=resource.getrlimit(resource.RLIMIT_FSIZE),
                  affinity=sorted(os.sched_getaffinity(0)),nice=os.getpriority(os.PRIO_PROCESS,0),
                  isolated=sys.flags.isolated,bytecode_disabled=sys.dont_write_bytecode)
    if len(actual["affinity"])!=1 or actual["nice"]<10 or not actual["isolated"]:
        raise RuntimeError("Resource contract unavailable")
    save(output/"RESOURCE.original.json",actual)
    os.execv(sys.executable,[sys.executable,"-I","-B",str(ROOT/"verify_rank_one.py"),
                            "--core",str(ROOT/"rank_one.py"),"--core-sha256",core_sha,
                            "--output",str(output/"results")])


def main():
    if len(sys.argv)==4 and sys.argv[1]=="--child":
        child(Path(sys.argv[2]),sys.argv[3])
        return 5
    if len(sys.argv)!=2:
        raise ValueError("Supply one fresh output directory")
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=False,exist_ok=False)
    before = identities()
    protocol = json.loads((ROOT/"PROTOCOL.json").read_text())
    for name, expected in protocol["scientific_source_sha256"].items():
        if before[name]["sha256"]!=expected:
            raise ValueError("Frozen scientific identity mismatch: "+name)
    begin = datetime.datetime.now(datetime.timezone.utc).isoformat()
    save(output/"START.original.json",dict(start_utc=begin,source_files=before,
         python=sys.executable,python_version=sys.version,argv=sys.argv,automatic_retry=False,
         mpmath_version=importlib.metadata.version("mpmath")))
    env = os.environ.copy()
    env.update(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",
               NUMEXPR_NUM_THREADS="1",VECLIB_MAXIMUM_THREADS="1")
    start = time.perf_counter()
    timed_out = False
    with (output/"STDOUT.original.txt").open("xb") as out, (output/"STDERR.original.txt").open("xb") as err:
        process = subprocess.Popen([sys.executable,"-I","-B",str(Path(__file__).resolve()),
                                    "--child",str(output),before["rank_one.py"]["sha256"]],
                                   stdout=out,stderr=err,env=env)
        try:
            code = process.wait(timeout=90)
        except subprocess.TimeoutExpired:
            timed_out = True
            process.kill()
            code = process.wait()
    used = resource.getrusage(resource.RUSAGE_CHILDREN)
    after = identities()
    end = dict(end_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),exit_code=code,
               timed_out=timed_out,wall_seconds=time.perf_counter()-start,
               child_cpu_seconds=used.ru_utime+used.ru_stime,peak_rss_bytes=used.ru_maxrss*1024,
               source_files=after,sources_unchanged=before==after,model_forwards=0,
               automatic_retry=False,complete=code==0 and not timed_out and before==after)
    save(output/"END.original.json",end)
    print(json.dumps(end,ensure_ascii=False))
    return 0 if end["complete"] else 4


if __name__=="__main__":
    sys.exit(main())

