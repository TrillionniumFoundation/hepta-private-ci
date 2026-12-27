"""One normal G/R/operator-T/S job, complete streams and two archives."""
import argparse
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import time
import traceback
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
PACKAGE_ROOT=HERE.parent
ROOT=PACKAGE_ROOT/'frozen_source'
sys.path[:0]=[str(HERE),str(ROOT/'source')]
from n7_bootstrap import paths
paths()
from actor72_io import read,write,save,record,copy_members,identity,error_row,write_all
from n7_runtime_io import preserve,manifest
from n7_supervise import run_child
from n7_contract import (ROOT as DECLARED_ROOT,STAGES,stage_root,PYTHON,
    ADDRESS_SPACE,CONTROL_ARCHIVE,STREAM_CAP,actual_matrix)
from n7_artifacts import require_success_archive,child_products


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stage',choices=tuple(STAGES),required=True)
    for name in ('source-manifest','executor-manifest','published-commit','publication-sha256','input-binding-sha256'):
        ap.add_argument('--'+name,required=True)
    for name in ('output','publication','input-binding'):ap.add_argument('--'+name,type=Path,required=True)
    args=ap.parse_args();stage=args.stage;spec=STAGES[stage];out=args.output
    if (PACKAGE_ROOT!=Path(DECLARED_ROOT) or out!=stage_root(stage)
            or any(p.is_symlink() for p in (out,*out.parents))
            or sys.executable!=PYTHON or tuple(sys.version_info[:3])!=(3,14,4)):
        raise ValueError('Exact ROG frozen profile and interpreter; no alternate host/run')
    os.umask(0o077);out.mkdir(exist_ok=False);control=out/'control';control.mkdir()
    began=time.monotonic();errors=[];failure=None;passed=False;child=None;science_receipt=None
    source_files=executor_files=None;archive=None;failed_prefix=None;envstate=None
    try:
        source_files=manifest(ROOT,'SOURCE_MANIFEST.json',args.source_manifest)
        executor_files=manifest(HERE,'EXECUTOR_MANIFEST.json',args.executor_manifest)
        plan=json.loads(read(ROOT/'PLAN.json',1<<20))
        if (plan['schema']!='ndu.modal4.n7.execution-plan.v2'
                or plan['root']!=str(PACKAGE_ROOT) or plan['stages']!=STAGES
                or plan['automatic_stage_chain_or_retry'] is not False):
            raise ValueError('Exact preregistered limits and independent stage authority')
        resource.setrlimit(resource.RLIMIT_AS,(ADDRESS_SPACE,ADDRESS_SPACE))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        cpu=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu[0]})
        if os.getpriority(os.PRIO_PROCESS,0)<15:os.nice(15-os.getpriority(os.PRIO_PROCESS,0))
        free=shutil.disk_usage(out).free
        save(control/'OUTER_ADMISSION.json',{'free_bytes':free,'minimum_free_bytes':spec['minimum_free_bytes'],
            'affinity':sorted(os.sched_getaffinity(0)),'address_space_bytes':ADDRESS_SPACE,
            'nice':os.getpriority(os.PRIO_PROCESS,0),'limits_are_upper_bounds_not_benchmarks':True})
        if free<spec['minimum_free_bytes']:raise ValueError('Fixed disk reserve; retain failure without retry')
        pubraw=read(args.publication,1<<20);inputraw=read(args.input_binding,16<<20)
        if identity(pubraw)['sha256']!=args.publication_sha256 or identity(inputraw)['sha256']!=args.input_binding_sha256:
            raise ValueError('Actual immutable normal controls')
        publication=json.loads(pubraw)
        if (publication['schema']!='ndu.modal4.n7.publication.v2' or publication['stage']!=stage
                or publication['commit']!=args.published_commit
                or publication['source_manifest_sha256']!=args.source_manifest
                or publication['executor_manifest_sha256']!=args.executor_manifest
                or publication['authorize_once']!=spec['normal_key'] or publication['automatic_followup'] is not False):
            raise ValueError('Root authorized only this exact normal stage')
        source_copy=copy_members(ROOT,control/'source',source_files,'SOURCE_MANIFEST.json')
        copy_members(HERE,control/'execution',executor_files,'EXECUTOR_MANIFEST.json')
        write(control/'PUBLICATION.original.json',pubraw);write(control/'INPUT_BINDING.original.json',inputraw)
        command=[PYTHON,'-I','-B',str(source_copy/'source/run_n7.py'),'--stage',stage,
            '--source-manifest',args.source_manifest,'--executor-manifest',args.executor_manifest,
            '--published-commit',args.published_commit,'--publication',str(control/'PUBLICATION.original.json'),
            '--publication-sha256',args.publication_sha256,'--input-binding',str(control/'INPUT_BINDING.original.json'),
            '--input-binding-sha256',args.input_binding_sha256,'--output',str(out/'science')]
        if stage=='S':
            origin=json.loads(read(source_copy/'vendor_b2/bindings/NATIVE_ORIGIN.json',65536))
            original=read(origin['binding']['binary_path'],16<<20,
                {'bytes':origin['binary_bytes'],'sha256':origin['binding']['binary_sha256']})
            destination=control/'ndu-finite-law-numeric';pin=write(destination,original);os.chmod(destination,0o700)
            if record(destination,16<<20)!=pin:raise ValueError('Exact single-link executable copy')
            binding=dict(origin['binding'],binary_path=str(destination))
            bpin=save(control/'NATIVE_BINDING.json',binding)
            save(control/'NATIVE_COPY_RETURN.json',{'source':origin['binding']['binary_path'],'copy':pin,
                'compile_runs':0,'copy_is_not_a_native_session':True})
            command+=['--native-binding',str(control/'NATIVE_BINDING.json'),'--native-binding-sha256',bpin['sha256']]
        child=run_child(command,source_copy,control,wait_seconds=spec['child_wait_seconds'],stream_cap=STREAM_CAP)
        if (child['exit_code']!=0 or child['timed_out'] or child['stream_limit_exceeded']
                or child['supervision_errors'] or child['full_streams'] is not True):
            raise ValueError('Actual child failed; original prefix and full returned streams remain')
        result,proof=child_products(out,stage=stage,source_sha=args.source_manifest,executor_sha=args.executor_manifest,
            source_files=source_files,executor_files=executor_files)
        science_receipt=proof['receipt'];study=result['study'];matrix=actual_matrix(result['freeze'])
        if stage=='G':
            if (study['storage_complete'] is not True or study['scientific_target_source_reads']!=0
                    or sum(x['phase']['counts']['named_calls'] for x in study['inputs'].values())!=119
                    or sum(item['phase']['counts']['named_calls'] for row in study['predictions'].values() for item in row.values())!=matrix['generation_named']):
                raise ValueError('All predeclared G phases and zero scientific target access')
        elif stage=='R':
            if (study['passed'] is not True or study['full_payload_readback']['all7_all4arms_complete'] is not True
                    or study['full_payload_readback']['payloads_read_in_full']!=matrix['hard_payloads']
                    or study['new_model_codec_target_calls']!=0):raise ValueError('Whole independent R')
        elif stage=='T':
            if (study['passed'] is not True or study['accepted_distinct_originals']!={'descriptors':7,'payloads':28}
                    or study['destination_full_readbacks']!=35 or study['scientific_decode_score_model_calls']!=0):
                raise ValueError('Operator installation is complete and distinct from scientific scoring')
        else:
            envroot=control/'OUTER_READBACK_ENVIRONMENT';envroot.mkdir()
            from mm4_environment import before,after
            envstate=before(ROOT/'vendor_b2',envroot)
            from n7_readback import scoring
            saved=scoring(study,result['freeze'],root=out/'science/scored',source_sha=args.source_manifest)
            save(control/'INDEPENDENT_SCORING_READBACK.json',saved)
            after(envstate,envroot);envstate=None
        save(control/'SUCCESS_GATE_RETURN.json',{'stage':stage,'passed':True,'matrix':matrix,
            'normal_terminal_still_required':True,'no_automatic_followup':True})
        passed=True
    except BaseException as exc:
        failure={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
        try:save(control/'OUTER_FAILURE.json',failure)
        except BaseException as err:error_row(errors,'outer_failure_retention',err)
        try:write_all(2,(failure['traceback']+'\n').encode())
        except BaseException as err:error_row(errors,'stderr',err)
    finally:
        if envstate is not None:
            try:
                from mm4_environment import after
                after(envstate,control/'OUTER_READBACK_ENVIRONMENT')
            except BaseException as exc:error_row(errors,'outer_readback_environment_after',exc)
        if (out/'science').is_dir() and not (out/'science.original.zip').exists():
            failed_prefix=preserve(out/'science',out/'science.FAILED_PREFIX.original.zip',spec['science_archive_bytes'])
            try:save(control/'FAILED_SCIENCE_ARCHIVE_RETURN.json',failed_prefix)
            except BaseException as exc:error_row(errors,'failed_science_retention',exc)
        for label,path,mf,wanted,before_files in (
                ('SOURCE',ROOT,'SOURCE_MANIFEST.json',args.source_manifest,source_files),
                ('EXECUTOR',HERE,'EXECUTOR_MANIFEST.json',args.executor_manifest,executor_files)):
            try:
                files=manifest(path,mf,wanted)
                save(control/(label+'_AFTER.json'),{'manifest_sha256':wanted,'files':files,'unchanged':files==before_files})
                if files!=before_files:raise ValueError('Frozen '+label+' changed')
            except BaseException as exc:error_row(errors,label+'_after',exc)
        try:save(control/'EXECUTION.json',{'stage':stage,'passed_before_archive':passed,'error':failure,
            'finalization_errors':list(errors),'actual_child':child,'elapsed_seconds':time.monotonic()-began,
            'automatic_retry_or_stage_followup':False})
        except BaseException as exc:error_row(errors,'execution_retention',exc)
        archive=preserve(control,out/'control.original.zip',CONTROL_ARCHIVE)
        try:require_success_archive(archive)
        except BaseException as exc:error_row(errors,'complete_control_archive',exc)
        receipt={'schema':'ndu.modal4.n7.outer-receipt.v2','stage':stage,'passed':passed and failure is None and not errors,
            'error':failure,'finalization_errors':errors,'archive':archive,
            'science_archive':None if science_receipt is None else science_receipt['archive'],
            'failed_science_prefix':failed_prefix,'automatic_followup':False}
        save(out/'OUTER_RECEIPT.json',receipt)
    print(json.dumps({'stage':stage,'passed':receipt['passed'],'control_archive':archive['archive_record'],
        'science_archive':None if science_receipt is None else science_receipt['archive']['archive_record']},sort_keys=True))
    return 0 if receipt['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
