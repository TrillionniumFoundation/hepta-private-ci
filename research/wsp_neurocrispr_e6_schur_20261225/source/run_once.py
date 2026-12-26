"""Create-only local dispatch fence for one frozen, isolated Schur study."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent


def pin(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def save(name, value):
    data = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    with (ROOT/name).open('xb') as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)


def main():
    source = (ROOT/'SOURCE_FREEZE.json').read_bytes(); frozen = json.loads(source)
    for name, expected in frozen['sources'].items():
        if pin((ROOT/name).read_bytes()) != expected:
            raise ValueError('frozen source changed')
    if (ROOT/'run').exists():
        raise FileExistsError('science output already exists; no replay')
    v = os.statvfs(ROOT)
    if v.f_bavail*v.f_frsize < 32*1024**2:
        raise OSError('at least 32 MiB free before unique dispatch')
    affinity = sorted(os.sched_getaffinity(0)); chosen = affinity[0]
    env = os.environ.copy()
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
        env[key]='1'
    env['PYTHONDONTWRITEBYTECODE']='1'
    command = [sys.executable,'-B',str(ROOT/'study.py')]
    intent = {'schema':'hepta-e6-schur-local-dispatch-v1','request_id':'wsp25-7b12-e6-schur-v1',
              'source_freeze':pin(source),'command':command,'CPU_affinity':[chosen],
              'outer_wall_seconds':210,'child_CPU_soft_hard':[150,160],
              'child_wall_seconds':190,'child_AS_bytes':2<<30,
              'scientific_dispatch_bound':[0,1],'automatic_retry':False,
              'boot_id':Path('/proc/sys/kernel/random/boot_id').read_text().strip()}
    save('RUN_INTENT.json',intent)
    cpu,wall=time.process_time(),time.monotonic();before=resource.getrusage(resource.RUSAGE_CHILDREN)
    outcome={'schema':'hepta-e6-schur-execution-v1','complete':False,'source_freeze':pin(source)}
    def isolate():
        os.sched_setaffinity(0,{chosen});os.nice(10)
    with (ROOT/'stdout.log').open('xb') as out,(ROOT/'stderr.log').open('xb') as err:
        child=subprocess.Popen(command,cwd=ROOT,env=env,stdout=out,stderr=err,preexec_fn=isolate)
        save('PROCESS_STARTED.json',{'pid':child.pid,'request_id':intent['request_id'],'boot_id':intent['boot_id']})
        try:
            outcome['returncode']=child.wait(timeout=210)
        except subprocess.TimeoutExpired:
            outcome['outer_timeout']=True;child.kill();outcome['returncode']=child.wait()
        out.flush();os.fsync(out.fileno());err.flush();os.fsync(err.fileno())
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    outcome.update(outer_CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-wall,
                   child_lifecycle_CPU_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime)
    p=ROOT/'run/RESULT.json'
    if p.is_file():
        raw=p.read_bytes();result=json.loads(raw);outcome['result']=pin(raw)
        outcome['complete']=outcome['returncode']==0 and result['completed'] is True
        outcome['observed_counts']=result.get('counts')
    outcome['logs']={name:pin((ROOT/name).read_bytes()) for name in ('stdout.log','stderr.log')}
    save('EXECUTION_RECEIPT.json',outcome)
    print(json.dumps(outcome,sort_keys=True))


if __name__=='__main__':
    main()
