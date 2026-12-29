"""Once-only normal stage supervisor. No automatic Stage B or retry."""
import argparse
import json
import os
from pathlib import Path
import selectors
import shutil
import signal
import subprocess
import sys
import time
import traceback
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from actor72_io import read, record, write, save, manifest, copy_members, identity, error_row, write_all
from mm4_archive import preserve, verify_archive


def run_child(command, cwd, control, *, wait_seconds, stream_cap):
    environment = {**os.environ, 'PYTHONDONTWRITEBYTECODE':'1', 'PYTHONHASHSEED':'0',
        'OPENBLAS_NUM_THREADS':'1', 'OMP_NUM_THREADS':'1', 'MKL_NUM_THREADS':'1',
        'NUMEXPR_NUM_THREADS':'1', 'VECLIB_MAXIMUM_THREADS':'1'}
    request={'argv':command,'cwd':str(cwd),'wait_seconds':wait_seconds,'stream_bytes_each':stream_cap,
        'environment_overrides':{k:environment[k] for k in ('PYTHONDONTWRITEBYTECODE','PYTHONHASHSEED',
            'OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS')}}
    save(control/'CHILD_REQUEST.original.json',request)
    handles={name:os.open(control/(name+'.original'),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
             for name in ('stdout','stderr')}
    child=None;selector=selectors.DefaultSelector();started=time.monotonic()
    seen={'stdout':0,'stderr':0};stored=dict(seen);timed=False;overflow=False;errors=[];code=None
    try:
        child=subprocess.Popen(command,cwd=cwd,env=environment,stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
        save(control/'CHILD_START.original.json',{'pid':child.pid,'argv':command,'cwd':str(cwd),
            'start_monotonic':started,'automatic_retry':False})
        for name,stream in (('stdout',child.stdout),('stderr',child.stderr)):
            os.set_blocking(stream.fileno(),False);selector.register(stream,selectors.EVENT_READ,name)
        killed=False
        while selector.get_map() or child.poll() is None:
            if not killed and time.monotonic()-started>=wait_seconds:
                timed=True;os.killpg(child.pid,signal.SIGKILL);killed=True
            for key,_ in selector.select(.1):
                chunk=os.read(key.fileobj.fileno(),65536);name=key.data
                if not chunk:
                    selector.unregister(key.fileobj);key.fileobj.close();continue
                seen[name]+=len(chunk);keep=max(0,stream_cap-stored[name]);part=chunk[:keep]
                if part:write_all(handles[name],part);stored[name]+=len(part)
                if len(part)!=len(chunk):
                    overflow=True
                    if not killed:os.killpg(child.pid,signal.SIGKILL);killed=True
        code=child.wait()
    except BaseException as e:
        error_row(errors,'child_supervision',e)
        if child is not None and child.poll() is None:
            try:os.killpg(child.pid,signal.SIGKILL)
            except BaseException as kill:error_row(errors,'child_kill',kill)
            try:code=child.wait(timeout=10)
            except BaseException as wait:error_row(errors,'child_wait',wait)
        raise
    finally:
        selector.close()
        for fd in handles.values():
            try:os.fsync(fd)
            finally:os.close(fd)
        result={'exit_code':code,'timed_out':timed,'stream_limit_exceeded':overflow,
            'seen':seen,'stored':stored,'supervision_errors':errors,'wall_seconds':time.monotonic()-started,
            'automatic_retry':False,'full_streams':seen==stored and not overflow}
        save(control/'CHILD_PROCESS.original.json',result)
    return result


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--stage',choices=('A','B'),required=True)
    for n in ('source-manifest','executor-manifest','published-commit','publication-sha256','input-binding-sha256'):
        ap.add_argument('--'+n,required=True)
    for n in ('source-root','output','publication','input-binding'):
        ap.add_argument('--'+n,type=Path,required=True)
    args=ap.parse_args();root=args.output;stage=args.stage
    name='first_generation_q1' if stage=='A' else 'first_training_q1'
    if (not root.is_absolute() or root.name!=name or root.parent!=HERE.parent
            or args.source_root!=HERE.parent/'source' or any(x.is_symlink() for x in (root,*root.parents))):
        raise ValueError('Exact owned immutable-profile output and no alternate host/source')
    os.umask(0o077);root.mkdir(parents=False,exist_ok=False);control=root/'control';control.mkdir(exist_ok=False)
    began=time.monotonic();errors=[];failure=None;passed=False;child=None;source_files=executor_files=None
    plan=None;science_receipt=None;source_copy=None;checks=None;archive=None
    try:
        executor_files=manifest(HERE,'EXECUTOR_MANIFEST.json',args.executor_manifest)
        source_files=manifest(args.source_root,'SOURCE_MANIFEST.json',args.source_manifest)
        plan=json.loads(read(HERE/'PLAN.json',1<<20))
        if (plan['schema']!='ndu.modal4.execution-plan.v2' or plan['source_manifest_sha256']!=args.source_manifest
                or plan['root']!=str(HERE.parent) or plan['stages'][stage]['output']!=str(root)
                or plan['science_never_automatically_retried'] is not True):
            raise ValueError('Exact frozen two-stage execution plan')
        spec=plan['stages'][stage]
        if sys.executable!='/usr/bin/python3.14' or tuple(sys.version_info[:3])!=(3,14,4):
            raise ValueError('Original locked ROG interpreter; no host substitution')
        affinity=sorted(os.sched_getaffinity(0))
        if not affinity:raise ValueError('Available CPU')
        os.sched_setaffinity(0,{affinity[0]})
        if os.getpriority(os.PRIO_PROCESS,0)<15:os.nice(15-os.getpriority(os.PRIO_PROCESS,0))
        free=shutil.disk_usage(root).free
        save(control/'OUTER_ADMISSION.json',{'free_bytes':free,'minimum_free_bytes':spec['minimum_free_disk_bytes'],
            'affinity':sorted(os.sched_getaffinity(0)),'nice':os.getpriority(os.PRIO_PROCESS,0),
            'stage':stage,'source_manifest_sha256':args.source_manifest,'executor_manifest_sha256':args.executor_manifest})
        if free<spec['minimum_free_disk_bytes']:raise ValueError('Fixed disk reserve; preserve failure without retry')
        pubraw=read(args.publication,131072)
        if identity(pubraw)['sha256']!=args.publication_sha256:raise ValueError('Actual publication SHA')
        publication=json.loads(pubraw)
        if (publication.get('schema')!='ndu.modal4.publication.v2' or publication.get('stage')!=stage
                or publication.get('commit')!=args.published_commit or publication.get('authorize_once')!=name
                or publication.get('source_manifest_sha256')!=args.source_manifest
                or publication.get('executor_manifest_sha256')!=args.executor_manifest
                or publication.get('automatic_followup') is not False):
            raise ValueError('Root only authorized this exact once-only stage')
        inputraw=read(args.input_binding,1<<20)
        if identity(inputraw)['sha256']!=args.input_binding_sha256:raise ValueError('Actual complete stage binding')
        source_copy=copy_members(args.source_root,control/'source',source_files,'SOURCE_MANIFEST.json')
        copy_members(HERE,control/'execution',executor_files,'EXECUTOR_MANIFEST.json')
        write(control/'PUBLICATION.original.json',pubraw);write(control/'INPUT_BINDING.original.json',inputraw)
        command=['/usr/bin/python3.14','-I','-B',str(source_copy/'runner/run_modal4.py'),
            '--stage',stage,'--source-manifest',args.source_manifest,'--executor-manifest',args.executor_manifest,
            '--published-commit',args.published_commit,'--publication',str(control/'PUBLICATION.original.json'),
            '--publication-sha256',args.publication_sha256,'--input-binding',str(control/'INPUT_BINDING.original.json'),
            '--input-binding-sha256',args.input_binding_sha256,'--output',str(root/'science')]
        if stage=='B':
            origin=json.loads(read(source_copy/'bindings/NATIVE_ORIGIN.json',65536))
            binary=read(Path(origin['binding']['binary_path']),16<<20,
                {'bytes':origin['binary_bytes'],'sha256':origin['binding']['binary_sha256']})
            destination=control/'ndu-finite-law-numeric';binary_pin=write(destination,binary);os.chmod(destination,0o700)
            if record(destination,16<<20)!=binary_pin:raise ValueError('Fresh executable copy changed')
            binding=dict(origin['binding'],binary_path=str(destination))
            binding_pin=save(control/'NATIVE_BINDING.json',binding)
            save(control/'NATIVE_COPY_RETURN.json',{'source':origin['binding']['binary_path'],
                'source_record':binary_pin,'copy_record':record(destination,16<<20),'new_compile_runs':0,
                'same_binary_two_fresh_separate_sessions':True})
            command+=['--native-binding',str(control/'NATIVE_BINDING.json'),
                      '--native-binding-sha256',binding_pin['sha256']]
        child=run_child(command,source_copy,control,wait_seconds=spec['child_wait_seconds'],stream_cap=plan['stream_bytes_each'])
        if child['exit_code']!=0 or child['timed_out'] or child['stream_limit_exceeded'] or child['supervision_errors']:
            raise ValueError('Actual child failed; all raw streams/prefix retained')
        from mm4_success import verify
        checks=verify(stage,root/'science',control,source_sha=args.source_manifest,
            executor_sha=args.executor_manifest,source_files=source_files,child=child)
        save(control/'SUCCESS_GATE_RETURN.json',checks)
        science_receipt=json.loads(read(control/'science.RECEIPT.json',16<<20))
        archive_check=verify_archive(root/'science',root/'science.original.zip',
            science_receipt['archive']['archive_record'],spec['science_archive_bytes'])
        save(control/'SCIENCE_ARCHIVE_READBACK.json',archive_check)
        if manifest(args.source_root,'SOURCE_MANIFEST.json',args.source_manifest)!=source_files:
            raise ValueError('Original source changed')
        if manifest(HERE,'EXECUTOR_MANIFEST.json',args.executor_manifest)!=executor_files:
            raise ValueError('Original executor changed')
        passed=True
    except BaseException as e:
        failure={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
        try:save(control/'OUTER_FAILURE.json',failure)
        except BaseException as caught:error_row(errors,'failure_retention',caught)
        try:write_all(2,(failure['traceback']+'\n').encode())
        except BaseException as caught:error_row(errors,'stderr',caught)
    finally:
        for label,path,mf,wanted,before in (
            ('source',args.source_root,'SOURCE_MANIFEST.json',args.source_manifest,source_files),
            ('executor',HERE,'EXECUTOR_MANIFEST.json',args.executor_manifest,executor_files)):
            try:
                after=manifest(path,mf,wanted)
                save(control/(label.upper()+'_AFTER.json'),{'manifest_sha256':wanted,'files':after,'unchanged':after==before})
                if after!=before:raise ValueError('Frozen '+label+' identity changed')
            except BaseException as e:error_row(errors,label+'_after',e)
        try:save(control/'EXECUTION.json',{'stage':stage,'passed_before_archive':passed,
            'error':failure,'finalization_errors':errors,'child':child,'success_gate':checks,
            'wall_before_archive':time.monotonic()-began,'automatic_retry':False,'automatic_followup':False})
        except BaseException as e:error_row(errors,'execution',e)
        cap=256<<20
        try:archive=preserve(control,root/'control.original.zip',cap)
        except BaseException as e:error_row(errors,'control_archive',e);archive={'preservation_passed':False,'within_fixed_cap':False}
        passed=bool(passed and failure is None and not errors and archive['preservation_passed']
                    and archive['within_fixed_cap'] and archive.get('full_member_sha_and_eof_crc_checked'))
        receipt={'schema':'ndu.modal4.outer-receipt.v2','stage':stage,'passed':passed,'error':failure,
            'finalization_errors':list(errors),'archive':archive,
            'science_archive':None if science_receipt is None else science_receipt['archive'],
            'total_wall_seconds':time.monotonic()-began,'normal_complete_durable_exit0_separately_required':True,
            'automatic_retry':False,'automatic_followup':False,'automatic_adoption':False}
        try:save(root/'OUTER_RECEIPT.json',receipt)
        except BaseException as e:error_row(errors,'receipt',e);passed=False
        try:write_all(1,(json.dumps({'stage':stage,'passed':passed,'control_archive':archive.get('archive_record'),
            'science_archive':None if science_receipt is None else science_receipt['archive'].get('archive_record')},sort_keys=True)+'\n').encode())
        except BaseException as e:error_row(errors,'stdout',e);passed=False
    return 0 if passed and not errors else 1

if __name__=='__main__':sys.exit(main())
