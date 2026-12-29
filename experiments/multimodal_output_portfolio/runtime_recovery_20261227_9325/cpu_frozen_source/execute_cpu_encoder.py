"""One normal desktop CPU process; complete original controls, no cloud claims."""
import argparse
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import subprocess
import time
import traceback
from cpu_artifacts import archive
from cpu_environment import source_gate
from gpu_io import canonical, checked, descriptor, hash_file, need, parse, stable, write, sync_directory


def main():
    parser=argparse.ArgumentParser()
    for arg in ('source-manifest-sha256','publication','publication-sha256','binding','binding-sha256'):
        parser.add_argument('--'+arg,required=True)
    args=parser.parse_args();source=Path(__file__).resolve().parent
    plan=parse(stable(source/'CPU_PLAN.json',65536));out=Path(plan['root'])/plan['output']
    out.mkdir(mode=0o700,exist_ok=False);controls=out/'controls';controls.mkdir(mode=0o700)
    start=time.monotonic();cpu=time.process_time();error=None;failures=[];child=None;exit_code=None;inner=None
    inner_raw=None;group_quiet=True
    def save(name,v):return write(controls/name,canonical(v))
    job=os.environ.get('HEPTA_RUNTIME_JOB_ID')
    try:
        need(type(job) is str and re.fullmatch('[0-9a-f]{1,32}-[0-9a-f]{1,8}-[0-9a-f]{1,16}',job),'Real normal parent job')
        before=source_gate(source,args.source_manifest_sha256);save('SOURCE_BEFORE.json',before)
        from cpu_recovery import admit_before,admit_after
        admit_before(source,controls)
        pubraw=stable(Path(args.publication),1<<20);bindingraw=stable(Path(args.binding),1<<20)
        need(descriptor(pubraw)['sha256']==args.publication_sha256 and descriptor(bindingraw)['sha256']==args.binding_sha256,'Actual root controls')
        write(controls/'PUBLICATION.original.json',pubraw);write(controls/'CPU_BINDING.original.json',bindingraw)
        pub,binding=parse(pubraw),parse(bindingraw)
        need(pub['publication_verified'] is True and pub['source_manifest_sha256']==args.source_manifest_sha256
             and pub['commit']=='sha256:'+args.source_manifest_sha256
             and pub['source_publication_kind']=='immutable_runtime_source_package'
             and binding['execution_authorized'] is True and binding['backend']=='desktop-cpu-f32'
             and binding['encoder_source_manifest_sha256']==args.source_manifest_sha256
             and type(binding['preparation_plan_identity']) is str
             and re.fullmatch('[0-9a-f]{64}',binding['preparation_plan_identity'])
             and binding['idempotency_key']==plan['idempotency_key'] and binding['expected_fresh_forwards']==28
             and binding['automatic_retry'] is False,'Published one-shot independent CPU profile')
        lockraw=checked(Path(binding['encoder_lock']['path']),binding['encoder_lock'],2<<20)
        lock=parse(lockraw);write(controls/'ENCODER_LOCK.original.json',lockraw)
        need(lock['schema']=='ndu.modal4.cpu-encoder-lock.v1' and lock['locked'] is True
             and lock['backend']=='desktop-cpu-f32' and lock['preparation_plan_identity'] is None
             and lock['source_manifest_sha256']==args.source_manifest_sha256
             and binding['model_revision']==lock['model_revision']
             and lock['environment_requirement']==binding['environment_requirement'], 'Preselection CPU lock, no circular plan identity')
        # This helper checks actual successful metadata normal and eleven original source texts.
        from cpu_lock import validate_lock
        admission=validate_lock(lock,source,args.source_manifest_sha256)
        save('ENVIRONMENT_ADMISSION.json',admission)
        environment_index=[]
        for group in ('normal','originals'):
            for name,record in sorted(lock['environment_actual'][group].items()):
                filename='environment_actual/'+group+'_'+name+'.original'
                raw=checked(Path(record['path']),record,20<<20)
                write(controls/filename,raw)
                environment_index.append({'group':group,'key':name,'name':filename,'original':record})
        save('ENVIRONMENT_ORIGINAL_INDEX.json',environment_index)
        need(Path(args.binding).name=='CPU_BINDING.json' and Path(args.binding).is_absolute(), 'Fixed flat public input binding')
        public_root=Path(args.binding).parent
        input_records=[{'name':'CPU_BINDING.json',**descriptor(bindingraw)},
            {'name':'GPU_INPUT_MANIFEST.json',**{k:binding['public_manifest'][k] for k in ('bytes','sha256')}}]
        public_raw=checked(public_root/'GPU_INPUT_MANIFEST.json',binding['public_manifest'],256<<10)
        write(controls/'PUBLIC_INPUT_MANIFEST.original.json',public_raw)
        public=parse(public_raw)
        source_public_raw=checked(public_root/'SOURCE_PUBLIC_MANIFEST.json',public['source_public_manifest'],256<<10)
        write(controls/'SOURCE_PUBLIC_MANIFEST.original.json',source_public_raw)
        input_records.append({'name':'SOURCE_PUBLIC_MANIFEST.json',**{k:public['source_public_manifest'][k] for k in ('bytes','sha256')}})
        input_records.extend({'name':r['name'],**{k:r['source'][k] for k in ('bytes','sha256')}} for r in binding['inputs'])
        need(len(input_records)==31 and len({x['name'] for x in input_records})==31,'Thirty-one exact public request files')
        namespace=set()
        for p in public_root.rglob('*'):
            need(not p.is_symlink(),'No public input symlink')
            if p.is_file():namespace.add(p.relative_to(public_root).as_posix())
            need(len(namespace)<=31,'Bounded public-only staging namespace')
        need(namespace=={r['name'] for r in input_records},'Exact thirty-one public files; no private target staging')
        from cpu_inputs import inputs
        admitted_public,_=inputs(public_root,binding)
        need(public['model_freeze_identity']==binding['model_freeze_identity']==lock['model_freeze_identity'], 'Fixed B checkpoint before seven-window selection')
        input_before={r['name']:descriptor(checked(public_root/r['name'],r,1<<20)) for r in input_records}
        save('PUBLIC_INPUT_BEFORE.json',input_before)
        need(shutil.disk_usage(out).free>=plan['minimum_free_bytes'],'Eight-GiB original-prefix disk bound')
        env={k:'1' for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS','RAYON_NUM_THREADS')}
        env.update(PATH='/usr/bin:/bin',PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1',
            HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',TOKENIZERS_PARALLELISM='false',
            CUDA_VISIBLE_DEVICES='',HEPTA_RUNTIME_JOB_ID=job,HEPTA_PUBLIC_INPUT_ROOT=str(public_root),
            CPU28_SOURCE_MANIFEST_SHA256=args.source_manifest_sha256,CPU28_BINDING_SHA256=args.binding_sha256)
        bootstrap="import sys,runpy;sys.path.insert(0,sys.argv[1]);runpy.run_path(sys.argv[1]+'/run_cpu_encoder.py',run_name='__main__')"
        command=[plan['python'],'-I','-B','-u','-c',bootstrap,str(source)]
        affinity=sorted(os.sched_getaffinity(0));need(affinity,'Nonempty allowed CPU set')
        def limits():
            os.sched_setaffinity(0,{affinity[0]})
            resource.setrlimit(resource.RLIMIT_CPU,(plan['cpu_seconds'],plan['cpu_hard_seconds']))
            resource.setrlimit(resource.RLIMIT_FSIZE,(plan['archive_bytes'],plan['archive_bytes']))
            resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        save('CHILD_REQUEST.json',{'argv':command,'env':env,'normal_job':job,'timeout_seconds':plan['child_wait_seconds'],
             'CPU_rlimit':[plan['cpu_seconds'],plan['cpu_hard_seconds']],'affinity':[affinity[0]],
             'normal_memory_max_bytes':plan['memory_max_bytes'],'hard_GPU_memory_limit_claimed':False,
             'GPU_used':False,'address_space_limit_inherited_unchanged':True})
        with (controls/'CHILD_STDOUT.original').open('xb') as stdout,(controls/'CHILD_STDERR.original').open('xb') as stderr:
            child=subprocess.Popen(command,cwd=out,env=env,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
                start_new_session=True,preexec_fn=limits)
            save('CHILD_START.json',{'pid':child.pid,'process_group':child.pid,'normal_job':job})
            launched=time.monotonic();stop_reason=None
            while child.poll() is None:
                if time.monotonic()-launched>plan['child_wait_seconds']:stop_reason='child_wait_boundary'
                elif max(os.fstat(stdout.fileno()).st_size,os.fstat(stderr.fileno()).st_size)>plan['log_bytes_per_stream']:
                    stop_reason='stream_byte_boundary'
                if stop_reason:
                    os.killpg(child.pid,signal.SIGTERM)
                    try:child.wait(timeout=5)
                    except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=10)
                    break
                try:child.wait(timeout=0.25)
                except subprocess.TimeoutExpired:pass
            exit_code=child.returncode
            stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
            sync_directory(controls)
            group_quiet=False
            try:os.killpg(child.pid,0)
            except ProcessLookupError:group_quiet=True
            save('CHILD_PROCESS.json',{'exit_code':exit_code,'stop_reason':stop_reason,'process_group_quiet':group_quiet,
                'wall_seconds':time.monotonic()-launched,'normal_job':job,
                'stdout':hash_file(controls/'CHILD_STDOUT.original',9<<20,lambda:None),
                'stderr':hash_file(controls/'CHILD_STDERR.original',9<<20,lambda:None)})
        need(exit_code==0 and stop_reason is None and group_quiet,'Complete one child process, no retry')
        inner_raw=stable(out/'CPU_ENCODER_RECEIPT.json',1<<20);inner=parse(inner_raw)
        write(controls/'CPU_ENCODER_RECEIPT.original.json',inner_raw)
        need(inner['passed'] is True and inner['archive_finalization_errors']==[]
             and inner['process']['passed'] is True and inner['process']['error'] is None
             and not inner['process']['finalization_errors'] and inner['archive'] is not None,'Original complete scientific/archival success')
        after={r['name']:descriptor(checked(public_root/r['name'],r,1<<20)) for r in input_records}
        need(after==input_before,'All public input bytes unchanged');save('PUBLIC_INPUT_AFTER.json',after)
        admit_after(source,controls)
    except BaseException as exc:error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        if child is not None:
            try:
                # Only this attempt's own newly created process group is eligible.
                try:os.killpg(child.pid,0)
                except ProcessLookupError:group_quiet=True
                else:
                    os.killpg(child.pid,signal.SIGKILL)
                    if child.poll() is None:child.wait(timeout=10)
                    group_quiet=False
                    failures.append({'stage':'owned_descendant_group','error':'Group existed at finalization and was stopped; not successful'})
            except BaseException as exc:failures.append({'stage':'owned_child_stop','error':repr(exc)})
        # A failed numerical attempt may already have a complete failed archive.
        # Preserve that raw receipt and its real pin instead of dropping it behind exit0.
        if inner_raw is None and (out/'CPU_ENCODER_RECEIPT.json').exists():
            try:
                inner_raw=stable(out/'CPU_ENCODER_RECEIPT.json',1<<20)
                write(controls/'CPU_ENCODER_RECEIPT.original.json',inner_raw)
                inner=parse(inner_raw)
            except BaseException as exc:failures.append({'stage':'inner_failed_receipt','error':repr(exc)})
        try:save('SOURCE_AFTER.json',source_gate(source,args.source_manifest_sha256))
        except BaseException as exc:failures.append({'stage':'source_after','error':repr(exc)})
        process={'schema':'ndu.cpu28.normal-process.v1','passed':error is None and not failures,'error':error,
            'scope':'outer_admission_and_child_completion_before_controls_archive','archive_success_claimed':False,
            'finalization_errors':failures,'normal_job':job,'wall_seconds':time.monotonic()-start,
            'self_cpu_seconds':time.process_time()-cpu,'child_exit_code':exit_code}
        save('PROCESS.json',process)
        original_archive=None;archive_failures=[]
        try:original_archive=archive(controls,out/'CPU_CONTROLS.original.zip')
        except BaseException as exc:archive_failures.append({'stage':'controls_archive','error':repr(exc)})
        receipt={'schema':'ndu.cpu28.normal-receipt.v1',
            'passed':process['passed'] and original_archive is not None and not archive_failures,
            'archive_finalization_errors':archive_failures,'normal_job':job,
            'source_manifest_sha256':args.source_manifest_sha256,'binding_sha256':args.binding_sha256,
            'scientific_archive':None if inner is None else inner['archive'],'controls_archive':original_archive,
            'process':process,'automatic_retry':False,'backend':'desktop-cpu-f32'}
        write(out/'CPU_PROFILE_RECEIPT.json',canonical(receipt))
        print(__import__('json').dumps(receipt,sort_keys=True,separators=(',',':')))
    if not receipt['passed']:raise SystemExit(1)


if __name__=='__main__':main()
