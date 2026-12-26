"""ROG home route for the unchanged active-support SOURCE and private archive."""
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time

ROOT=Path('/home/qian-qi/wsp-active-support-7b12-v1-recovery')
SOURCE=ROOT/'source'
OUT=ROOT/'run_rog_v1'
FREEZE='f750382884872b80bea78183010b29fc46d833b6e4b1dabbb9c396ce1e564c4b'

def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def save(path,value):
    with path.open('x') as stream:
        json.dump(value,stream,sort_keys=True,indent=2);stream.write('\n');stream.flush();os.fsync(stream.fileno())
    os.chmod(path,0o600);sync(path.parent)

def main():
    if len(sys.argv)!=2 or hashlib.sha256(Path(__file__).read_bytes()).hexdigest()!=sys.argv[1]:
        raise ValueError('ROUTE_SOURCE_IDENTITY')
    freeze=(SOURCE/'SOURCE_FREEZE.json').read_bytes()
    if hashlib.sha256(freeze).hexdigest()!=FREEZE:raise ValueError('SCIENCE_FREEZE_IDENTITY')
    for row in json.loads(freeze)['files']:
        if pin((SOURCE/row['file']).read_bytes())!={k:row[k] for k in ('bytes','sha256')}:
            raise ValueError('SCIENCE_FILE_IDENTITY')
    if shutil.disk_usage(ROOT).free<128*1024**2:raise ValueError('DISK_RESERVE')
    OUT.mkdir(mode=0o700)
    work=OUT/'work';work.mkdir(mode=0o700)
    inputs=OUT/'inputs';inputs.mkdir(mode=0o700)
    body=(SOURCE/'ACTIVE_INPUTS.private.zip').read_bytes()
    with (inputs/'ACTIVE_INPUTS.private.zip').open('xb') as stream:
        stream.write(body);stream.flush();os.fsync(stream.fileno())
    os.chmod(inputs/'ACTIVE_INPUTS.private.zip',0o600)
    for folder in (work,inputs,OUT,ROOT):sync(folder)
    save(OUT/'RUN_INTENT.json',{'request_id':'wsp25-7b12-known-law-active-support-v1',
        'source_freeze_sha256':FREEZE,'route_sha256':sys.argv[1],
        'backend':'ROG_HOME_SINGLE_CPU_AFTER_PRIMARY_OFFLINE_AND_FORMAL_CLOUD_UNAVAILABLE',
        'science_source':pin((SOURCE/'SOURCE.py').read_bytes()),'private_input':pin(body),
        'root_review_sha256':'b3d91b85c716484e3db4163c94f6af065a6a75a14bf8801fc439808064245f26',
        'source_library_id':'libfile_fde3_f-6d4a58c346088191b5dc0b566ca95875_8da960a3c0b48191a74898256d846263',
        'readiness_job_id':'1a2aed8b03c-d253-29552',
        'local_science_dispatches_before_route':0,
        'local_zero_dispatch_basis':'No scientific execution was issued in this task history; the terminated pending cell only attempted an ancillary draft and a filename read.',
        'CPU_soft_hard_seconds':[30,35],'child_wall_seconds':45,
        'child_dispatch_count':None,'child_dispatch_interval':[0,1],'automatic_retry':False})
    started=time.monotonic();before=resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt={'completed':False,'child_dispatch_count':None,'child_dispatch_interval':[0,1],
             'route_sha256':sys.argv[1],'source_freeze_sha256':FREEZE}
    child=None;attempted=False
    try:
        with (OUT/'stdout.log').open('xb') as stdout,(OUT/'stderr.log').open('xb') as stderr:
            attempted=True
            child=subprocess.Popen([sys.executable,'-B',str(SOURCE/'SOURCE.py')],cwd=work,
                stdout=stdout,stderr=stderr)
            receipt.update(child_dispatch_count=1,child_dispatch_interval=[1,1])
            save(OUT/'DISPATCH_RECEIPT.json',{'PID':child.pid,'child_dispatch_count':1})
            try:code=child.wait(timeout=45)
            except subprocess.TimeoutExpired:
                receipt['timeout']=True;child.kill();code=child.wait()
            receipt.update(returncode=code,termination_confirmed=True)
            stdout.flush();os.fsync(stdout.fileno());stderr.flush();os.fsync(stderr.fileno());sync(OUT)
        a,b=(work/'RESULT.json').read_bytes(),(work/'SUMMARY.json').read_bytes()
        result=json.loads(a)
        complete=code==0 and a==b and result.get('completed') is True
        if complete:
            manifest=result['artifact_manifest']
            if len(manifest)!=23:raise ValueError('FIXED_ARTIFACT_COUNT')
            for name,expected in manifest.items():
                if pin((work/name).read_bytes())!={k:expected[k] for k in ('bytes','sha256')}:
                    raise ValueError('SCIENTIFIC_ARTIFACT_PIN')
        receipt.update(completed=complete,result=pin(a))
    except BaseException as error:
        receipt['failure']={'type':type(error).__name__,'message':str(error)[:500]}
        if child is not None:
            try:
                if child.poll() is None:child.kill()
                receipt.update(returncode=child.wait(timeout=5),termination_confirmed=True)
            except BaseException:receipt['termination_confirmed']=False
        if not attempted:receipt.update(child_dispatch_count=0,child_dispatch_interval=[0,0])
    finally:
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt.update(child_CPU_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
            wall_seconds=time.monotonic()-started,peak_child_RSS_bytes=after.ru_maxrss*1024,
            automatic_retry=False)
        save(OUT/'EXECUTION_RECEIPT.json',receipt)
    print(json.dumps(receipt,sort_keys=True),flush=True)
    return 0 if receipt['completed'] else 1

if __name__=='__main__':raise SystemExit(main())
