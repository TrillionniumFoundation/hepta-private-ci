"""Independent root-launched saved audit. No numerical producer imports."""
import time
ENTERED=time.monotonic()
import os
import signal
signal.signal(signal.SIGALRM,lambda *args:os._exit(124))
signal.setitimer(signal.ITIMER_REAL,max(.000001,ENTERED+720-time.monotonic()))
from pathlib import Path
import sys
PACKAGE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(PACKAGE/'source'))


def work(args,files,checks):
    import sr_contract as C
    from sr_io import Archive,parse,pin
    from sr_words import need
    from sr_origin import origin,no_science_imports
    from sr_selected import Selected
    from sr_mapping import audit_mapping
    from sr_tree import audit_tree
    raw=files.read(args.input,1<<20);files.put('INPUT.original.json',raw)
    need(pin(raw)['sha256']==args.input_sha,'Complete root-bound reader input')
    inp=parse(raw)
    need(set(inp)=={'schema','reader_source_manifest_sha256','producer'}
      and inp['schema']==C.INPUT_SCHEMA and inp['reader_source_manifest_sha256']==args.source_sha,
      'Explicit independent saved-reader input')
    spec=inp['producer']
    need(set(spec)=={'normal','binding','receipt','archive'} and set(spec['normal'])=={'request','start','status','logs'},
         'All actual producer originals required')
    raws={k:files.take(spec['normal'][k],'NORMAL_'+k+'.original.json',1<<20)
          for k in ('request','start','status','logs')}
    binding_raw=files.take(spec['binding'],'PRODUCER_BINDING.original.json',1<<20)
    receipt_raw=files.take(spec['receipt'],'PRODUCER_RECEIPT.original.json',1<<20)
    need(spec['archive']=={'path':str(C.PRODUCER_OUTPUT/'ORIGINALS.zip'),**C.ARCHIVE_PIN},
         'One actual immutable mathematical run, not an arbitrary archive')
    original=files.take(spec['archive'],'PRODUCER_ORIGINALS.original.zip')
    archive=Archive(original,checks,files.budget);selected=None
    try:
        files.json('FULL_ARCHIVE_READBACK.json',{'archive':spec['archive'],'members':archive.pins,
          'count':len(archive.pins),'expanded_bytes':archive.total,'all_SHA_CRC_EOF_checked':True})
        selected=Selected(archive,checks)
        provenance=origin(archive,selected,raws,binding_raw,receipt_raw,checks)
        source_report=selected.all()
        data=archive.value('generated/STRICT_INPUT.original.json',no_float=True)
        mapping=audit_mapping(archive,selected,data,checks)
        _,strict,math=audit_tree(archive,checks)
        saved_result=archive.value('RESULT.json')
        checks('producer.outer_RESULT_matches_actual_mathematical_returns',saved_result['passed'] is True
          and saved_result['source_manifest_sha256']==C.PRODUCER_SHA
          and saved_result['input_sha256']==pin(binding_raw)['sha256']
          and saved_result['counts']==strict['counts']==C.COUNTS and saved_result['math_records']==136
          and saved_result['new_mathematical_evaluations']==1
          and saved_result['new_model_native_codec_target_calls']==0
          and saved_result['new_endpoint_or_improvement_claimed'] is False
          and saved_result['neural_IEEE_error_or_real_generator_gradient_claimed'] is False
          and saved_result['historical_F64_acceptance_changed'] is False and saved_result['adoption_authorized'] is False
          and all({k:saved_result[field][k] for k in ('bytes','sha256')}==archive.pins[name]
            for field,name in [('strict_input','generated/STRICT_INPUT.original.json'),
              ('strict_result','generated/STRICT_RESULT.original.json'),('source_mapping','generated/LITERAL_SOURCE_MAP.json')]))
        for name in ('RESULT.json','PROCESS.json','SELECTED_READBACK.json','generated/STRICT_INPUT.original.json',
                     'generated/STRICT_RESULT.original.json','generated/LITERAL_SOURCE_MAP.json'):
            files.put('inputs/producer_'+name.replace('/','__'),archive.member(name))
        files.json('SOURCE_AND_INPUT_RELATIONS.json',{'provenance':provenance,'selected':source_report,'mapping':mapping})
        files.json('MATH_SAVED_RELATIONS.json',math)
        files.unchanged();no_science_imports();files.budget.work()
        answer={'schema':C.PROFILE+'.result','passed_before_archive':True,'source_manifest_sha256':args.source_sha,
          'producer_job':C.JOB,'producer_archive':C.ARCHIVE_PIN,'producer_source_manifest_sha256':C.PRODUCER_SHA,
          'original_producer_RESULT':archive.pins['RESULT.json'],
          'original_strict_input':archive.pins['generated/STRICT_INPUT.original.json'],
          'original_strict_result':archive.pins['generated/STRICT_RESULT.original.json'],
          'math_records_checked':136,'selected_source_graphs_checked':156,'six_final_intervals':strict['values'],
          'saved_relation_checks':checks.count,'all1024_original_members_checked':True,
          'source_input_fee_and_return_edges_checked':True,
          'all288027_original_arithmetic_operations_independently_verified':False,
          'series_internal_accumulations_or_cubic_polynomial_evaluations_recomputed':0,
          'new_exp_log_cubic_model_native_codec_target_evaluations':0,
          'mathematical_enclosure_validity_retains_original_kernel_proof_and_source_assumptions':True,
          'old_full_point_or_F_archives_reaudited':False,'new_endpoint_improvement_claimed':False,
          'whole_IEEE_model_error_or_gradient_claimed':False,'adoption_authorized':False}
        files.json('RESULT.json',answer);return answer
    finally:
        # Memory-only releases: no producer calls or implicit file writes.
        if selected is not None:selected.close()
        archive.close()


