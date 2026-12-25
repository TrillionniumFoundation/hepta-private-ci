"""Single task-owned route for the frozen standard-library science entry."""
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'run_rog_v1'
FILES=(['PROPOSAL.policy','PRICE.policy','INITIAL.policy','DECISIONS.private.bin']
       +['VALUES_PART%d.private.bin'%i for i in range(2)]
       +['INITIAL_VALUES_PART%d.private.bin'%i for i in range(2)]
       +['PMF_L%d_PART%d.private.bin'%(law,i) for law in range(2) for i in range(4)]
       +['CDF_%s_PART%d.private.bin'%(kind,i) for kind in ('CONT','Q48') for i in range(4)]
       +['QUALIFICATION.json','INPUT_BINDING.json'])

def pin(b):
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def sync(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def save(p,d):
    with p.open('x') as f:
        json.dump(d,f,sort_keys=True,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
    os.chmod(p,0o600);sync(p.parent)

def main():
    if len(sys.argv)!=3:raise ValueError('FREEZE_AND_AUTHORITY_PINS_REQUIRED')
    raw=(ROOT/'SOURCE_FREEZE.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sys.argv[1]:raise ValueError('SOURCE_FREEZE_PIN')
    for row in json.loads(raw)['files']:
        if pin((ROOT/row['file']).read_bytes())!={k:row[k] for k in ('bytes','sha256')}:
            raise ValueError('SOURCE_FILE_PIN')
    ar=(ROOT/'EXECUTION_AUTHORITY.json').read_bytes()
    if hashlib.sha256(ar).hexdigest()!=sys.argv[2]:raise ValueError('AUTHORITY_PIN')
    authority=json.loads(ar)
    if authority['source_freeze_sha256']!=sys.argv[1] or authority['request_id']!='wsp25-7b12-known-law-bellman-support-v1':
        raise ValueError('AUTHORITY_SCOPE')
    if shutil.disk_usage(ROOT).free<128*1024**2:raise ValueError('DISK_RESERVE')
    OUT.mkdir(mode=0o700);work=OUT/'work';work.mkdir(mode=0o700)
    inputs=OUT/'inputs';inputs.mkdir(mode=0o700)
    body=(ROOT/'BELL_INPUTS.private.zip').read_bytes()
    with (inputs/'BELL_INPUTS.private.zip').open('xb') as f:f.write(body);f.flush();os.fsync(f.fileno())
    os.chmod(inputs/'BELL_INPUTS.private.zip',0o600)
    for p in (inputs,work,OUT,ROOT):sync(p)
    save(OUT/'RUN_INTENT.json',{'request_id':authority['request_id'],
        'source_freeze_sha256':sys.argv[1],'execution_authority':pin(ar),
        'source':pin((ROOT/'SOURCE.py').read_bytes()),'private_input':pin(body),
        'backend':authority['backend'],'source_reviews':authority['source_reviews'],
        'readiness_receipts':authority['readiness_receipts'],'CPU_soft_hard_seconds':[30,35],
        'child_wall_seconds':45,'child_dispatch_count':None,'child_dispatch_interval':[0,1],
        'automatic_retry':False})
    before=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.monotonic()
    result={'completed':False,'child_dispatch_count':None,'child_dispatch_interval':[0,1],
            'source_freeze_sha256':sys.argv[1],'execution_authority_sha256':sys.argv[2]}
    child=None;attempted=False
    try:
        with (OUT/'stdout.log').open('xb') as stdout,(OUT/'stderr.log').open('xb') as stderr:
            attempted=True
            child=subprocess.Popen([sys.executable,'-B',str(ROOT/'SOURCE.py')],cwd=work,stdout=stdout,stderr=stderr)
            result.update(child_dispatch_count=1,child_dispatch_interval=[1,1])
            save(OUT/'DISPATCH_RECEIPT.json',{'PID':child.pid,'child_dispatch_count':1})
            try:code=child.wait(timeout=45)
            except subprocess.TimeoutExpired:
                result['timeout']=True;child.kill();code=child.wait()
            result.update(returncode=code,termination_confirmed=True)
            stdout.flush();os.fsync(stdout.fileno());stderr.flush();os.fsync(stderr.fileno());sync(OUT)
        a,b=(work/'RESULT.json').read_bytes(),(work/'SUMMARY.json').read_bytes()
        science=json.loads(a)
        completed=code==0 and a==b and science.get('completed') is True
        if completed:
            if set(science['artifact_manifest'])!=set(FILES):raise ValueError('ARTIFACT_SET')
            for name,meta in science['artifact_manifest'].items():
                if pin((work/name).read_bytes())!={k:meta[k] for k in ('bytes','sha256')}:
                    raise ValueError('ARTIFACT_PIN')
        result.update(completed=completed,result=pin(a))
    except BaseException as error:
        result['failure']={'type':type(error).__name__,'message':str(error)[:500]}
        if child is not None:
            try:
                if child.poll() is None:child.kill()
                result.update(returncode=child.wait(timeout=5),termination_confirmed=True)
            except BaseException:result['termination_confirmed']=False
        if not attempted:result.update(child_dispatch_count=0,child_dispatch_interval=[0,0])
    finally:
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(child_CPU_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
            wall_seconds=time.monotonic()-start,peak_child_RSS_bytes=after.ru_maxrss*1024,automatic_retry=False)
        save(OUT/'EXECUTION_RECEIPT.json',result)
    print(json.dumps(result,sort_keys=True),flush=True)
    return 0 if result['completed'] else 1

if __name__=='__main__':raise SystemExit(main())
