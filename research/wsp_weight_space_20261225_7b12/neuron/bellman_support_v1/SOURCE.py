"""Frozen private-input entry; same bytes for authorized cloud and local fallback."""
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import sys
import time
import zipfile

ARCHIVE_SHA256 = 'e6c673900e3b36bace09ab955245beb854d12e672556a6767f649d409013ebce'
ARCHIVE_BYTES = 1234516
INNER_SHA256 = '923c94405f26e21639b1cd2d081f3842d737ee29c6793e68bac7ad04d805e816'
REQUEST = 'wsp25-7b12-known-law-bellman-support-v1'
FILES = (['PROPOSAL.policy', 'PRICE.policy', 'INITIAL.policy', 'DECISIONS.private.bin']+['VALUES_PART%d.private.bin'%i for i in range(2)]+['INITIAL_VALUES_PART%d.private.bin'%i for i in range(2)]
         +['PMF_L%d_PART%d.private.bin'%(law,i) for law in range(2) for i in range(4)]
         +['CDF_%s_PART%d.private.bin'%(kind,i) for kind in ('CONT','Q48') for i in range(4)]
         +['QUALIFICATION.json','INPUT_BINDING.json'])
OUT = Path.cwd()


def atomic(name, value, binary=False):
    body = value if binary else (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
    if len(body) > 1024**2:
        raise ValueError('PREPARATION_ARTIFACT_LIMIT')
    path, pending = OUT/name, OUT/(name+'.pending')
    with pending.open('xb') as stream:
        stream.write(body);stream.flush();os.fsync(stream.fileno())
    os.replace(pending,path)
    fd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def main():
    start_cpu,start_wall=time.process_time(),time.monotonic()
    state={'schema':'hepta-bellman-support-preparation-v1','identity':REQUEST,
           'completed':False,'phase':'PREPARATION_INTENT','scientific_driver_dispatches':0,
           'scientific_driver_dispatches_interval':[0,0],'new_DP':0,'new_PMF':0,
           'new_Actor':0,'new_LP':0,'automatic_retry':False}
    for name in FILES:atomic(name,b'HPTEMPTY',True)
    atomic('RESULT.json',state);atomic('SUMMARY.json',state)
    try:
        if sys.flags.optimize or sys.version_info < (3,11) or sys.platform!='linux':
            raise ValueError('EXACT_ENVIRONMENT')
        if shutil.disk_usage(OUT).free < 128*1024**2:
            raise ValueError('DISK_RESERVE')
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        resource.setrlimit(resource.RLIMIT_CPU,(30,35))
        resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
        resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2))
        resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
        path=OUT.parent/'inputs'/'BELL_INPUTS.private.zip'
        if path.is_symlink() or path.stat().st_size!=ARCHIVE_BYTES:
            raise ValueError('ARCHIVE_FILE')
        body=path.read_bytes()
        if hashlib.sha256(body).hexdigest()!=ARCHIVE_SHA256:
            raise ValueError('ARCHIVE_SHA')
        target=OUT/'private_source'
        target.mkdir(mode=0o700)
        with zipfile.ZipFile(path) as archive:
            members=archive.infolist()
            if len(members)>96 or len({x.filename for x in members})!=len(members):
                raise ValueError('ARCHIVE_MEMBERS')
            if sum(x.file_size for x in members)>8*1024**2:
                raise ValueError('ARCHIVE_TOTAL')
            manifest_body=archive.read('INNER_MANIFEST.json')
            if hashlib.sha256(manifest_body).hexdigest()!=INNER_SHA256:
                raise ValueError('INNER_MANIFEST_SHA')
            manifest=json.loads(manifest_body)
            if set(manifest['files'])!={x.filename for x in members}-{'INNER_MANIFEST.json'}:
                raise ValueError('INNER_MANIFEST_COVERAGE')
            for item in members:
                name=Path(item.filename)
                if name.is_absolute() or '..' in name.parts or item.is_dir() or item.file_size>4*1024**2:
                    raise ValueError('ARCHIVE_PATH_OR_SIZE')
                if item.filename=='INNER_MANIFEST.json':continue
                raw=archive.read(item)
                expected=manifest['files'][item.filename]
                if len(raw)!=expected['bytes'] or hashlib.sha256(raw).hexdigest()!=expected['sha256']:
                    raise ValueError('PAYLOAD_PIN')
                dest=target/name;dest.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
                with dest.open('xb') as stream:
                    stream.write(raw);stream.flush();os.fsync(stream.fileno())
                os.chmod(dest,0o600)
        for folder in sorted((p for p in target.rglob('*') if p.is_dir()),reverse=True)+[target,OUT]:
            fd=os.open(folder,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(fd)
            finally:os.close(fd)
        state.update(phase='SCIENCE_DISPATCH_INTENT',scientific_driver_dispatches=None,
                     scientific_driver_dispatches_interval=[0,1],new_DP=None,new_PMF=None,
                     new_DP_bound=[0,2],new_PMF_bound=[0,2])
        atomic('SUMMARY.json',state)
        sys.path.insert(0,str(target))
        import bellman_driver as driver
        signal.signal(signal.SIGXCPU,driver.interrupt)
        signal.signal(signal.SIGALRM,driver.interrupt)
        signal.alarm(40)
        result=driver.run(OUT,REQUEST)
        return 0 if result.get('completed') is True else 1
    except BaseException as error:
        signal.signal(signal.SIGXCPU,signal.SIG_IGN);signal.alarm(0)
        if state['scientific_driver_dispatches_interval'] != [0,0]:
            try:
                previous=json.loads((OUT/'SUMMARY.json').read_bytes())
                if isinstance(previous,dict) and previous.get('identity')==REQUEST:
                    state=previous
            except Exception:
                pass
        state.update(completed=False,entry_exit_failure=True,
                     failure={'type':type(error).__name__,'message':str(error)[:500]},
                     entry_CPU_seconds=time.process_time()-start_cpu,
                     entry_wall_seconds=time.monotonic()-start_wall)
        if state.get('scientific_driver_dispatches_interval')==[0,0]:
            atomic('RESULT.json',state)
        atomic('SUMMARY.json',state)
        return 1


if __name__=='__main__':
    raise SystemExit(main())
