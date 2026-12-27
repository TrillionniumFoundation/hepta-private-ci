"""One bounded read-only audit; no scientific entry, worker, codec or target call."""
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
from actor72_io import read,write,save,record,manifest,preserve,error_row
from mta_contract import ROOT,OUTPUT,LIMITS,SCIENCE_OUTPUT,JOB,COMMIT,SOURCE_SHA,EXECUTOR_SHA


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--source-manifest',required=True)
    parser.add_argument('--input-sha256',required=True)
    args=parser.parse_args()
    if SOURCE!=ROOT/'source':raise ValueError('Exact independent source root')
    os.umask(0o077);OUTPUT.mkdir(parents=False,exist_ok=False)
    out=OUTPUT;checks=[];phases=[];errors=[];error=None;result=None;sf=None
    def check(name,condition):
        checks.append({'check':name,'passed':bool(condition)})
        if not condition:raise ValueError('Read-only check failed: '+name)
    def gate():
        if time.monotonic()-ENTERED>=LIMITS['work_seconds']:raise TimeoutError('Independent read-only work bound')
    try:
        sf=manifest(SOURCE,'SOURCE_MANIFEST.json',args.source_manifest)
        save(out/'SOURCE_BEFORE.json',{'files':sf,'manifest_sha256':args.source_manifest})
        raw=read(ROOT/'INPUT_BINDING.json',1<<20)
        check('exact independent input',record(ROOT/'INPUT_BINDING.json',1<<20)['sha256']==args.input_sha256)
        write(out/'INPUT_BINDING.original.json',raw);binding=json.loads(raw)
        check('fixed original identity',binding['original_job_id']==JOB and binding['original_output']==str(SCIENCE_OUTPUT)
              and binding['source_commit']==COMMIT and binding['source_manifest_sha256']==SOURCE_SHA
              and binding['executor_manifest_sha256']==EXECUTOR_SHA and binding['new_scientific_calls']==0)
        resource.setrlimit(resource.RLIMIT_AS,(LIMITS['address_space_bytes'],)*2)
        resource.setrlimit(resource.RLIMIT_CPU,(LIMITS['cpu_soft'],LIMITS['cpu_hard']))
        resource.setrlimit(resource.RLIMIT_FSIZE,(LIMITS['archive_cap'],)*2)
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        allowed=sorted(os.sched_getaffinity(0))
        if not allowed:raise ValueError('Allowed CPU required')
        os.sched_setaffinity(0,{allowed[0]})
        save(out/'AUDIT_LIMITS.json',{'limits':LIMITS,'affinity':sorted(os.sched_getaffinity(0)),
             'old_files_read_only':True,'new_scientific_calls':0})
        check('independent output disk',shutil.disk_usage(out).free>=LIMITS['minimum_free_disk_bytes'])
        lock=json.loads(read(SCIENCE_OUTPUT/'source/legacy/bindings/ENVIRONMENT_LOCK.json',1<<20))
        check('same existing interpreter',Path(sys.executable).resolve()==Path(lock['python']['path']).resolve()
              and record(Path(lock['python']['path']),64<<20)=={k:lock['python'][k] for k in ('bytes','sha256')})
        from mta_admission import admit
        started=time.monotonic();cpu=time.process_time();admitted=admit(binding,out,check,gate)
        phases.append({'phase':'normal_source_whole_archives','wall':time.monotonic()-started,'cpu':time.process_time()-cpu})
        gate()
        from mta_frames import audit_frames
        from mta_content import audit_content
        import numpy as np
        constants=json.loads(read(SOURCE/'CONSTANTS.json',65536))
        save(out/'AUDIT_ENVIRONMENT.json',{'python':sys.version,'executable':sys.executable,
             'numpy_version':np.__version__,'numpy_path':np.__file__,
             'runtime_job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),'actual_class_restore':False})
        started=time.monotonic();cpu=time.process_time()
        retained=audit_frames(admitted,out,check,gate,constants['expected'])
        phases.append({'phase':'complete2353_typed_graphs_167_native_callbacks','wall':time.monotonic()-started,'cpu':time.process_time()-cpu})
        gate();started=time.monotonic();cpu=time.process_time()
        returns=audit_content(admitted,retained,out,check,gate,constants['subowner_profiles'])
        check('original frames unchanged after all derived checks',record(SCIENCE_OUTPUT/'science/records/RETURNS.frames',LIMITS['file_cap'])==retained['frame_identity'])
        phases.append({'phase':'two_owner_NPZ184_payloads_saved_exact_payoffs','wall':time.monotonic()-started,'cpu':time.process_time()-cpu})
        gate()
        forbidden=[n for n in sys.modules if n.startswith(('torch','transformers','native_c0_client',
          'native_weighted_adapter','hard_ndu_actor','mth_study','mth_objective','natural400_adaptive_actor_core',
          'natural400_objective','memory_codec','neural_media_codecs'))]
        check('no scientific module imported',not forbidden)
        result={'schema':'ndu.missing-text-hard-head.independent-readback.v3','passed':True,
             'original_job_id':JOB,'original_status':'succeeded','original_exit_code':0,
             'original_G_status':'FAILED','original_G_relabelled':False,
             'original_source_commit':COMMIT,'original_source_manifest_sha256':SOURCE_SHA,
             'original_executor_manifest_sha256':EXECUTOR_SHA,'original_archives':admitted['archives'],
             'audit_source_manifest_sha256':args.source_manifest,'audit_input_sha256':args.input_sha256,
             'audit_normal_job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),'checks_passed':len(checks),
             'returns':returns,'reports':{p.name:record(p,16<<20) for p in out.iterdir() if p.is_file()},
             'claims':{'new_native_sessions':0,'new_generation':0,'new_scoring':0,'new_target_source_reads':0,
                 'new_LP_DP_solves':0,'new_FD_evaluations':0,'new_exp_log_C0_calls':0,
                 'saved_word_Fraction_arithmetic_only':True,'whole_graph_outward_bound':False,
                 'models_rebuilt':0,'automatic_adoption':False,'new_population_gain':False},
             'work_wall_seconds':time.monotonic()-ENTERED,'normal_and_whole_audit_archive_separately_required':True}
        save(out/'READBACK_RESULT.json',result)
    except BaseException as caught:
        error={'type':type(caught).__name__,'message':str(caught),'traceback':traceback.format_exc()}
        try:save(out/'FAILURE.json',error)
        except BaseException as e:error_row(errors,'failure_retention',e)
    finally:
        try:
            after=manifest(SOURCE,'SOURCE_MANIFEST.json',args.source_manifest)
            save(out/'SOURCE_AFTER.json',{'files':after,'unchanged':sf==after})
            if sf!=after:raise ValueError('Independent source changed')
        except BaseException as e:error_row(errors,'source_after',e)
        try:save(out/'CHECKS.json',{'checks':checks,'passed':error is None and all(x['passed'] for x in checks)})
        except BaseException as e:error_row(errors,'checks',e)
        usage=resource.getrusage(resource.RUSAGE_SELF)
        process={'status':'PASSED' if result is not None and error is None and not errors else 'FAILED',
             'error':error,'finalization_errors':list(errors),'phases':phases,'user_cpu_seconds':usage.ru_utime,
             'system_cpu_seconds':usage.ru_stime,'max_rss_kib':usage.ru_maxrss,
             'wall_before_archive':time.monotonic()-ENTERED,'checks_passed':sum(x['passed'] for x in checks),
             'new_scientific_calls':0,'original_job':JOB}
        try:save(out/'PROCESS.json',process)
        except BaseException as e:error_row(errors,'process',e)
        try:archive=preserve(out,out.with_name(out.name+'.original.zip'),LIMITS['archive_cap'])
        except BaseException as e:error_row(errors,'archive',e);archive={'preservation_passed':False}
        passed=result is not None and error is None and not errors and archive['preservation_passed']
        receipt={'schema':'ndu.missing-text-hard-head.independent-readback.receipt.v3','passed':passed,
             'error':error,'finalization_errors':list(errors),'archive':archive,'new_scientific_calls':0,
             'normal_complete_durable_exit0_separately_required':True,'total_wall_seconds':time.monotonic()-ENTERED}
        try:save(out.with_name(out.name+'.RECEIPT.json'),receipt)
        except BaseException as e:error_row(errors,'receipt',e);passed=False
        print(json.dumps(receipt,sort_keys=True),flush=True)
    return 0 if passed else 1


if __name__=='__main__':sys.exit(main())
