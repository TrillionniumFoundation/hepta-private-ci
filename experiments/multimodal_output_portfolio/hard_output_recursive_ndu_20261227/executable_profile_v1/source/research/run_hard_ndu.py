"""One isolated scientific child; full fresh numerical returns and failure prefix."""
import time
ENTERED=time.monotonic()
import argparse
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import traceback
sys.dont_write_bytecode=True
SOURCE=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(SOURCE/p) for p in ('research','native','prior_audit','prior_c/runner','prior_c/source','prior_c/vendor')]
from actor72_io import read,write,save,record,identity,manifest,preserve,write_all,error_row
from hn_contract import PROFILE,ROLE,RESOURCES,FD,NATIVE,CLAIMS


def imported_sources(files):
    result={}
    for name,module in sorted(sys.modules.copy().items()):
        p=getattr(module,'__file__',None)
        if p is None:continue
        p=Path(p).resolve()
        if p.is_relative_to(SOURCE):
            rel=p.relative_to(SOURCE).as_posix()
            if rel not in files or record(p,1<<20)!=files[rel]:
                raise ValueError('Actually imported source changed: '+name)
            result[name]={'relative':rel,**files[rel]}
    if any(n=='torch' or n.startswith('transformers') for n in sys.modules):
        raise ValueError('No foundation encoder dependency in saved-hard numeric study')
    return result


