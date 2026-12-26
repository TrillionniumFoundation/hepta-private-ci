"""Optional same-source local fallback: one isolated child, no retry."""
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    with path.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)


def main():
    source = Path(__file__).resolve().parent
    expected, output = sys.argv[1], Path(sys.argv[2]).resolve()
    raw = (source/'SOURCE_FREEZE.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected: raise ValueError('FREEZE_IDENTITY')
    freeze = json.loads(raw)
    for item in freeze['files']:
        if pin((source/item['file']).read_bytes()) != {k:item[k] for k in ('bytes','sha256')}:
            raise ValueError('FROZEN_FILE_IDENTITY')
    if pin((source/'LP_INPUTS.private.zip').read_bytes()) != freeze['private_archive']:
        raise ValueError('PRIVATE_INPUT_IDENTITY')
    output.mkdir(exist_ok=False)
    save(output/'RUN_INTENT.json', {'request_id': freeze['request_id'], 'source_freeze_sha256': expected,
                                  'child_dispatches': None, 'child_dispatches_interval': [0, 1],
                                  'backend': 'EXPLICIT_LOCAL_SINGLE_CPU_FALLBACK'})
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    started_cpu,started_wall=time.process_time(),time.perf_counter()
    receipt={'request_id':freeze['request_id'],'child_dispatches':None,
             'child_dispatches_interval':[0,1],'completed':False,'automatic_retry':False}
    dispatch_intent=False
    try:
        (output/'inputs').mkdir(mode=0o700);(output/'work').mkdir(mode=0o700)
        for src,dst in ((source/'LP_INPUTS.private.zip',output/'inputs/LP_INPUTS.private.zip'),
                        (source/'SOURCE.py',output/'work/SOURCE.py')):
            body=src.read_bytes()
            with dst.open('xb') as stream:
                stream.write(body);stream.flush();os.fsync(stream.fileno())
            dst.chmod(0o600)
            if pin(dst.read_bytes())!=pin(body):raise ValueError('LOCAL_STAGING_IDENTITY')
        for directory in (output/'inputs',output/'work',output):
            fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(fd)
            finally:os.close(fd)
        with (output/'stdout.log').open('xb') as stdout, (output/'stderr.log').open('xb') as stderr:
            try:
                save(output/'DISPATCH_INTENT.json',{'child_dispatches_interval':[0,1],
                                                    'request_id':freeze['request_id']})
                dispatch_intent=True
                child=subprocess.run([sys.executable,'-B','SOURCE.py'],cwd=output/'work',
                                     stdout=stdout,stderr=stderr,timeout=600,check=False)
                receipt.update(child_dispatches=1,child_dispatches_interval=[1,1],returncode=child.returncode)
            except subprocess.TimeoutExpired:
                receipt.update(child_dispatches=1,child_dispatches_interval=[1,1],outer_timeout=True)
            finally:
                for stream in (stdout,stderr):stream.flush();os.fsync(stream.fileno())
    except BaseException as error:
        receipt['failure']={'type':type(error).__name__,'message':str(error)[:1024]}
        if not dispatch_intent:receipt.update(child_dispatches=0,child_dispatches_interval=[0,0])
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt.update(child_CPU_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
                   child_peak_RSS_bytes=after.ru_maxrss*1024,wall_seconds=time.perf_counter()-started_wall,
                   launcher_window_CPU_seconds=time.process_time()-started_cpu)
    names=['ETA_PART%02d.json'%i for i in range(16)]+['DUALS.private.bin','QUALIFICATION.json','RESULT.json','SUMMARY.json']
    receipt['artifacts']={name:pin((output/'work'/name).read_bytes()) if (output/'work'/name).is_file()
                          else None for name in names}
    if receipt.get('returncode')==0 and all(receipt['artifacts'].values()):
        a=(output/'work/RESULT.json').read_bytes();b=(output/'work/SUMMARY.json').read_bytes()
        result=json.loads(a)
        receipt['completed']=a==b and result.get('completed') is True and result.get('fully_handled_eta_rows')==276
    save(output/'EXECUTION_RECEIPT.json',receipt)
    print(json.dumps(receipt,sort_keys=True),flush=True)
    return 0 if receipt['completed'] else 1


if __name__=='__main__':raise SystemExit(main())