def main():
    from sr_io import Budget
    budget=Budget(start=ENTERED)
    import argparse
    import resource
    import traceback
    import sr_contract as C
    from sr_io import Files,Checks,encoded,absolute
    from sr_words import need
    from sr_origin import own_source,no_science_imports
    files=checks=answer=archive_result=before=None
    error=None;closing_errors=[];passed=False
    try:
        p=argparse.ArgumentParser()
        for name in ('source-sha','input','input-sha','output'):p.add_argument('--'+name,required=True)
        args=p.parse_args()
        need(PACKAGE==C.REMOTE/'source_package' and absolute(args.output)==C.REMOTE/'first_saved_v2'
          and absolute(args.input)==C.REMOTE/'INPUT.json','Fixed independent create-only reader namespace')
        files=Files(args.output,budget);checks=Checks(files)
        files.json('REQUEST.json',vars(args))
        before=own_source(files,PACKAGE,args.source_sha,'SOURCE_BEFORE.json')
        answer=work(args,files,checks);passed=True
    except BaseException as exc:
        passed=False;error={'type':type(exc).__name__,'message':str(exc)[:4096],
                            'traceback':traceback.format_exc()[-32768:]}
    finally:
        budget.close()
        if checks is not None:
            try:checks.close()
            except BaseException as exc:closing_errors.append({'stage':'checks_close','error':repr(exc)})
        if files is not None:
            if error is not None:
                try:files.json('FAILURE.json',error)
                except BaseException as exc:closing_errors.append({'stage':'failure_preserve','error':repr(exc)})
            try:
                if before is not None:
                    after=own_source(files,PACKAGE,args.source_sha,'SOURCE_AFTER.json')
                    need(after==before,'Independent source unchanged through readback')
                files.unchanged();no_science_imports()
                usage=resource.getrusage(resource.RUSAGE_SELF)
                files.json('PROCESS.json',{'passed_before_archive':passed,'error':error,'closing_errors':closing_errors,
                  'work_expired':budget.expired,'reader_elapsed_seconds':time.monotonic()-budget.start,
                  'user_CPU_seconds':usage.ru_utime,'system_CPU_seconds':usage.ru_stime,
                  'max_RSS_KiB':usage.ru_maxrss,'read_bytes':files.read_bytes,'copied_bytes':files.written,
                  'absolute_deadline_offset':budget.deadline-budget.start,
                  'new_scientific_calls':0,'hard_deadline_preserves_only_prior_durable_prefix':True})
                archive_result=files.archive()
            except BaseException as exc:
                passed=False;closing_errors.append({'stage':'complete_saved_close','error':repr(exc),
                                                     'traceback':traceback.format_exc()[-16384:]})
        passed=bool(passed and answer is not None and error is None and not closing_errors
          and not budget.expired and archive_result is not None and not archive_result['unacknowledged_prefix_files'])
        receipt={'schema':C.PROFILE+'.receipt','passed':passed,'error':error,'closing_errors':closing_errors,
          'archive':archive_result,'automatic_retry':False,'new_scientific_calls':0,
          'elapsed_seconds':time.monotonic()-budget.start,
          'hard_deadline_preserves_only_prior_durable_prefix':True}
        if files is None:os._exit(125)
        try:files.json('RECEIPT.json',receipt)
        except BaseException:os._exit(125)
        budget.check();print(encoded(receipt).decode('ascii'),end='',flush=True);budget.check()
        os._exit(0 if passed else 1)


if __name__=='__main__':main()
