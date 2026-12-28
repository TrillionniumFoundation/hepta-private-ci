"""Bounded saved-byte J-priority extraction; no interval/model/native calls."""
from pathlib import Path
import argparse
import os
import resource
import sys
import time
import traceback

PACKAGE=Path(__file__).resolve().parent
DEPENDENCY=PACKAGE/'dependencies/trial_reader'
sys.dont_write_bytecode=True
sys.path.insert(0,str(DEPENDENCY/'source'))
sys.path.insert(0,str(PACKAGE/'source'))
from reader_io import Deadline,Writer,Archive,directory,read_file,require,pin,json_bytes,seal_output,MiB,canonical
from inert_json import parse_json
import admission
import normal
from retained import Retained
import project_relations
import trial_origin
import trial_generation
import trial_native
import trial_objective
import trial_counts
import extract_contract as C
from trial_literal import map_trial


def main():
    deadline=Deadline()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(1200,1440))
    resource.setrlimit(resource.RLIMIT_AS,(3<<30,3<<30))
    if hasattr(os,'sched_getaffinity'):
        allowed=os.sched_getaffinity(0); require(bool(allowed),'Available CPU')
        os.sched_setaffinity(0,{min(allowed)})
    p=argparse.ArgumentParser()
    for name in ('input','input-sha','source-sha','output'): p.add_argument('--'+name,required=True)
    args=p.parse_args()
    require(PACKAGE==C.REMOTE/'source_package' and Path(args.output)==C.OUTPUT,
            'Fixed independent source/output namespace; no overwrite or dynamic arm')
    output=directory(Path(args.output),exclusive=True)
    space=os.statvfs(output.parent)
    require(space.f_bavail*space.f_frsize>=512*MiB,'At least512MiB for complete saved outputs and ZIP')
    writer=Writer(output/'reader',deadline.check)
    error=None; closing_errors=[]; archive=None; result=None; report=None; saved={}
    try:
        writer.json('REQUEST.json',vars(args))
        source_before=admission.source(PACKAGE,args.source_sha,deadline.check)
        writer.json('SOURCE_BEFORE.json',source_before)
        inherited_before=admission.source(DEPENDENCY,C.READER_SOURCE,deadline.check)
        writer.json('INHERITED_READER_BEFORE.json',inherited_before)
        raw_input=read_file(Path(args.input),2*MiB,deadline.check)
        writer.write('INPUT.original.json',raw_input)
        require(pin(raw_input)==C.INPUT_PIN and args.input_sha==C.INPUT_PIN['sha256'],
                'Only the already preserved J-priority input')
        data,arm,raw_normal,original=admission.inputs(DEPENDENCY,raw_input,deadline.check,writer.write)
        require(arm['name']=='jpriority' and arm['source']==C.TRIAL_SOURCE,'Only this observed trial')
        normal_report=normal.verify(raw_normal,arm,data['binding']['sha256'],original['receipt'],writer.write)
        writer.json('NORMAL_ADMISSION.json',normal_report)
        archive=Archive(Path(arm['root'])/'trial_once_v1/ORIGINALS.zip',data['archive'],
                        original['archive_report'],deadline.check)
        writer.json('FULL_ARCHIVE_READBACK.json',{'archive':data['archive'],'members':archive.hashes,
            'member_count':len(archive.infos),'expanded_bytes':archive.expanded_bytes,
            'all_member_SHA_CRC_EOF_checked':True,'original_archive_modified':False})
        admission.stage_identity(arm,data,original,archive)
        writer.json('SOURCE_RELATION.json',admission.source_relation(DEPENDENCY,arm,archive,
                                                                    deadline.check,writer.write))
        public={'BINDING.original.json','REQUEST.json','SOURCE_BEFORE.json','DISK_BEFORE.json',
                'ADMISSION.json','RESULT.json','RETENTION_CLOSE.json','SOURCE_AFTER.json','PROCESS.json'}
        require({n for n in archive.infos if not n.startswith('evidence/')}==public,
                'Exact successful TRIAL public namespace without new PROJECT output files')
        for name in (*sorted(public),'evidence/INDEX.json'):
            writer.write('producer/archive/'+name,archive.raw(name))
        ret=Retained(archive,data['binding']['sha256'],deadline.check)
        saved['retention']=ret.verify_all(archive.json('RETENTION_CLOSE.json'),writer.json)
        writer.json('RETENTION_READBACK.json',saved['retention'])
        upstream,saved['root_origin']=trial_origin.root_review(ret,original['binding'],arm,writer.write)
        require(archive.json('ADMISSION.json')=={
            'input_identity':pin(canonical({k:v for k,v in original['binding'].items() if k!='root_review'}))['sha256'],
            'root_review':original['binding']['root_review'],'old_source_packages_not_modified':True,
            'actual_normal_execution_performed_here':False}, 'Saved root admission exact source/input relation')
        point=project_relations.baseline(ret,original['binding'])
        baseline=ret.one('sw.baseline.joined')
        project,tickets=trial_origin.candidate(ret,original['binding'],point,original['result'],arm,upstream)
        saved['restored_inputs']=trial_origin.restored(ret,original['binding'],baseline,point,tickets)
        rows,nodes,hard,saved['generation']=trial_generation.verify(ret,original['binding'],point,
            baseline,tickets,original['result'],arm)
        scalars,saved['native']=trial_native.verify(ret,original['binding'],rows,nodes)
        producer_mf=parse_json(read_file(DEPENDENCY/('references/'+arm['name']+'.SOURCE_MANIFEST.original.json'),
                                        2*MiB,deadline.check))
        provider_sha=producer_mf['files']['dependencies/same_point/dependencies/hard_gc/source/gh_terminal.py']['sha256']
        saved['objective']=trial_objective.verify(ret,original['binding'],point,baseline,rows,nodes,
            hard,scalars,original['result'],arm,provider_sha)
        saved['decision']=trial_objective.decision(ret,point,baseline,project,original['result'],arm)
        saved['counts']=trial_counts.verify(ret,original['result'])
        verified_pin=writer.json('SAVED_CAUSAL_JOINS.json',saved)
        baseline_raw=read_file(PACKAGE/'originals/BASELINE_STRICT_INPUT.original.json',
                               C.LITERAL_CAP,deadline.check,C.BASELINE_LITERAL_PIN)
        baseline_map_raw=read_file(PACKAGE/'originals/BASELINE_LITERAL_SOURCE_MAP.original.json',
                                   C.MAPPING_CAP,deadline.check,C.BASELINE_MAPPING_PIN)
        writer.write('baseline/STRICT_INPUT.original.json',baseline_raw)
        writer.write('baseline/LITERAL_SOURCE_MAP.original.json',baseline_map_raw)
        literal_raw,mapping_raw=map_trial(ret,data,arm,original,point,baseline,rows,nodes,hard,
            verified_pin,normal_report,baseline_raw,baseline_map_raw,provider_sha)
        literal_pin=writer.write('generated/TRIAL_LITERAL5.original.json',literal_raw)
        mapping_pin=writer.write('generated/TRIAL_LITERAL_SOURCE_MAP.json',mapping_raw)
        draft={'schema':'ndu.shared-W.corner-origin-review.v1',
            'independent_saved_origin_review_completed':False,
            'new_model_native_codec_target_calls':0,
            'same_original_target_law_and_terminal_definitions':True,
            'same_ordered_two_observations':True,'same_fee_values_and_positions':True,
            'baseline_input':C.BASELINE_LITERAL_PIN,'trial_input':literal_pin,
            'actual_baseline_literal_mapping':C.BASELINE_MAPPING_PIN,
            'actual_trial_literal_mapping':mapping_pin,
            'actual_trial_saved_reader_result':verified_pin,
            'baseline_producer_manifest_sha256':C.POINT_SOURCE,
            'trial_producer_manifest_sha256':C.TRIAL_SOURCE,
            'root_review_originals':None,
            'definition_note':'same verified scoring semantics; fresh-F and cached-W opaque ids are separately retained',
            'note':'Root must bind this actual extractor normal/complete ZIP before setting independent review true.'}
        writer.json('generated/ORIGIN_REVIEW.draft.json',draft)
        archive.stable()
        source_after=admission.source(PACKAGE,args.source_sha,deadline.check)
        writer.json('SOURCE_AFTER.json',source_after)
        require(source_after==source_before,'Exact independent extractor source unchanged')
        inherited_after=admission.source(DEPENDENCY,C.READER_SOURCE,deadline.check)
        writer.json('INHERITED_READER_AFTER.json',inherited_after)
        require(inherited_before==inherited_after,'All original saved-reader files unchanged')
        result={'schema':C.PROFILE+'.result','passed_before_archive':True,
            'reused_reader_source':C.READER_SOURCE,
            'baseline_literal':C.BASELINE_LITERAL_PIN,
            'literal_input':{'path':str(writer.root/'generated/TRIAL_LITERAL5.original.json'),**literal_pin},
            'source_mapping':{'path':str(writer.root/'generated/TRIAL_LITERAL_SOURCE_MAP.json'),**mapping_pin},
            'new_interval_evaluations':0,'old_producer_receipt_synthesized':False,
            'arm':arm['name'],'producer_source':arm['source'],'extractor_source':args.source_sha,
            'input':pin(raw_input),'original_archive':data['archive'],'original_binding':data['binding'],
            'original_result':data['result'],'producer_completed_successfully':True,
            'all_saved_graphs_checked':True,'full_originals_and_declared_saved_causal_joins_checked':True,
            'endpoint_decision':original['result']['decision']['decision'],
            'eligible_for_root_endpoint_review':True,'external_model_adoption_authorized':False,
            'quality_improvement_claimed_by_reader':False,'all_four_quality_floors_required':arm['name']!='ndu_only',
            'prior_dependency_archives_reaudited_here':False,'all_saved_producer_arithmetic_recomputed':False,
            'complete_real_generator_or_recursive_utility_error_bound_certified':False,
            'new_model_target_F_R_autograd_native_Linear_Pool_QP_calls':0,**saved}
        writer.json('RESULT.json',result)
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        deadline.close()
        if archive is not None:
            try: archive.close()
            except BaseException as exc:
                closing_errors.append({'stage':'stable_archive_close','type':type(exc).__name__,
                                       'message':str(exc),'traceback':traceback.format_exc()})
        if error is not None:
            try: writer.json('FAILURE.json',error)
            except BaseException as exc: closing_errors.append({'stage':'failure_preservation','error':repr(exc)})
        try:
            usage=resource.getrusage(resource.RUSAGE_SELF)
            writer.json('PROCESS.json',{'error':error,'closing_errors':closing_errors,
                'passed_before_archive':result is not None and error is None and not closing_errors,
                'user_cpu_seconds':usage.ru_utime,'system_cpu_seconds':usage.ru_stime,
                'max_rss_kib':usage.ru_maxrss,'elapsed_seconds':time.monotonic()-deadline.start,
                'absolute_deadline_offset':deadline.end-deadline.start,
                'numerical_replay_calls':0,'complete_source_only_package':True})
            report=seal_output(writer,output/'ORIGINALS.zip',deadline.check)
        except BaseException as exc:
            closing_errors.append({'stage':'complete_reader_archive','error':repr(exc),
                                   'traceback':traceback.format_exc()})
        passed=result is not None and error is None and not closing_errors and report is not None
        receipt={'schema':C.PROFILE+'.receipt','passed':passed,
            'error':error,'closing_errors':closing_errors,'archive':None if report is None else
                {k:report[k] for k in ('path','bytes','sha256','member_count','passed')},
            'new_scientific_calls':0,'automatic_retry':False,
            'hard_deadline_preserves_only_already_durable_prefix':True,
            'elapsed_seconds':time.monotonic()-deadline.start}
        try:
            outer=Writer(output/'terminal',deadline.check)
            if report is not None: receipt['archive_report']=outer.json('ARCHIVE_REPORT.json',report)
            outer.json('RECEIPT.json',receipt)
        except BaseException: os._exit(125)
        deadline.check()
        print(json_bytes({'passed':passed,'receipt_path':str(output/'terminal/RECEIPT.json'),
            'archive':None if report is None else {k:report[k] for k in ('path','bytes','sha256','member_count')},
            'new_scientific_calls':0}).decode('ascii'),end='',flush=True)
        deadline.check(); os._exit(0 if passed else 1)


if __name__=='__main__': main()
