"""One task identity, one child, original frozen source; no automatic retry."""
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
OUT=Path('/tmp/wsp-known-law-active-support-7b12-v1')


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def write(path,value):
    with path.open('x') as stream:
        json.dump(value,stream,sort_keys=True,indent=2);stream.write('\n');stream.flush();os.fsync(stream.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def main():
    freeze=(ROOT/'SOURCE_FREEZE.json').read_bytes()
    if len(sys.argv)!=2 or hashlib.sha256(freeze).hexdigest()!=sys.argv[1]:
        raise ValueError('FROZEN_SOURCE_IDENTITY')
    for item in json.loads(freeze)['files']:
        if pin((ROOT/item['file']).read_bytes())!={k:item[k] for k in ('bytes','sha256')}:
            raise ValueError('FROZEN_FILE_PIN')
    if shutil.disk_usage(OUT.parent).free<128*1024**2:
        raise ValueError('DISK_RESERVE')
    OUT.mkdir()
    work=OUT/'work';work.mkdir()
    inputs=OUT/'inputs';inputs.mkdir(mode=0o700)
    archive=(ROOT/'ACTIVE_INPUTS.private.zip').read_bytes()
    with (inputs/'ACTIVE_INPUTS.private.zip').open('xb') as stream:
        stream.write(archive);stream.flush();os.fsync(stream.fileno())
    os.chmod(inputs/'ACTIVE_INPUTS.private.zip',0o600)
    for folder in (inputs,work,OUT):
        fd=os.open(folder,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    write(OUT/'RUN_INTENT.json',{'request_id':'wsp25-7b12-known-law-active-support-v1',
        'freeze_sha256':sys.argv[1],'source':pin((ROOT/'SOURCE.py').read_bytes()),
        'archive':pin(archive),'backend':'LOCAL_SINGLE_CPU_FALLBACK_AFTER_FORMAL_READINESS',
        'child_dispatch_count':None,'child_dispatch_interval':[0,1],'automatic_retry':False})
    started=time.monotonic();before=resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt={'completed':False,'child_dispatch_count':None,'child_dispatch_interval':[0,1]}
    child=None;attempted=False
    try:
        with (OUT/'stdout.log').open('xb') as stdout,(OUT/'stderr.log').open('xb') as stderr:
            attempted=True
            child=subprocess.Popen([sys.executable,'-B',str(ROOT/'SOURCE.py')],cwd=work,
                                    stdout=stdout,stderr=stderr)
            receipt.update(child_dispatch_count=1,child_dispatch_interval=[1,1])
            write(OUT/'DISPATCH_RECEIPT.json',{'PID':child.pid,'child_dispatch_count':1})
            try:code=child.wait(timeout=45)
            except subprocess.TimeoutExpired:
                receipt['timeout']=True;child.kill();code=child.wait()
            receipt.update(returncode=code,termination_confirmed=True)
            stdout.flush();os.fsync(stdout.fileno());stderr.flush();os.fsync(stderr.fileno())
        first,second=(work/'RESULT.json').read_bytes(),(work/'SUMMARY.json').read_bytes()
        science=json.loads(first)
        complete=code==0 and first==second and science.get('completed') is True
        if complete:
            manifest=science['artifact_manifest']
            if len(manifest)!=23:raise ValueError('SCIENTIFIC_ARTIFACT_COUNT')
            for name,expected in manifest.items():
                if pin((work/name).read_bytes())!={k:expected[k] for k in ('bytes','sha256')}:
                    raise ValueError('SCIENTIFIC_ARTIFACT_PIN')
        receipt.update(completed=complete,result=pin(first))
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
        write(OUT/'EXECUTION_RECEIPT.json',receipt)
    print(json.dumps(receipt,sort_keys=True))
    return 0 if receipt['completed'] else 1


if __name__=='__main__':raise SystemExit(main())
