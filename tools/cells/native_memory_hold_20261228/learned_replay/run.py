"""Bound one learned replay process and preserve failures and source identity."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time


def identity(path):
    raw=Path(path).read_bytes()
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--source',required=True)
    parser.add_argument('--native',required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();out=args.out.resolve();out.mkdir(parents=True,exist_ok=False)
    here=Path(__file__).resolve().parent
    command=[sys.executable,'-B',str(here/'replay.py'),'--source',str(Path(args.source).resolve()),
             '--native',str(Path(args.native).resolve()),'--out',str(out/'replay')]
    source_pins={p.name:identity(p) for p in here.iterdir() if p.is_file()}
    (out/'PROCESS_FREEZE.json').write_text(json.dumps(dict(command=command,sources=source_pins),indent=2)+'\n')
    def limits():
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        resource.setrlimit(resource.RLIMIT_CPU,(60,61))
        resource.setrlimit(resource.RLIMIT_AS,(805306368,805306368))
        resource.setrlimit(resource.RLIMIT_FSIZE,(33554432,33554432))
    start=time.perf_counter();forced=False
    with (out/'stdout.log').open('xb') as so,(out/'stderr.log').open('xb') as se:
        child=subprocess.Popen(command,stdout=so,stderr=se,preexec_fn=limits,start_new_session=True)
        try:
            code=child.wait(timeout=90)
        except subprocess.TimeoutExpired:
            forced=True;os.killpg(child.pid,signal.SIGKILL);code=child.wait()
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    report=dict(exit_code=code,forced_timeout=forced,wall_seconds=time.perf_counter()-start,
        child_cpu_seconds=usage.ru_utime+usage.ru_stime,max_child_RSS_KiB=usage.ru_maxrss,
        stdout=identity(out/'stdout.log'),stderr=identity(out/'stderr.log'),
        sources_unchanged=all(identity(here/name)==pin for name,pin in source_pins.items()))
    (out/'PROCESS.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
    return 0 if code==0 and not forced and report['sources_unchanged'] else 1


if __name__=='__main__':
    raise SystemExit(main())
