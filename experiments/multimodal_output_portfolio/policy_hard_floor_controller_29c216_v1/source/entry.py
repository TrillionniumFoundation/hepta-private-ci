"""Root-authorized sole entry. Verification precedes all candidate imports."""
from pathlib import Path,PurePosixPath
import argparse
import hashlib
import json
import os
import re
import signal
import stat
import sys
import time
import traceback

TOTAL_SECONDS=3000

def hard_exit(_signum=None,_frame=None):
    os._exit(124)

def sync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def write(path,data):
    with Path(path).open('xb') as f:
        if f.write(data)!=len(data):raise OSError('Short entry original write')
        f.flush();os.fsync(f.fileno())
    sync_dir(Path(path).parent)
    if Path(path).read_bytes()!=data:raise OSError('Entry original full readback')

def read(path,cap):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW);st=os.fstat(fd)
    with os.fdopen(fd,'rb') as f:
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or not 0<st.st_size<=cap:
            raise ValueError('Bounded regular input')
        data=f.read(cap+1)
        after=os.fstat(f.fileno())
    if len(data)!=st.st_size or (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)!=(
        after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):
        raise ValueError('Stable complete original input')
    return data

def main():
    started=time.monotonic()
    signal.signal(signal.SIGALRM,hard_exit)
    signal.setitimer(signal.ITIMER_REAL,TOTAL_SECONDS)
    ap=argparse.ArgumentParser()
    ap.add_argument('--output',required=True)
    ap.add_argument('--authorization',required=True)
    ap.add_argument('--manifest-sha256',required=True)
    args=ap.parse_args()
    out=Path(args.output)
    if not out.is_absolute() or not re.fullmatch(r'[A-Za-z0-9_.-]{1,96}',out.name):
        raise ValueError('Explicit absolute new owned output directory')
    if out.exists() or out.is_symlink() or not out.parent.is_dir() or out.parent.is_symlink():
        raise ValueError('Create-only output; no automatic retry or reuse')
    out.mkdir(mode=0o700);sync_dir(out);sync_dir(out.parent)
    request={'argv':sys.argv,'entry_started_monotonic':started,'pid':os.getpid(),
             'execution_kind':'new science only after external root authorization',
             'source_or_admission_failure_does_not_mean_rollout_ran':True}
    data=(json.dumps(request,sort_keys=True)+'\n').encode()
    if len(data)>16384:raise ValueError('Entry request byte bound')
    write(out/'ENTRY_REQUEST.json',data)
    try:
        if not re.fullmatch(r'[a-f0-9]{64}',args.manifest_sha256):raise ValueError('Exact source SHA required')
        if Path(__file__).is_symlink():raise ValueError('Entry must be the actual regular source')
        package=Path(__file__).resolve().parent.parent
        if package==out or package in out.parents:raise ValueError('Outputs must be outside frozen source')
        raw=read(package/'SOURCE_MANIFEST.json',1024**2)
        write(out/'PACKAGE_MANIFEST.original.json',raw)
        if hashlib.sha256(raw).hexdigest()!=args.manifest_sha256:raise ValueError('Manifest SHA mismatch')
        manifest=json.loads(raw);seen=set();total=0
        for item in manifest['members']:
            name=item['name'];pp=PurePosixPath(name)
            if not name or pp.is_absolute() or '..' in pp.parts or '\\' in name or pp.as_posix()!=name or name in seen:
                raise ValueError('Exact relative source namespace')
            seen.add(name)
            source=read(package/name,4*1024**2);total+=len(source)
            if len(source)!=item['bytes'] or hashlib.sha256(source).hexdigest()!=item['sha256']:
                raise ValueError('Full original source identity: '+name)
        if total>4*1024**2:raise ValueError('Total source payload cap')
        actual={p.relative_to(package).as_posix() for p in (package/'source').rglob('*') if p.is_file()}
        if actual!={n for n in seen if n.startswith('source/')}:
            raise ValueError('Exact executable source membership')
        auth_raw=read(Path(args.authorization),65536)
        write(out/'AUTHORIZATION.original.json',auth_raw)
        auth=json.loads(auth_raw)
        if auth.get('execution_authorized') is not True or auth.get('source_manifest_sha256')!=args.manifest_sha256:
            raise PermissionError('Actual external root authorization is required')
        publication=auth['publication']
        if (publication['source_manifest_sha256']!=args.manifest_sha256 or
            not re.fullmatch(r'[a-f0-9]{40}',publication.get('commit','')) or
            not re.fullmatch(r'[a-f0-9]{40}',publication.get('tree',''))):
            raise PermissionError('Actual frozen source publication identity is required')
        registration=auth['cohort_registration']
        spec=read(package/'metadata'/'PREREGISTRATION.json',65536)
        if (registration['preregistration_sha256']!=hashlib.sha256(spec).hexdigest() or
            registration.get('same_profile_previous_scientific_execution') is not False or
            not re.fullmatch(r'[a-f0-9]{64}',registration.get('operator_registry_observation_sha256',''))):
            raise PermissionError('Preregistered cohort and explicit prior-execution registry observation required')
        if auth.get('no_private_target_or_external_model_inputs') is not True:
            raise PermissionError('This is the fixed public synthetic profile only')
        for name in ('contract','protocol','records','model','control','hard_gradient','experiment','runtime'):
            if name in sys.modules:raise RuntimeError('Foreign same-name module already loaded: '+name)
        sys.path.insert(0,str(package/'source'))
        import contract as C
        if C.TOTAL_SECONDS!=TOTAL_SECONDS or auth['profile']!=C.PROFILE or auth['run_key']!=C.KEY:
            raise PermissionError('Frozen entry/resource/profile/key identity')
        if auth['minimum_parent_resources']!={'wall_seconds':3150,'cpu_hard_seconds':3000,
                'address_space_hard_bytes':C.ADDRESS_SPACE,'artifact_bytes':C.ARTIFACT_CAP,
                'free_disk_bytes':C.DISK_MINIMUM}:
            raise PermissionError('New complete resource profile, not the former 540s/31MiB profile')
        import runtime
        runtime.run(package,out,args.manifest_sha256,started)
        raise RuntimeError('Runtime returned without its terminal _exit')
    except BaseException as exc:
        failure={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
        try:write(out/'ENTRY_FAILURE.json',(json.dumps(failure,sort_keys=True)+'\n').encode())
        except BaseException:pass
        print(json.dumps({'passed':False,'stage':'entry_or_unhandled_runtime','error':failure['type']},sort_keys=True),flush=True)
        os._exit(1)

if __name__=='__main__':
    main()
