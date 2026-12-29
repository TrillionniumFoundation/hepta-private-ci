"""Bound one qualification and retain partial journals and every process failure."""
import argparse
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
from runtime import pin,save


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--native',required=True)
    ap.add_argument('--out',required=True)
    ap.add_argument('--prior-native',required=True)
    args=ap.parse_args()
    out=Path(args.out).resolve();out.mkdir(parents=True,exist_ok=False)
    here=Path(__file__).resolve().parent
    image=Path(args.native).resolve()
    build=json.loads((image.parent/'BUILD_RECEIPT.json').read_bytes())
    if (pin(image)!=build['artifacts'][image.name]
            or pin(here/'core.py')!=build['generator']
            or pin(here/'numeric.py')!=build['numeric_specification']
            or pin(here.parent/'native_phi_20261228/core.py')!=build['reused_phi_generator']
            or pin(here.parent/'native_exp_20261228/core.py')!=build['reused_exp_generator']
            or not build['compiler_sources_unchanged']):
        raise ValueError('native image or generator differs from the retained build')
    command=[sys.executable,'-B',str(here/'qualify.py'),'--native',str(image),
             '--sha256',pin(image)['sha256'],'--prior-native',str(Path(args.prior_native).resolve()),'--out',str(out/'qualification')]
    sources={str(p):pin(p) for p in here.iterdir() if p.is_file()}
    save(out/'PROCESS_FREEZE.json',dict(command=command,sources=sources,native=pin(image),
        cpu_seconds=60,wall_seconds=90,memory_bytes=805306368,file_bytes=33554432))
    def limits():
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        resource.setrlimit(resource.RLIMIT_CPU,(60,61))
        resource.setrlimit(resource.RLIMIT_AS,(805306368,805306368))
        resource.setrlimit(resource.RLIMIT_FSIZE,(33554432,33554432))
    started=time.perf_counter();forced=False
    with (out/'stdout.log').open('xb') as so,(out/'stderr.log').open('xb') as se:
        process=subprocess.Popen(command,stdout=so,stderr=se,preexec_fn=limits,start_new_session=True)
        try:
            code=process.wait(timeout=90)
        except subprocess.TimeoutExpired:
            forced=True;os.killpg(process.pid,signal.SIGKILL);code=process.wait()
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    report=dict(exit_code=code,forced_timeout=forced,wall_seconds=time.perf_counter()-started,
        child_cpu_seconds=usage.ru_utime+usage.ru_stime,max_child_RSS_KiB=usage.ru_maxrss,
        stdout=pin(out/'stdout.log'),stderr=pin(out/'stderr.log'),
        sources_unchanged=all(pin(p)==identity for p,identity in sources.items()))
    save(out/'PROCESS.json',report)
    print(json.dumps(report,sort_keys=True))
    return 0 if code==0 and not forced and report['sources_unchanged'] else 1


if __name__=='__main__':
    raise SystemExit(main())
