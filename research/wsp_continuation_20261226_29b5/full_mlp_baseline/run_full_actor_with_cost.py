"""Capture a fresh child process, including imports; no model or training setup."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--request',type=Path,required=True)
    args=parser.parse_args()
    root=args.root.resolve()
    raw=args.request.read_bytes()
    request=json.loads(raw)
    for name,identity in request['source_pins'].items():
        data=(root/name).read_bytes()
        assert len(data)==identity['bytes'] and hashlib.sha256(data).hexdigest()==identity['sha256']
    output=root/request['output_directory']
    assert not output.exists()
    command=[sys.executable,str(root/'verify_full_actor_train.py')]
    for name,value in request['arguments'].items():
        command.extend(['--'+name.replace('_','-'),value])
    command.extend(['--out',str(output)])
    env=dict(os.environ)
    for name in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:env[name]='1'
    env['PYTHONDONTWRITEBYTECODE']='1'
    def limits():
        resource.setrlimit(resource.RLIMIT_CPU,(250,251))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    begin=time.monotonic()
    child=subprocess.run(command,env=env,cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,preexec_fn=limits,timeout=300)
    wall=time.monotonic()-begin
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    user,system=after.ru_utime-before.ru_utime,after.ru_stime-before.ru_stime
    for name,data in [('FULL_ACTOR_STDOUT.private.log',child.stdout),('FULL_ACTOR_STDERR.private.log',child.stderr)]:
        with (root/name).open('xb') as file:file.write(data)
    receipt={'schema':'hepta.wsp.full-mlp-Actor-process-cost.v1','request_sha256':hashlib.sha256(raw).hexdigest(),
             'exit_code':child.returncode,'CPU_user_seconds':user,'CPU_system_seconds':system,'CPU_total_seconds':user+system,
             'wall_seconds':wall,'RUSAGE_CHILDREN_ru_maxrss_KiB':after.ru_maxrss,
             'stdout_sha256':hashlib.sha256(child.stdout).hexdigest(),'stderr_bytes':len(child.stderr),
             'scope':'one fresh child including imports, frozen checkpoint validation, original full Actor calls and all complete TRAIN PMFs'}
    data=(json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode()
    with (root/'FULL_ACTOR_PROCESS_COST.public.json').open('xb') as file:file.write(data);file.flush();os.fsync(file.fileno())
    print(json.dumps(receipt,sort_keys=True),flush=True)
    if child.returncode:print(child.stderr.decode(errors='replace')[-4000:],flush=True)
    raise SystemExit(child.returncode)


if __name__=='__main__':main()
