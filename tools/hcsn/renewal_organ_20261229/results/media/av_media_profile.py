"""Measure interpreter startup, process and child CPU, and cold wall time."""
from pathlib import Path
import json,resource,subprocess,sys,time
root=Path(__file__).resolve().parent

def cold(files):
    start=time.perf_counter_ns()
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    child=subprocess.run([sys.executable,'-I','-B',root/'av_media_check.py',*files],
          cwd=root,text=True,capture_output=True,timeout=1050)
    elapsed=time.perf_counter_ns()-start
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    if child.returncode:raise SystemExit('media profile failed')
    receipt=json.loads(child.stdout)
    receipt['cold_wall_ns']=elapsed
    receipt['cold_cpu_ns']=round((after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime)*1e9)
    return receipt

if __name__=='__main__':
    files=[str(Path(k).resolve())for k in sys.argv[1:]]
    print(json.dumps(cold(files),sort_keys=True,indent=2))
