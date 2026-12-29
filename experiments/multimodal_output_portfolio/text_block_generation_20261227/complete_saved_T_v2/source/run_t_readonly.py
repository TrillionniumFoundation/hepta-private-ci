"""One independent readonly recovery. The original scientific job stays FAILED."""
import time
ENTERED=time.monotonic()
import argparse,json,os,resource,sys,traceback
from pathlib import Path
sys.dont_write_bytecode=True
SOURCE=Path(__file__).resolve().parent
sys.path[:0]=[str(SOURCE),str(SOURCE/'vendor')]
from actor72_io import read,write,save,record,manifest,preserve,error_row,write_all
from tba_contract import ROOT,SCIENCE,LIMITS,COMPLETE,JOB

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--source-manifest',required=True);ap.add_argument('--binding-sha256',required=True);args=ap.parse_args()
    out=ROOT/'first_readback_v2';out.mkdir(exist_ok=False);os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(190,200));resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30));resource.setrlimit(resource.RLIMIT_FSIZE,(64<<20,64<<20));resource.setrlimit(resource.RLIMIT_NOFILE,(256,256))
    checks=[];errors=[];failure=None;passed=False;sf=None;stages={};started=time.monotonic()
    def gate():
        if time.monotonic()-started>180:raise TimeoutError('Independent readonly work boundary')
    def check(label,value):
        gate();ok=bool(value);checks.append({'check':label,'passed':ok})
        if not ok:raise ValueError('Read-only check failed: '+label)
    try:
        sf=manifest(SOURCE,'SOURCE_MANIFEST.json',args.source_manifest)
        raw=read(ROOT/'INPUT_BINDING.json',1<<20)
        if record(ROOT/'INPUT_BINDING.json',1<<20)['sha256']!=args.binding_sha256:raise ValueError('Exact readonly input binding')
        write(out/'INPUT_BINDING.original.json',raw);binding=json.loads(raw)
        if binding['source_manifest_sha256']!=args.source_manifest or binding['original_job']!=JOB:raise ValueError('Bound original job/source')
        from tba_admission import admit
        admitted=admit(binding,out,check,gate);stages['admission_seconds']=time.monotonic()-started
        from n4_return_reader import read_capture
        from tba_typed import decode_capture,count_capture_nodes
        from tba_content import early_summary
        cap=read_capture(SCIENCE/'records',COMPLETE);count_capture_nodes(cap);v=decode_capture(cap,actual_actor24_classes=False)
        early_summary(v,{'name':COMPLETE,'frame':cap['manifest']['frame'],'frame_sequence':cap['manifest']['frame_sequence']},out);del v,cap
        write_all(1,b'{"saved_six_mode_summary_available":true,"full_audit_still_pending":true}\n')
        from tba_frames import audit as audit_frames
        protocol=json.loads(read(SOURCE/'ORIGINAL_PROTOCOL.json',1<<20));t=time.monotonic();frames=audit_frames(admitted,out,check,gate,protocol);stages['all3063_graph_seconds']=time.monotonic()-t
        from tba_owners import audit as audit_owners
        t=time.monotonic();owners=audit_owners(frames,admitted,out,check,gate);stages['original_and_T_LP_seconds']=time.monotonic()-t
        from tba_content import audit as audit_content
        t=time.monotonic();content=audit_content(frames,admitted,out,check,gate);stages['physical_codec_target_order_seconds']=time.monotonic()-t
        from tba_objectives import audit as audit_objectives
        t=time.monotonic();outcome=audit_objectives(frames,out,check);stages['saved_objective_fee_seconds']=time.monotonic()-t
        from tba_typed import ARRAY_CACHE,ARRAY_BYTES
        result={'schema':'ndu.T.complete-independent-readonly.v1','passed':True,'original_job':JOB,'original_status':'FAILED','original_error':'post-return MemoryError in original decoder','independent_audit_new_job':os.environ.get('HEPTA_RUNTIME_JOB_ID'),'original_archives':admitted['archives'],'complete_result_capture':{'name':COMPLETE,**frames['pins'][COMPLETE]},'frame_identity':frames['frame_identity'],'captures':3063,'events':2,'frames':3065,'groups':len(frames['close']['groups']),'named_calls_actual_recorded_durable':1208,'snapshots':647,'old_parameter_words_unchanged':829287,'T_parameter_words_each':6392,'T_owners':3,'LP_returns':2,'hard_bundles':24,'hard_payloads':96,'actual_codec_decodes':208,'actual_hard_score_rows':24,'all_six_modes':True,'native_primal_calls':8,'physical_q_steps':128,'original_target_payload_reads':8,'original_target_descriptors':2,'new_scientific_calls':0,'new_target_source_reads':0,'new_codec_or_score_or_LP_or_native_calls':0,'original_failure_relabelled':False,'outcome':outcome,'array_sharing':{'unique_immutable_NPY_contents':len(ARRAY_CACHE),'unique_NPY_bytes':ARRAY_BYTES,'cap_bytes':128<<20,'all_graph_descriptors_and_types_preserved':True},'checks':len(checks),'stages':stages,'complete_normal_and_audit_archive_still_required':True}
        save(out/'READBACK_RESULT.json',result);passed=True
    except BaseException as e:
        failure={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
        try:save(out/'FAILURE.json',failure)
        except BaseException as e2:error_row(errors,'failure_retention',e2)
    finally:
        try:save(out/'CHECKS.json',{'passed':passed,'checks':checks})
        except BaseException as e:error_row(errors,'checks',e)
        try:
            after=manifest(SOURCE,'SOURCE_MANIFEST.json',args.source_manifest);save(out/'SOURCE_AFTER.json',{'files':after,'unchanged':sf==after})
            if sf!=after:raise ValueError('Audit source changed')
        except BaseException as e:error_row(errors,'source_after',e)
        u=resource.getrusage(resource.RUSAGE_SELF)
        try:save(out/'PROCESS.json',{'status':'PASSED' if passed and not errors else 'FAILED','error':failure,'finalization_errors':errors,'stages':stages,'wall_seconds':time.monotonic()-ENTERED,'user_cpu_seconds':u.ru_utime,'system_cpu_seconds':u.ru_stime,'max_rss_kib':u.ru_maxrss,'new_scientific_calls':0,'new_target_source_reads':0,'original_science_status':'FAILED','independent_job':os.environ.get('HEPTA_RUNTIME_JOB_ID')})
        except BaseException as e:error_row(errors,'process',e)
        try:archive=preserve(out,out.with_name(out.name+'.original.zip'),64<<20)
        except BaseException as e:error_row(errors,'archive',e);archive={'preservation_passed':False}
        passed=bool(passed and not errors and archive['preservation_passed'] and archive.get('within_fixed_cap'))
        receipt={'passed':passed,'error':failure,'finalization_errors':errors,'archive':archive,'original_job':JOB,'original_science_status':'FAILED','new_scientific_calls':0,'new_target_source_reads':0,'automatic_retry':False}
        try:save(out.with_name(out.name+'.RECEIPT.json'),receipt)
        except BaseException as e:error_row(errors,'receipt',e);passed=False
        write_all(1,(json.dumps({'passed':passed,'checks':len(checks),'archive':archive.get('archive_record'),'error':failure,'original_status':'FAILED'},sort_keys=True)+'\n').encode())
    return 0 if passed else 1

if __name__=='__main__':sys.exit(main())
