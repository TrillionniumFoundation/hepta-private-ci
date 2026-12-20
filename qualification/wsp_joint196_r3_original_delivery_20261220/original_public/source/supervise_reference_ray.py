"""One bounded r3 process; resource sampling is observational only."""
import argparse
import datetime
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',required=True);parser.add_argument('--protocol-sha256',required=True)
    args=parser.parse_args();root=Path(args.root).resolve()
    with (root/'SUPERVISOR_CLAIM.json').open('x') as handle:
        json.dump({'protocol_sha256':args.protocol_sha256,'attempt':1,
                   'utc':datetime.datetime.now(datetime.timezone.utc).isoformat()},handle)
        handle.flush();os.fsync(handle.fileno())
    env=os.environ.copy()
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS',
                'NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
        env[key]='1'
    began=time.monotonic();samples=0;timed_out=False
    with (root/'EXECUTION.stdout').open('xb') as stdout,(root/'EXECUTION.stderr').open('xb') as stderr,(root/'RESOURCE_SAMPLES.jsonl').open('x') as sample:
        process=subprocess.Popen([sys.executable,'-B',str(root/'source/run_reference_ray.py'),
                                  '--root',str(root),'--protocol-sha256',args.protocol_sha256],
                                 env=env,stdout=stdout,stderr=stderr,start_new_session=True)
        while True:
            remaining=900-(time.monotonic()-began)
            if remaining<=0:
                os.killpg(process.pid,signal.SIGKILL);code=process.wait();timed_out=True;break
            try:
                code=process.wait(timeout=min(10,remaining));break
            except subprocess.TimeoutExpired:
                row={'elapsed_seconds':time.monotonic()-began,'pid':process.pid}
                try:
                    status=Path('/proc')/str(process.pid)/'status'
                    values={}
                    for line in status.read_text().splitlines():
                        if line.startswith(('Name:','State:','VmRSS:','VmHWM:','VmSize:','Threads:')):
                            key,value=line.split(':',1);values[key]=value.strip()
                    row['process_status']=values
                except OSError as exc:row['resource_status_unavailable']=str(exc)
                sample.write(json.dumps(row,sort_keys=True)+'\n');sample.flush();os.fsync(sample.fileno());samples+=1
    receipt={'returncode':code,'timed_out':timed_out,'hard_wall_seconds':900,
             'wall_seconds':time.monotonic()-began,'automatic_retries':0,
             'resource_samples':samples,'result_present':(root/'RESULT.json').is_file(),
             'protocol_sha256':args.protocol_sha256}
    with (root/'TERMINAL.json').open('x') as handle:
        json.dump(receipt,handle,sort_keys=True,indent=2);handle.write('\n')
        handle.flush();os.fsync(handle.fileno())
    print(json.dumps(receipt,sort_keys=True),flush=True)


if __name__=='__main__':main()
