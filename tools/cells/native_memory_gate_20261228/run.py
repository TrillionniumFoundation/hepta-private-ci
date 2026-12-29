"""Bounded one-phase worker wrapper; all stdout, stderr, exit codes and costs retained."""
import argparse
import datetime
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('phase',choices=('prepare','build','qualify'))
    ap.add_argument('--receipt-dir',required=True)
    ap.add_argument('--python',default=sys.executable)
    ap.add_argument('worker_args',nargs=argparse.REMAINDER)
    args=ap.parse_args()
    folder=Path(args.receipt_dir).resolve()
    folder.mkdir(parents=True,exist_ok=False)
    worker_args=args.worker_args
    if worker_args and worker_args[0]=='--':worker_args=worker_args[1:]
    command=[args.python,'-B',str(HERE/(args.phase+'.py'))]+worker_args
    limits=dict(cpu_seconds=60,wall_seconds=90,
        address_space_bytes=(2147483648 if args.phase=='prepare' else 805306368),
        file_size_bytes=33554432)
    def limit():
        resource.setrlimit(resource.RLIMIT_CPU,(limits['cpu_seconds'],limits['cpu_seconds']))
        resource.setrlimit(resource.RLIMIT_AS,(limits['address_space_bytes'],limits['address_space_bytes']))
        resource.setrlimit(resource.RLIMIT_FSIZE,(limits['file_size_bytes'],limits['file_size_bytes']))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    started=time.perf_counter()
    created=datetime.datetime.now(datetime.timezone.utc).isoformat()
    old=resource.getrusage(resource.RUSAGE_CHILDREN)
    status='failed';code=None;failure=None
    with (folder/'stdout.txt').open('xb') as stdout,(folder/'stderr.txt').open('xb') as stderr:
        try:
            result=subprocess.run(command,stdout=stdout,stderr=stderr,check=False,
                timeout=limits['wall_seconds'],preexec_fn=limit,
                env={**os.environ,'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'})
            code=result.returncode
            status='passed' if code==0 else 'failed'
        except Exception as error:
            failure=type(error).__name__+': '+str(error)
    elapsed=time.perf_counter()-started
    new=resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt=dict(schema='hepta.native-memory-gate.process-receipt.v1',phase=args.phase,status=status,
        created_utc=created,finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        command=command,limits=limits,exit_code=code,failure=failure,wall_seconds=elapsed,
        child_cpu_user_seconds=new.ru_utime-old.ru_utime,child_cpu_system_seconds=new.ru_stime-old.ru_stime,
        child_max_rss_kib=new.ru_maxrss,automatic_retry=False)
    with (folder/'PROCESS_RECEIPT.json').open('x') as stream:
        json.dump(receipt,stream,sort_keys=True,indent=2);stream.write('\n')
    print(json.dumps(receipt))
    if status!='passed':sys.exit(1)


if __name__=='__main__':
    main()
