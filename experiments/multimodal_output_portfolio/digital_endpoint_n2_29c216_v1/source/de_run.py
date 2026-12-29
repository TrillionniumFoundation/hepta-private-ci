"""Future one-candidate interval run; no author-side numerical execution."""
import hashlib,json,os,time,traceback,resource
from pathlib import Path
import profile as P
from dyadic import Math,Trace
from de_contract import encoded,digest,read_exact
from de_reader import read_capsule
from de_evaluate import row_value,context_value
from de_store import Journal,archive
def execute(root,manifest,source_sha,request_raw,request,budget,source_check):
    started=time.monotonic();journal=Journal(request['output_directory'],budget.guard)
    primary=None;closing_errors=[];math_passed=False;result=None;zipped=None;source_after=None
    try:
        journal.raw('REQUEST.original.json',request_raw,'actual_request')
        journal.raw('SOURCE_MANIFEST.original.json',(root/'SOURCE_MANIFEST.json').read_bytes(),'source_manifest')
        for name,info in manifest['files'].items():
            budget.guard();journal.raw('SOURCE/'+name,(root/name).read_bytes(),'exact_source')
        journal.keep('admission.request',{'capsule_root':request['capsule_root'],'capsule_pin':request['capsule_pin'],
            'origin_admission_root':request['origin_admission_root'],'origin_admission_pin':request['origin_admission_pin']})
        admitted=read_capsule(root=request['capsule_root'],capsule_pin=request['capsule_pin'],
            admission_root=request['origin_admission_root'],admission_pin=request['origin_admission_pin'])
        for name,r,p in (('CAPSULE.original.json',request['capsule_root'],request['capsule_pin']),
                         ('ROOT_ORIGIN_ADMISSION.original.json',request['origin_admission_root'],request['origin_admission_pin'])):
            raw=read_exact(r,p,cap=4*1024**2,materialize=True)
            journal.raw('INPUT/'+name,raw,'complete_input_metadata')
        admission_summary={k:admitted[k] for k in ('capsule_sha256','files_verified','payloads_verified','hard_calls_verified','new_target_reads','provenance_scope')}
        journal.keep('admission.return',admission_summary)
        math=Math();trace=Trace()
        journal.call('ln2',{'precision_bits':P.Q,'terms':P.LOG_TERMS},
            lambda:math.initialize_ln2(trace).saved(),trace)
        rows=[]
        for i,row in enumerate(admitted['rows']):
            trace=Trace()
            returned,_=journal.call('row%02d'%i,{'row_identity':row['row_identity'],'input_capsule':request['capsule_pin']},
                lambda row=row,trace=trace:row_value(math,row,trace),trace)
            rows.append(returned)
        contexts={}
        for name in ('J','H_T','H_I','H_A','H_V'):
            trace=Trace()
            returned,_=journal.call('context_'+name,{'column':name,'row_order':[r['row_identity'] for r in rows]},
                lambda name=name,trace=trace:context_value(math,name,rows,trace),trace)
            contexts[name]=returned
        # Original complete numerical returns have already received durable ACK.
        if math.counts!=P.EXPECTED:raise ArithmeticError('Declared whole finite graph call counts differ')
        source_after,_=source_check()
        if source_after!=source_sha:raise ValueError('Source changed during evaluation')
        c=admitted['capsule'];source=c['source_binding'];first=admitted['rows'][0]
        inherited=json.loads((root/'source/SOURCE_PINS.json').read_bytes())
        definition={'profile':P.SCHEMA,'declaration':c['declaration'],
            'preference_source_sha256':inherited['producer_modules']['ndu_weighted_driver']['sha256'],
            'quality_source_sha256':inherited['producer_modules']['natural400_media']['sha256'],
            'all_inherited_source_pins_sha256':digest((root/'source/SOURCE_PINS.json').read_bytes()),
            'fee_policy_sha256':first['fees']['resource_policy_sha256'],
            'ordered_fee_identities':[r['fee_identity'] for r in rows],
            'target_manifest_sha256':c['release']['target_manifest_sha256'],
            'context_row_order':[r['observation_identity'] for r in rows]}
        candidate={'capsule_sha256':admitted['capsule_sha256'],'owner_capture_sha256':admitted['origin_admission']['original_files']['owner_capture']['sha256'],
            'row_identities':[r['row_identity'] for r in rows]}
        result={'schema':'ndu.digital-endpoint.result.v1','profile':P.SCHEMA,'math_passed':True,'final_archive_status':'pending',
            'candidate_identity':digest(encoded(candidate)),'objective_definition_sha256':digest(encoded(definition)),
            'cohort_identity':source['cohort_identity'],'target_law_identity':c['release']['target_law_identity'],
            'preference_source_sha256':definition['preference_source_sha256'],'fee_policy_sha256':definition['fee_policy_sha256'],
            'context_row_order':definition['context_row_order'],'objective_definition':definition,
            'values':{k:v['value'] for k,v in contexts.items()},'dyadic_denominator':'2^192',
            'counts':dict(math.counts),'instrumented_interval_operations':math.ops,
            'source_before':source_sha,'source_after':source_after,'admission':admission_summary,
            'original_generation_archive':admitted['origin_admission']['generation_archive'],
            'prior_generation_archive_reread_by_this_consumer':False,
            'independent_original_reader_sha256':admitted['origin_admission']['original_files']['reader_result']['sha256'],
            'actual_offline_named_calls':len(c['resource_ledger']['rows']['$tuple']),
            'quality_intervals_are_finite_actual_endpoint_values':True,
            'uniform_generator_Jacobian_certified':False,'whole_IEEE_equivalence':False,
            'new_model_codec_native_target_calls':0,'automatic_adoption':False}
        math_passed=True
    except BaseException as error:
        primary={'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()}
        try:journal.keep('primary.failure',primary)
        except BaseException as other:closing_errors.append({'phase':'failure_preservation','type':type(other).__name__,'message':str(other)})
    finally:
        budget.close()
    try:
        budget.guard()
        try:
            source_after,_=source_check()
            if source_after!=source_sha:raise ValueError('Source changed before closing')
        except BaseException as error:
            closing_errors.append({'phase':'source_after','type':type(error).__name__,'message':str(error)})
        if result is None:result={'schema':'ndu.digital-endpoint.result.v1','profile':P.SCHEMA,'math_passed':False,'primary_error':primary,'new_model_codec_native_target_calls':0}
        journal.raw('RESULT.json',encoded(result),'math_result')
        usage=resource.getrusage(resource.RUSAGE_SELF)
        process={'wall_seconds_hex':(time.monotonic()-started).hex(),'user_cpu_hex':usage.ru_utime.hex(),
            'system_cpu_hex':usage.ru_stime.hex(),'maxrss':usage.ru_maxrss,'primary':primary,
            'closing_errors':closing_errors,'original_deadline_seconds_hex':budget.deadline.hex(),
            'math_passed':math_passed,'source_before':source_sha,'source_after':source_after,'actual_process_terminal_is_external':True}
        journal.raw('PROCESS.json',encoded(process),'process_before_archive')
        journal.raw('INDEX.json',encoded({'records':journal.records,'files':journal.store.files,'record_count':journal.count}),'complete_index')
        zipped=archive(request['output_directory'],budget.guard)
    except BaseException as error:
        closing_errors.append({'phase':'archive_or_close','type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()})
    passed=math_passed and primary is None and not closing_errors and zipped is not None
    receipt={'schema':'ndu.digital-endpoint.receipt.v1','profile':P.SCHEMA,'request_sha256':digest(request_raw),
        'source_manifest_sha256':source_sha,'passed':passed,'math_passed':math_passed,'primary_error':primary,
        'closing_errors':closing_errors,'archive':zipped,'records':journal.count,
        'complete_external_normal_exit0_still_required':True,'new_model_codec_native_target_calls':0}
    budget.guard()
    # No grace interval: the same irrevocable closing deadline guards receipt.
    journal.raw('FINAL_RECEIPT.json',encoded(receipt),'final_receipt_outside_archive')
    print(json.dumps({'passed':passed,'profile':P.SCHEMA,'archive':None if zipped is None else {k:zipped[k] for k in ('path','bytes','sha256')},'receipt':'FINAL_RECEIPT.json'},sort_keys=True),flush=True)
    budget.guard()
    return 0 if passed else 1
