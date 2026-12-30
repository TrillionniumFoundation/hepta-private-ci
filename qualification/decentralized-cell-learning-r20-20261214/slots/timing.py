"""Run chosen Python entry points separately, recording Linux CPU and peak resident set."""
import argparse, json, os, sys, time
from pathlib import Path
P=Path(__file__).resolve().parent

def measure(entry,argv):
    start=time.perf_counter()
    pid=os.fork()
    if not pid:
        os.dup2(2,1)
        os.execv(sys.executable,[sys.executable,'-B',str(P/entry),*argv])
    _,status,r=os.wait4(pid,0)
    assert status==0
    return dict(cpu_seconds=round(r.ru_utime+r.ru_stime,6),
                wall_seconds=round(time.perf_counter()-start,6),rss_kib=r.ru_maxrss)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    pa=argparse.ArgumentParser()
    pa.add_argument('--archive',required=True)
    pa.add_argument('--work',required=True)
    pa.add_argument('--index')
    args=pa.parse_args()
    flags=['--work',args.work,'--archive',args.archive,'--verify']
    if args.index:flags+=['--index',args.index]
    results={}
    for entry in ['train.py','prove.py','integer.py']:
        argv=['--work',args.work,'--verify'] if entry=='integer.py' else flags
        results[entry]=measure(entry,argv)
        print(json.dumps(results[entry]),file=sys.stderr,flush=True)
    print(json.dumps(results,indent=2,sort_keys=True))
