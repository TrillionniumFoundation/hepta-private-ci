"""Single normal-bound child and both original archives, including failures."""
import time
ENTERED=time.monotonic()
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from actor72_io import read,write,save,record,identity,manifest,copy_members,preserve,write_all,error_row
from hn_contract import PROFILE,ROLE,WORKSPACE,OUTPUT_NAME,RESOURCES
from hn_success import validate


def hexword(value,n):
    if type(value) is not str or re.fullmatch('[0-9a-f]{%d}'%n,value) is None:
        raise ValueError('Complete published identity')


def publication(raw,args):
    p=json.loads(raw)
    keys={'schema','commit','tree','source_manifest_sha256','executor_manifest_sha256',
          'input_binding_sha256','authorize_once','source_full_readback_passed',
          'prior_actual_success_accepted_by_root','original_G_failed_preserved',
          'execution_authorized','automatic_retry','automatic_adoption','new_compile_runs'}
    if type(p) is not dict or set(p)!=keys:raise ValueError('Exact root scientific publication fields')
    hexword(p['tree'],40)
    if (p['schema']!=PROFILE+':publication' or p['commit']!=args.published_commit
            or p['source_manifest_sha256']!=args.source_manifest
            or p['executor_manifest_sha256']!=args.executor_manifest
            or p['input_binding_sha256']!=args.input_sha256 or p['authorize_once']!=OUTPUT_NAME
            or any(p[k] is not True for k in ('source_full_readback_passed','prior_actual_success_accepted_by_root',
                                              'original_G_failed_preserved','execution_authorized'))
            or p['automatic_retry'] is not False or p['automatic_adoption'] is not False
            or p['new_compile_runs']!=0):
        raise ValueError('Once-only independent hard-NDU authority and exact admitted inputs')
    return p


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--role',choices=(ROLE,),required=True)
    for n in ('source','executor','output','publication','input-binding'):
        p.add_argument('--'+n,type=Path,required=True)
    for n in ('source-manifest','executor-manifest','published-commit','publication-sha256','input-sha256'):
        p.add_argument('--'+n,required=True)
    args=p.parse_args();source=args.source;execution=args.executor;out=args.output
    created=False;errors=[];error=None;sf=ef=None;child=None;process=receipt=checked=None;passed=False
    try:
        if (source!=WORKSPACE/'source' or execution!=WORKSPACE/'execution' or out!=WORKSPACE/OUTPUT_NAME
                or args.publication!=WORKSPACE/'ROOT_ACTUAL_PUBLICATION.json'
                or args.input_binding!=WORKSPACE/'ROOT_INPUT_BINDING.json'
                or any(x.is_symlink() for x in (source,execution,out,WORKSPACE))):
            raise ValueError('Exact independent profile/output paths; old sources stay immutable')
        os.umask(0o077);out.mkdir(parents=False,exist_ok=False);created=True
        for word in (args.source_manifest,args.executor_manifest,args.publication_sha256,args.input_sha256):
            hexword(word,64)
        hexword(args.published_commit,40)
        sf=manifest(source,'SOURCE_MANIFEST.json',args.source_manifest)
        ef=manifest(execution,'EXECUTOR_MANIFEST.json',args.executor_manifest)
        plan=json.loads(read(execution/'PLAN.json',1<<20))
        protocol=json.loads(read(source/'PROTOCOL.json',1<<20))
        if (plan['schema']!=PROFILE+':execution' or protocol['schema']!=PROFILE+':protocol'
                or plan['source_manifest_sha256']!=args.source_manifest
                or plan['resources']!=RESOURCES or protocol['resources']!=RESOURCES
                or plan['workspace']!=str(WORKSPACE) or plan['output']!=str(out)
                or plan['science_entry']!='research/run_hard_ndu.py' or plan['role']!=ROLE):
            raise ValueError('Published complete execution contract')
        pub_raw=read(args.publication,65536);write(out/'PUBLICATION.original.json',pub_raw)
        if identity(pub_raw)['sha256']!=args.publication_sha256:raise ValueError('Original publication bytes')
        pub=publication(pub_raw,args)
        input_raw=read(args.input_binding,65536);write(out/'INPUT_BINDING.original.json',input_raw)
        if identity(input_raw)['sha256']!=args.input_sha256:raise ValueError('Original root input bytes')
        expected_input={'schema':PROFILE+':input','execution_authorized':True,
            'source_commit':args.published_commit,'source_manifest_sha256':args.source_manifest,
            'executor_manifest_sha256':args.executor_manifest,
            'prior_fixed_sha256':record(source/'bindings/PRIOR_FIXED.json',1<<20)['sha256']}
        if json.loads(input_raw)!=expected_input:raise ValueError('Root input matches exact frozen ancestry')
        disk=shutil.disk_usage(out)
        save(out/'OUTER_ADMISSION.json',{'free_bytes':disk.free,'minimum_free_bytes':RESOURCES['minimum_free_disk_bytes'],
            'publication':pub,'role':ROLE,'child_started':False,'runtime_job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID')})
        if disk.free<RESOURCES['minimum_free_disk_bytes']:raise ValueError('Fixed independent disk budget')
        lock=json.loads(read(source/'prior_c/bindings/ENVIRONMENT_LOCK.json',65536))
        python=lock['python']['path']
        if python!='/usr/bin/python3.14' or record(Path(python),64<<20)!={k:lock['python'][k] for k in ('bytes','sha256')}:
            raise ValueError('Frozen existing interpreter')
        frozen=copy_members(source,out/'source',sf,'SOURCE_MANIFEST.json')
        copy_members(execution,out/'execution',ef,'EXECUTOR_MANIFEST.json')
        command=[python,'-I','-B',str(frozen/'research/run_hard_ndu.py'),
            '--source-manifest',args.source_manifest,'--executor-manifest',args.executor_manifest,
            '--published-commit',args.published_commit,'--output',str(out/'science'),
            '--input-binding',str(out/'INPUT_BINDING.original.json'),'--input-sha256',args.input_sha256]
        env=os.environ.copy()
        for n in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):env[n]='1'
        env['PYTHONDONTWRITEBYTECODE']='1'
        request={'command':command,'cwd':str(out),'timeout_seconds':RESOURCES['child_wait_seconds'],
            'environment':{k:env[k] for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
                'NUMEXPR_NUM_THREADS','PYTHONDONTWRITEBYTECODE')},'role':ROLE,
            'automatic_retry':False,'one_child_only':True,'source_manifest_sha256':args.source_manifest,'publication':pub}
        save(out/'CHILD_REQUEST.original.json',request)
        start=time.monotonic();timed_out=False
        with (out/'stdout.original').open('xb') as stdout,(out/'stderr.original').open('xb') as stderr:
            child=subprocess.Popen(command,cwd=out,env=env,stdout=stdout,stderr=stderr,start_new_session=True)
            save(out/'CHILD_START.original.json',{'pid':child.pid,'command':command})
            try:code=child.wait(timeout=RESOURCES['child_wait_seconds'])
            except subprocess.TimeoutExpired:
                timed_out=True;os.killpg(child.pid,signal.SIGKILL);code=child.wait()
            finally:
                stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
        process={'exit_code':code,'timed_out':timed_out,'wall_seconds':time.monotonic()-start,
                 'stdout':record(out/'stdout.original'),'stderr':record(out/'stderr.original')}
        save(out/'CHILD_PROCESS.original.json',process)
        if code!=0 or timed_out:raise RuntimeError('Actual child did not complete successfully')
        receipt=json.loads(read(out/'science.RECEIPT.json',16<<20))
        if (receipt['passed'] is not True or receipt['role']!=ROLE or receipt['error'] is not None
                or receipt['finalization_errors']!=[] or receipt['archive']['preservation_passed'] is not True
                or receipt['archive']['full_member_sha_and_eof_crc_checked'] is not True
                or receipt['archive']['archive_record']!=record(out/'science.original.zip',RESOURCES['science_archive_cap_bytes'])):
            raise ValueError('Complete actual scientific receipt and original archive')
        if json.loads(read(out/'stdout.original',4<<20))!=receipt:
            raise ValueError('Actual child full stdout equals its original receipt')
        checked=validate(out/'science',args.source_manifest,args.published_commit,sf)
        save(out/'SUCCESS_RETURN_BEFORE_ASSERT.json',checked)
        if checked['passed'] is not True:raise ValueError('Independent saved-result predicate')
        passed=True
    except BaseException as caught:
        error={'type':type(caught).__name__,'message':str(caught),'traceback':traceback.format_exc()}
        if child is not None and child.poll() is None:
            try:os.killpg(child.pid,signal.SIGKILL);child.wait()
            except BaseException as e:error_row(errors,'stop_started_child',e)
        if created:
            try:save(out/'FAILURE.json',error)
            except BaseException as e:error_row(errors,'failure_retention',e)
        try:write_all(2,(error['traceback']+'\n').encode())
        except BaseException as e:error_row(errors,'stderr',e)
    finally:
        if created:
            try:
                sa=manifest(source,'SOURCE_MANIFEST.json',args.source_manifest)
                ea=manifest(execution,'EXECUTOR_MANIFEST.json',args.executor_manifest)
                save(out/'SOURCE_AFTER.json',{'science':sa,'executor':ea,'unchanged':sf==sa and ef==ea})
                if sf!=sa or ef!=ea:raise ValueError('Frozen source/executor changed')
            except BaseException as e:error_row(errors,'source_after',e)
            try:save(out/'OUTER_RESULT.json',{'passed_before_archive':passed,'role':ROLE,'error':error,
                'finalization_errors':list(errors),'child':process,'science_receipt':receipt,'success_validation':checked})
            except BaseException as e:error_row(errors,'outer_result',e)
            try:archive=preserve(out,out.with_name(out.name+'.original.zip'),RESOURCES['outer_archive_cap_bytes'])
            except BaseException as e:
                error_row(errors,'outer_archive',e);archive={'preservation_passed':False,'within_fixed_cap':False}
            passed=passed and error is None and not errors and archive['preservation_passed'] and archive['within_fixed_cap']
            final={'passed':passed,'role':ROLE,'error':error,'finalization_errors':list(errors),'archive':archive,
                   'total_wall_seconds':time.monotonic()-ENTERED,'normal_actual_complete_durable_exit0_separately_required':True}
            try:save(out.with_name(out.name+'.OUTER_RECEIPT.json'),final)
            except BaseException as e:error_row(errors,'outer_receipt',e);passed=False
            try:write_all(1,(json.dumps(final,sort_keys=True)+'\n').encode())
            except BaseException as e:error_row(errors,'stdout',e);passed=False
    return 0 if passed and not errors else 1


if __name__=='__main__':sys.exit(main())
