"""Single independent saved-C audit. No candidate entry is imported or called."""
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
SOURCE=Path(__file__).resolve().parent
sys.path[:0]=[str(SOURCE),str(SOURCE/'vendor')]
from actor72_io import save,write,read,record,manifest,preserve,error_row,identity
from ca_contract import ROOT,C_OUTPUT,C_JOB,C_SOURCE,C_EXECUTOR,C_COMMIT,SCHEMA,LIMITS


class NoScientificImports:
    def find_spec(self,fullname,path=None,target=None):
        root=fullname.split('.')[0]
        denied=(root in {'torch','transformers','qvi_batch','native_weighted_adapter','native_c0_client',
            'ndu_weighted_driver','actor72_external_ce','actor72_hard_cache','a72_consumer','a72_prior_generation',
            'a72g_study','a72g_inputs','a72g_target_gate','memory_codec','neural_media_codecs'}
            or root.startswith('natural400_') and root!='natural400_common')
        if denied: raise ImportError('Read-only audit forbids scientific import: '+fullname)
        return None


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--source-manifest',required=True)
    parser.add_argument('--input-sha256',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(); out=args.output
    if out != ROOT/'first_readback_v1' or SOURCE != ROOT/'source':
        raise ValueError('Frozen independent source/output location')
    os.umask(0o077); out.mkdir(parents=False,exist_ok=False)
    rows=[]; error=None; errors=[]; sf=None; result=None; admitted=None; returns=None
    phases=[]
    def gate():
        if time.monotonic()-ENTERED>=LIMITS['work_seconds']: raise TimeoutError('Fixed independent read-only budget')
    def check(label,value):
        ok=bool(value)
        rows.append({'check':label,'passed':ok})
        if not ok: raise ValueError('Independent saved-C check: '+label)
    try:
        sf=manifest(SOURCE,'SOURCE_MANIFEST.json',args.source_manifest)
        save(out/'SOURCE_BEFORE.json',{'files':sf,'manifest_sha256':args.source_manifest})
        inpraw=read(ROOT/'INPUT_BINDING.json',1<<20)
        check('fixed independent input',identity(inpraw)['sha256']==args.input_sha256)
        write(out/'INPUT_BINDING.original.json',inpraw); inputs=json.loads(inpraw)
        check('original C authorized read-only source',inputs['schema']=='ndu.actor72.independent-C-readonly.input.v1'
              and inputs['original_C_job']==C_JOB and inputs['original_C_output']==str(C_OUTPUT)
              and inputs['readonly_authorized_by_root'] is True and inputs['new_scientific_calls']==0)
        if shutil.disk_usage(out).free<LIMITS['free_bytes']: raise ValueError('Independent read-only free disk reserve')
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        resource.setrlimit(resource.RLIMIT_AS,(LIMITS['memory_bytes'],)*2)
        resource.setrlimit(resource.RLIMIT_FSIZE,(LIMITS['file_cap'],)*2)
        resource.setrlimit(resource.RLIMIT_CPU,(LIMITS['work_seconds']+5,LIMITS['work_seconds']+6))
        allowed=sorted(os.sched_getaffinity(0)); os.sched_setaffinity(0,{allowed[0]})
        save(out/'AUDIT_LIMITS.json',{'affinity_before':allowed,'affinity_after':sorted(os.sched_getaffinity(0)),
             'resources':LIMITS,'normal_job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID')})
        sys.meta_path.insert(0,NoScientificImports())
        from ca_admission import admit
        phase=time.monotonic(); admitted=admit(inputs,out,check,gate)
        phases.append({'phase':'complete_C_normal_source_archives_and_composed_provenance','wall_seconds':time.monotonic()-phase})
        gate()
        from ca_returns import audit
        phase=time.monotonic(); returns=audit(admitted,out,check,gate)
        phases.append({'phase':'all_inert_typed_returns_and_72_original_gradient_words','wall_seconds':time.monotonic()-phase})
        gate()
        import numpy as np
        save(out/'AUDIT_ENVIRONMENT.json',{'python':sys.version,'executable':str(Path(sys.executable).resolve()),
            'numpy_version':np.__version__,'numpy_file':str(Path(np.__file__).resolve()),
            'python_identity':record(Path(sys.executable).resolve(),64<<20),
            'numpy_source_identity':record(Path(np.__file__).resolve(),1<<20),
            'imported_local_sources':{name:str(Path(module.__file__).resolve().relative_to(SOURCE))
                for name,module in sorted(sys.modules.copy().items())
                if getattr(module,'__file__',None) and Path(module.__file__).resolve().is_relative_to(SOURCE)},
            'scientific_entry_imported':False,'original_classes_instantiated':False})
        reports={name:record(out/name,128<<20) for name in ('ADMISSION_RESULT.json','CAPTURE_IDENTITIES.json',
            'COMPLETE_RETURN_LEDGER.json','C_GRADIENT_WORDS.json','FULL_CACHE_GRAPH.original.json',
            'FULL_EVALUATION_GRAPH.original.json','ORIGINAL_C_OUTER.original.zip')}
        result={'schema':SCHEMA,'passed':True,'original_C_job_id':C_JOB,'original_C_status':'succeeded',
            'original_C_exit_code':0,'original_G_status':'FAILED','original_G_relabelled_success':False,
            'original_source_commit':C_COMMIT,'original_source_manifest_sha256':C_SOURCE,
            'original_executor_manifest_sha256':C_EXECUTOR,'original_archives':admitted['archives'],
            'audit_source_manifest_sha256':args.source_manifest,'audit_input_sha256':args.input_sha256,
            'audit_normal_job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),'checks_passed':len(rows),
            'saved_returns_verified':True,'actual_named_calls':35,'actual_actor_batch_calls':5,
            'actual_capture_count':72,'actual_event_count':2,'actual_frame_count':74,'actual_ACK_groups':4,
            'parameter_bar_words':72,'saved_external_ce':returns['external_ce'],
            'saved_cache_identity':returns['cache_identity'],'saved_evaluation_identity':returns['evaluation_identity'],
            'reports':reports,'original_NPY_exports':returns['gradient_originals'],
            'claims':{'new_generation':0,'new_target_source_reads':0,'new_scoring':0,'new_actor_calls':0,
                'new_gradient_computations':0,'new_FD':0,'new_exp_log':0,'new_native_C0':0,
                'derivative_numerical_qualification':False,'parameter_updates':0,
                'stored_word_integrity_and_source_chain_verified':True},
            'normal_and_whole_audit_archive_separately_required':True,'work_wall_seconds':time.monotonic()-ENTERED}
        save(out/'READBACK_RESULT.json',result)
    except BaseException as caught:
        error={'type':type(caught).__name__,'message':str(caught),'traceback':traceback.format_exc()}
        try: save(out/'FAILURE.json',error)
        except BaseException as e: error_row(errors,'failure_retention',e)
    finally:
        try:
            after=manifest(SOURCE,'SOURCE_MANIFEST.json',args.source_manifest)
            save(out/'SOURCE_AFTER.json',{'files':after,'unchanged':sf==after})
            if sf!=after: raise ValueError('Independent source changed')
        except BaseException as e: error_row(errors,'source_after',e)
        try: save(out/'CHECKS.json',{'checks':rows,'passed':error is None and all(x['passed'] for x in rows)})
        except BaseException as e: error_row(errors,'checks',e)
        usage=resource.getrusage(resource.RUSAGE_SELF)
        process={'status':'PASSED' if result is not None and error is None and not errors else 'FAILED',
            'error':error,'finalization_errors':list(errors),'phases':phases,'checks_passed':sum(x['passed'] for x in rows),
            'user_cpu_seconds':usage.ru_utime,'system_cpu_seconds':usage.ru_stime,'max_rss_kib':usage.ru_maxrss,
            'wall_before_archive':time.monotonic()-ENTERED,'original_C_job':C_JOB,'new_scientific_calls':0}
        try: save(out/'PROCESS.json',process)
        except BaseException as e: error_row(errors,'process',e)
        try: archive=preserve(out,out.with_name(out.name+'.original.zip'),LIMITS['archive_cap'])
        except BaseException as e:
            error_row(errors,'archive',e); archive={'preservation_passed':False}
        passed=result is not None and error is None and not errors and archive['preservation_passed']
        receipt={'schema':'ndu.actor72.independent-C-readonly.receipt.v1','passed':passed,
            'error':error,'finalization_errors':list(errors),'archive':archive,
            'total_wall_seconds':time.monotonic()-ENTERED,'new_scientific_calls':0,
            'normal_complete_durable_exit0_separately_required':True}
        try: save(out.with_name(out.name+'.RECEIPT.json'),receipt)
        except BaseException as e: error_row(errors,'receipt',e); passed=False
        print(json.dumps(receipt,sort_keys=True),flush=True)
    return 0 if passed else 1


if __name__=='__main__': sys.exit(main())