def main():
    parser=argparse.ArgumentParser()
    for name in ('source-manifest','executor-manifest','published-commit','input-sha256'):
        parser.add_argument('--'+name,required=True)
    for name in ('output','input-binding'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();out=args.output
    if out!=SOURCE.parent/'science' or not out.is_absolute():
        raise ValueError('Exactly new science sibling of copied source')
    os.umask(0o077);out.mkdir(parents=False,exist_ok=False)
    error=None;errors=[];passed=False;sf=None;before=None;runtime=None;lock=None
    work_start=None;work_seconds=None;state={};store=None;recorder=None;close=None;readback=None
    phase_times=[];finish_attempted=False
    setup={'source':False,'environment':False,'prior_C_and_audit':False,'native_binary':False,
           'study_returned':False,'native_closed':False,'group_closed':False,'complete_typed_readback':False}
    try:
        sf=manifest(SOURCE,'SOURCE_MANIFEST.json',args.source_manifest);setup['source']=True
        protocol=json.loads(read(SOURCE/'PROTOCOL.json',1<<20))
        if protocol['schema']!=PROFILE+':protocol' or protocol['resources']!=RESOURCES or protocol['FD']!=FD:
            raise ValueError('Frozen actual hard-NDU profile and FD contract')
        raw=read(args.input_binding,65536);write(out/'INPUT_BINDING.original.json',raw)
        inp=json.loads(raw)
        if (identity(raw)['sha256']!=args.input_sha256 or inp!={
                'schema':PROFILE+':input','execution_authorized':True,
                'source_commit':args.published_commit,'source_manifest_sha256':args.source_manifest,
                'executor_manifest_sha256':args.executor_manifest,
                'prior_fixed_sha256':record(SOURCE/'bindings/PRIOR_FIXED.json',1<<20)['sha256']}):
            raise ValueError('Actual independent root input and exact admitted source')
        resource.setrlimit(resource.RLIMIT_AS,(RESOURCES['address_space_bytes'],)*2)
        resource.setrlimit(resource.RLIMIT_CPU,(RESOURCES['cpu_soft_seconds'],RESOURCES['cpu_hard_seconds']))
        resource.setrlimit(resource.RLIMIT_FSIZE,(RESOURCES['outer_archive_cap_bytes'],)*2)
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        allowed=sorted(os.sched_getaffinity(0))
        if not allowed:raise ValueError('Allowed CPU required')
        os.sched_setaffinity(0,{allowed[0]})
        save(out/'LIMITS_RETURN_BEFORE_ASSERT.json',{'affinity_before':allowed,
            'affinity_after':sorted(os.sched_getaffinity(0)),
            'limits':{n:list(resource.getrlimit(getattr(resource,n))) for n in
                      ('RLIMIT_AS','RLIMIT_CPU','RLIMIT_FSIZE','RLIMIT_CORE')}})
        disk=shutil.disk_usage(out)
        save(out/'DISK_RETURN_BEFORE_ASSERT.json',{'free':disk.free,'minimum':RESOURCES['minimum_free_disk_bytes']})
        if disk.free<RESOURCES['minimum_free_disk_bytes']:raise ValueError('Fixed new-output disk reserve')
        import natural400_runtime as runtime
        lock=json.loads(read(SOURCE/'prior_c/bindings/ENVIRONMENT_LOCK.json',65536))
        save(out/'ENVIRONMENT_PREFLIGHT.json',runtime.preflight(lock))
        import numpy as np
        before=runtime.before(lock,np);save(out/'ENVIRONMENT_BEFORE.json',before);setup['environment']=True
        work_start=time.monotonic()
        def gate():
            if time.monotonic()-work_start>=RESOURCES['work_seconds']:
                raise TimeoutError('Fixed complete study work budget before next operation')
        from hn_prior import admit
        start=time.monotonic();cpu=time.process_time()
        admitted=admit(SOURCE,out/'prior_admission',gate)
        phase_times.append({'phase':'saved_C_and_readonly_admission','wall_seconds':time.monotonic()-start,
                            'cpu_seconds':time.process_time()-cpu})
        setup['prior_C_and_audit']=True
        gate()
        native_source=Path(NATIVE['path']);pin={k:NATIVE[k] for k in ('bytes','sha256')}
        binary=out/'ndu-finite-law-numeric'
        write(binary,read(native_source,16<<20,pin));binary.chmod(0o700)
        save(out/'NATIVE_BINARY_BEFORE.json',{'source_path':str(native_source),'copy_path':str(binary),
             'source_record':record(native_source,16<<20),'copy_record':record(binary,16<<20),
             'build_source_manifest_sha256':NATIVE['build_source_manifest_sha256']})
        if record(binary,16<<20)!=pin:raise ValueError('Existing exact native binary copy')
        setup['native_binary']=True
        from n4_retention import Store
        from n4_return_pack import PURE_PROFILE
        from hn_recording import Recorder
        from hn_study import run_study
        from hn_readback import verify
        remaining=RESOURCES['work_seconds']-(time.monotonic()-work_start)
        if remaining<=0:raise TimeoutError('No work remains after saved-source admission')
        store=Store(out/'records',pure_profile=PURE_PROFILE,seconds=remaining,raw_cap=RESOURCES['raw_cap_bytes'])
        recorder=Recorder(store);state={'recorder':recorder}
        start=time.monotonic();cpu=time.process_time()
        value=run_study(state,admitted,binary);setup['study_returned']=True
        setup['native_closed']=state['client'].closed and not state['client'].failed
        phase_times.append({'phase':'new_hard_NDU_and_two_FD','wall_seconds':time.monotonic()-start,
                            'cpu_seconds':time.process_time()-cpu})
        start=time.monotonic();cpu=time.process_time()
        finish_attempted=True;recorder.finish()
        close=store.close();save(out/'CLOSE_RETURN.original.json',close);setup['group_closed']=True
        readback=verify(store.root,state,close)
        save(out/'COMPLETE_TYPED_READBACK.json',readback);setup['complete_typed_readback']=True
        phase_times.append({'phase':'new_group_close_and_whole_typed_readback','wall_seconds':time.monotonic()-start,
                            'cpu_seconds':time.process_time()-cpu})
        work_seconds=time.monotonic()-work_start
        if work_seconds>=RESOURCES['work_seconds']:raise TimeoutError('Complete readback exceeds fixed work budget')
        bars=value['baseline']['parameter_bars']
        fd=[{k:r[k] for k in ('analytic','finite_difference','absolute_error','relative_scale','threshold',
             'plus_root','minus_root','step','finite','nonzero_signal','within_frozen_tolerance')}
            for r in value['FD']]
        kernel={'schema':PROFILE+':summary','passed':True,'study_identity':value['identity'],
                'source_cache_identity':value['source_cache_identity'],
                'source_physical_owner_identity':value['source_physical_owner_identity'],
                'source_tree_identity':value['source_tree_identity'],
                'source_static_tree_identity':value['source_static_tree_identity'],
                'baseline_recursive_NDU':value['baseline_recursive_NDU'],
                'same_owner_saved_static_NDU':value['same_owner_saved_static_NDU'],
                'baseline_minus_static':value['baseline_minus_static'],
                'original_saved_external_CE':value['original_saved_external_CE'],'FD':fd,
                'parameter_bar_words':sum(v.size for v in bars.values()),
                'parameter_bars':{k:{'shape':list(v.shape),'dtype':v.dtype.str,
                    'raw_le_hex':v.tobytes(order='C').hex(),'word_hex':[float(x).hex() for x in v.flat]} for k,v in bars.items()},
                'new_linearize':100,'new_VJP':20,'original_G_status':'FAILED','parameter_updates':0}
        save(out/'KERNEL_SUMMARY.json',kernel)
        save(out/'IMPORTED_SOURCES.json',imported_sources(sf))
        save(out/'RESULT.json',{'schema':PROFILE+':result','passed':True,'role':ROLE,
            'source_manifest_sha256':args.source_manifest,'published_commit':args.published_commit,
            'input_sha256':args.input_sha256,'claims':CLAIMS,'FD_contract':FD,
            'kernel_file':record(out/'KERNEL_SUMMARY.json',16<<20),
            'complete_readback_file':record(out/'COMPLETE_TYPED_READBACK.json',16<<20),
            'work_wall_seconds':work_seconds,'actual_normal_and_archives_separately_required':True})
        passed=True
    except BaseException as caught:
        error={'type':type(caught).__name__,'message':str(caught),'traceback':traceback.format_exc(),'setup':dict(setup)}
        try:save(out/'FAILURE.json',error)
        except BaseException as e:error_row(errors,'failure_retention',e)
        try:write_all(2,(error['traceback']+'\n').encode())
        except BaseException as e:error_row(errors,'stderr',e)
    finally:
        client=state.get('client')
        if client is not None and not client.closed:
            try:
                if recorder is not None:recorder.scope='native_session'
                client.abort()
            except BaseException as e:error_row(errors,'native_abort',e)
        if recorder is not None and not finish_attempted:
            finish_attempted=True
            try:recorder.finish()
            except BaseException as e:error_row(errors,'actual_ledger_finish',e)
        if store is not None and not store.close_attempted:
            try:close=store.close()
            except BaseException as e:error_row(errors,'group_close',e)
        if recorder is not None:
            try:save(out/'ACTUAL_COUNTS.json',recorder.record())
            except BaseException as e:error_row(errors,'actual_counts',e)
        if store is not None:
            for name,get in (('RETENTION_TIMING.json',store.timing_report),
                             ('CLOSE_PREFIX.original.json',lambda:store.close_report)):
                try:save(out/name,get())
                except BaseException as e:error_row(errors,name,e)
        if setup['native_binary']:
            try:
                after={'source_record':record(Path(NATIVE['path']),16<<20),
                       'copy_record':record(out/'ndu-finite-law-numeric',16<<20)}
                save(out/'NATIVE_BINARY_AFTER.json',after)
                if any(v!={k:NATIVE[k] for k in ('bytes','sha256')} for v in after.values()):
                    raise ValueError('Native binary changed')
            except BaseException as e:error_row(errors,'native_binary_after',e)
        if before is not None:
            try:save(out/'ENVIRONMENT_AFTER.json',runtime.after(lock,before))
            except BaseException as e:error_row(errors,'environment_after',e)
        try:
            after=manifest(SOURCE,'SOURCE_MANIFEST.json',args.source_manifest)
            save(out/'SOURCE_AFTER.json',{'files':after,'unchanged':sf==after})
            if sf!=after:raise ValueError('Original frozen source changed')
            save(out/'IMPORTED_SOURCES_AFTER.json',imported_sources(after))
        except BaseException as e:error_row(errors,'source_after',e)
        usage=resource.getrusage(resource.RUSAGE_SELF);children=resource.getrusage(resource.RUSAGE_CHILDREN)
        process={'status':'PASSED' if passed and error is None and not errors else 'FAILED','role':ROLE,
            'error':error,'finalization_errors':list(errors),'setup':setup,
            'scientific_return_received':state.get('result') is not None,'work_wall_seconds':work_seconds,
            'wall_before_archive':time.monotonic()-ENTERED,'phases':phase_times,
            'user_cpu_seconds':usage.ru_utime,'system_cpu_seconds':usage.ru_stime,'max_rss_kib':usage.ru_maxrss,
            'native_children_user_cpu_seconds':children.ru_utime,'native_children_system_cpu_seconds':children.ru_stime,
            'native_children_max_rss_kib':children.ru_maxrss,'normal_success_separately_required':True}
        try:save(out/'PROCESS.json',process)
        except BaseException as e:error_row(errors,'process',e)
        try:archive=preserve(out,out.parent/'science.original.zip',RESOURCES['science_archive_cap_bytes'])
        except BaseException as e:
            error_row(errors,'archive',e);archive={'preservation_passed':False,'within_fixed_cap':False}
        passed=passed and error is None and not errors and archive['preservation_passed'] and archive['within_fixed_cap']
        receipt={'passed':passed,'role':ROLE,'error':error,'finalization_errors':list(errors),
                 'archive':archive,'total_wall_seconds':time.monotonic()-ENTERED,
                 'normal_actual_complete_durable_exit0_separately_required':True}
        try:save(out.parent/'science.RECEIPT.json',receipt)
        except BaseException as e:error_row(errors,'receipt',e);passed=False
        try:write_all(1,(json.dumps(receipt,sort_keys=True)+'\n').encode())
        except BaseException as e:error_row(errors,'stdout',e);passed=False
    return 0 if passed and not errors else 1


if __name__=='__main__':sys.exit(main())
