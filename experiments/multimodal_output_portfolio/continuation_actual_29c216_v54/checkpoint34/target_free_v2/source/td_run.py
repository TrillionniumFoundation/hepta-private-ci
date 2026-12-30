"""Future one-shot saved-byte admission plus new finite arithmetic diagnostic.

Unexecuted draft. All actual descriptors and review decisions are future inputs.
No scientific producer/module, target loader, model or worker is imported.
"""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import argparse,hashlib,os,resource,time,traceback
import td_contract as C
import td_io as I
from td_exact import Arithmetic,wire
from td_extract import extract_endpoint
from td_visibility import Observations
from td_diagnose import endpoint as diagnose
from td_verify import Points,verify_endpoint,verify_observation_files
from td_graph import from_wire
from td_fixed_mu import construct as fixed_mu_construct
from td_fixed_mu_verify import verify as verify_fixed_mu
from td_policy_status import construct as policy_status_construct
from td_policy_status_verify import verify as verify_policy_status


class Progress:
    def __init__(self,writer):self.writer=writer;self.rows=[];self.batch=0;self.count=0
    def __call__(self,name,value):
        self.rows.append({'name':name,'value':value});self.count+=1
        if len(self.rows)==64:self.flush()
    def flush(self):
        if not self.rows:return
        raw=I.json_bytes({'batch':self.batch,'rows':self.rows})
        C.need(len(raw)<=4<<20,'Complete bounded saved-admission report batch')
        self.writer.write('admission_batches/%04d.json'%self.batch,raw);self.batch+=1;self.rows=[]


def loaded_paths(parent,own):
    found={}
    allowed=(parent/'saved',parent/'dependencies/W/saved',own/'source')
    for name,module in tuple(sys.modules.items()):
        path=getattr(module,'__file__',None)
        if not path:continue
        p=Path(path).resolve()
        if p.is_relative_to(parent) or p.is_relative_to(own):
            C.need(any(p.is_relative_to(x) for x in allowed),'Only frozen inert helpers and new diagnostic code imported')
            found[name]=str(p)
    return found


def main():
    clock=I.Clock();resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_AS,(C.ADDRESS_SPACE,C.ADDRESS_SPACE))
    resource.setrlimit(resource.RLIMIT_CPU,(15300,16200))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    parser=argparse.ArgumentParser()
    for k in ('source-sha','input','input-sha'):parser.add_argument('--'+k,required=True)
    args=parser.parse_args();own=Path(C.SOURCE_ROOT);parent=Path(C.PARENT_ROOT)
    writer=archive=progress=before=parent_before=parent_pin_before=None
    result=error=archive_report=None;errors=[];inputs=[];maths=None;graphs=[];answers=[]
    extension=policy_status=None
    output=Path(C.OUTPUT)
    try:
        C.need((sys.float_info.radix,sys.float_info.mant_dig,sys.float_info.max_exp,
            sys.float_info.min_exp,sys.float_info.rounds)==(2,53,1024,-1021,1),
            'Same original binary64 scalar wrapper ABI; no model arithmetic is run')
        C.need(Path(__file__).resolve()==own/'source/td_run.py','Exact new independent source location')
        before=I.source_tree(own,args.source_sha,clock.check)
        I.mkdir(output);writer=I.Writer(output/'run',clock.check);progress=Progress(writer)
        writer.json('REQUEST.json',vars(args));writer.json('SOURCE_BEFORE.json',before)
        raw=I.read(Path(args.input),16<<20,clock.check)
        writer.write('INPUT.original.json',raw);C.need(I.pin(raw)['sha256']==args.input_sha,'Full actual new input pin')
        inputs.append((dict(path=args.input,**I.pin(raw)),16<<20))
        data=I.parse(raw)
        C.need(set(data)=={'schema','diagnostic_source_manifest_sha256','parent_saved_input','root_review','predictions','resources'}
            and data['schema']==C.PROFILE+'.input' and data['diagnostic_source_manifest_sha256']==args.source_sha
            and data['resources']==C.resources(),'Frozen new diagnostic input contract')
        def load(d,name,cap):
            C.need(type(d) is dict and set(d)=={'path','bytes','sha256'},'Whole explicit descriptor '+name)
            body=I.read(Path(d['path']),cap,clock.check,d);writer.write(name,body);inputs.append((d,cap));return body
        rr=I.parse(load(data['root_review'],'ROOT_REVIEW.original.json',4<<20))
        identity=hashlib.sha256(I.canonical({k:v for k,v in data.items() if k!='root_review'})+b'\n').hexdigest()
        C.need(rr['schema']==C.PROFILE+'.root-review' and rr['passed'] is True
            and rr['source_manifest_sha256']==args.source_sha and rr['input_identity']==identity
            and all(rr.get(flag) is True for flag in C.ROOT_FLAGS)
            and rr['actual_execution'] is None and rr['scientific_producer_execution_authorized'] is False,
            'Root supplies actual review decisions; source author never pre-approves a run')
        free=os.statvfs(output);free=free.f_bavail*free.f_frsize
        writer.json('RESOURCE_BEFORE.json',{'free_disk_bytes':free,'affinity':sorted(os.sched_getaffinity(0)),
            'resources':C.resources(),'exclusive_CPU_claimed':False})
        C.need(free>=7<<30,'Complete source/report/observation/archive reserve')
        # Pin all 467 original source members before importing their inert modules.
        parent_pin_before=I.source_tree(parent,C.PARENT_MANIFEST,clock.check,member_limit=1024)
        C.need(parent_pin_before['members']==467,'Exact whole frozen f4cb source namespace')
        writer.json('PARENT_COMPLETE_SOURCE_PREFLIGHT.json',parent_pin_before)
        sys.path[:0]=[str(parent/'saved'),str(parent/'dependencies/W/saved')]
        import jwr_contract as R
        import ow_saved_contract as OLD
        import ow_saved_sources
        import jwr_sources
        ow_saved_sources.CHECK=clock.check
        _,parent_before=jwr_sources.tree(parent,C.PARENT_MANIFEST,clock.check)
        R.PRODUCER_SOURCE=OLD.PRODUCER_SOURCE=C.PARENT_MANIFEST
        loaded_paths(parent,own)
        pinput=I.parse(load(data['parent_saved_input'],'PARENT_SAVED_INPUT.original.json',16<<20))
        C.need(set(pinput)=={'schema','producer_source_manifest_sha256','producer_archive','archive_report','receipt',
            'producer_source_archive','normal_originals','root_review','resources'}
            and pinput['schema']==R.READER_PROFILE+'.input'
            and pinput['producer_source_manifest_sha256']==C.PARENT_MANIFEST and pinput['resources']==R.resources(),
            'Exact frozen original full saved-reader input, without a source substitution')
        old_review=I.parse(load(pinput['root_review'],'PARENT_ROOT_REVIEW.original.json',4<<20))
        old_identity=hashlib.sha256(I.canonical({k:v for k,v in pinput.items() if k!='root_review'})+b'\n').hexdigest()
        C.need(old_review['schema']==R.READER_PROFILE+'.root-review' and old_review['passed'] is True
            and old_review['input_identity']==old_identity and old_review['source_manifest_sha256']==C.PARENT_MANIFEST
            and all(old_review.get(k) is True for k in R.REVIEW_FLAGS)
            and old_review['actual_new_reader_execution'] is None
            and old_review['new_scientific_execution_authorized'] is False
            and type(old_review['actual_origin_records']) is list and 1<=len(old_review['actual_origin_records'])<=64,
            'All original source/normal/target/whole-reader review premises remain explicit')
        for i,d in enumerate(old_review['actual_origin_records']):load(d,'parent_root_origins/%02d.original'%i,16<<20)
        for key,name in (('producer_archive','ORIGINALS.zip'),('archive_report','ARCHIVE_REPORT.json'),('receipt','RECEIPT.json')):
            C.need(pinput[key]['path']==R.OUTPUT_ROOT+'/'+name,'Same actual producer namespace')
        receipt=I.parse(load(pinput['receipt'],'producer/RECEIPT.original.json',2<<20))
        report=I.parse(load(pinput['archive_report'],'producer/ARCHIVE_REPORT.original.json',128<<20))
        source_raw=load(pinput['producer_source_archive'],'producer/SOURCE_ORIGINALS.zip',16<<20)
        C.need(I.pin(source_raw)==C.PARENT_ZIP,'Exact full frozen f4cb source ZIP')
        C.need(set(pinput['normal_originals'])=={'request','start','status','logs'},'All four original tool text records')
        normal={k:load(d,'normal_originals/'+k+'.json',16<<20) for k,d in pinput['normal_originals'].items()}
        expected={k:pinput['producer_archive'][k] for k in ('bytes','sha256')}
        C.need({k:receipt['archive'][k] for k in ('bytes','sha256')}==expected,'Actual receipt/archive identity')
        from reader_io import Archive
        from inert_json import parse_json
        archive=Archive(pinput['producer_archive']['path'],expected,report,clock.check)
        binding_raw=archive.raw('BINDING.original.json');binding=parse_json(binding_raw)
        from jwr_normal import verify as verify_normal
        actual_normal=verify_normal(normal,binding,archive.json('REQUEST.json'),I.pin(binding_raw),receipt,writer.write)
        from jwr_pipeline import verify as verify_full
        qualified=verify_full(archive,binding,receipt,source_raw,parent,clock.check,progress)
        progress.flush();writer.json('FROZEN_FULL_SAVED_ADMISSION.json',qualified)
        C.need(qualified['passed'] is True,'Full frozen consumer must finish before new value analysis')
        predictions={};prediction_review=rr.get('prediction_review')
        if data['predictions'] is not None:
            prediction_doc=I.parse(load(data['predictions'],'PREDICTIONS.original.json',C.MAX_PREDICTION_BYTES))
            C.need(set(prediction_doc)=={'schema','endpoints'} and prediction_doc['schema']==C.PROFILE+'.prediction-set'
                and set(prediction_doc['endpoints'])==set(qualified['joint_endpoints']),
                'A predictor table must cover every actual complete endpoint')
            predictions=prediction_doc['endpoints']
            C.need(type(prediction_review) is dict and prediction_review.get('prediction_source_and_causal_no_target_path_reviewed') is True,
                'Additional critic causal provenance must be separately reviewed')
            for ep,doc in predictions.items():
                for i,d in enumerate(doc['execution_originals']):load(d,'prediction_origins/'+ep+'/%02d.original'%i,16<<20)
        else:C.need(prediction_review is None,'No approval for a nonexistent predictor')
        from jwr_retained import Retained
        ret=Retained(archive,I.pin(binding_raw)['sha256'],clock.check,endpoint=True)
        maths=Arithmetic(clock.check);observations=Observations(writer)
        for name in C.ENDPOINTS:
            if name not in qualified['joint_endpoints']:continue
            ep=extract_endpoint(ret,name,qualified,observations);graphs.append(ep)
            ans=diagnose(ep,maths,predictions.get(name),prediction_review);answers.append(ans)
            writer.json('diagnostics/'+name+'.json',ans)
            writer.json('normalized_graphs/'+name+'.json',wire(ep))
        C.need(1<=len(graphs)<=3 and sum(len(x['rows']) for x in graphs)<=C.MAX_ROWS,'Bounded actual endpoints')
        policy_status=policy_status_construct(graphs,answers,maths)
        writer.json('SELECTED_POLICY_OPTIMALITY.json',policy_status)
        common_source={'producer_source_manifest_sha256':C.PARENT_MANIFEST,
            'producer_archive':dict(pinput['producer_archive']),
            'producer_binding':I.pin(binding_raw),
            'parent_saved_input':dict(data['parent_saved_input']),
            'original_same_cohort_and_target_release_checked_by_frozen_consumer':True}
        extension=fixed_mu_construct(graphs,answers,maths,common_source)
        C.need(extension['accounted_extension_arithmetic_operations']
            +policy_status['counted_arithmetic_subtractions']<=C.MAX_ADDITIONAL_ARITHMETIC,
            'At most 2229 additional counter units beyond the complete V1 diagnostic')
        writer.json('FIXED_MU_AND_REWEIGHTING.json',extension)
        writer.json('RISK_POINT_RECORDS.json',{'points':maths.points,'accounted_enclosure_operations':maths.operations})
        # Verify the bytes just fsynced and read back, not only the constructor's
        # Python objects. This is a distinct implementation in the same process,
        # not a claim that a second external actual reader has run.
        saved_points=I.parse(I.read(writer.root/'RISK_POINT_RECORDS.json',128<<20,clock.check,
            writer.files['RISK_POINT_RECORDS.json']))
        C.need(saved_points['accounted_enclosure_operations']==maths.operations,'Preserved operation count')
        verifier=Points(saved_points['points'],clock.check)
        observed_files={};checked_graphs=[];checked_answers=[]
        for ep in graphs:
            name=ep['endpoint'];gn='normalized_graphs/'+name+'.json';rn='diagnostics/'+name+'.json'
            saved_graph=from_wire(I.parse(I.read(writer.root/gn,128<<20,clock.check,writer.files[gn])))
            saved_answer=I.parse(I.read(writer.root/rn,128<<20,clock.check,writer.files[rn]))
            verify_observation_files(saved_graph,writer.root,clock.check,observed_files)
            verify_endpoint(saved_graph,saved_answer,verifier,predictions.get(name))
            checked_graphs.append(saved_graph);checked_answers.append(saved_answer)
        saved_policy_status=I.parse(I.read(writer.root/'SELECTED_POLICY_OPTIMALITY.json',16<<20,
            clock.check,writer.files['SELECTED_POLICY_OPTIMALITY.json']))
        policy_status_verification=verify_policy_status(checked_graphs,checked_answers,saved_policy_status)
        writer.json('POLICY_STATUS_SAVED_VERIFICATION.json',policy_status_verification)
        saved_extension=I.parse(I.read(writer.root/'FIXED_MU_AND_REWEIGHTING.json',16<<20,
            clock.check,writer.files['FIXED_MU_AND_REWEIGHTING.json']))
        extension_verification=verify_fixed_mu(checked_graphs,checked_answers,saved_extension,
            verifier,common_source)
        writer.json('FIXED_MU_SAVED_VERIFICATION.json',extension_verification)
        C.need(verifier.used==set(range(len(maths.points))),'Every new numerical record independently consumed once')
        archive.stable()
        result={'schema':C.PROFILE+'.result','passed_before_closing':True,
            'parent_source_manifest_sha256':C.PARENT_MANIFEST,'diagnostic_source_manifest_sha256':args.source_sha,
            'producer_archive':dict(pinput['producer_archive']),
            'complete_inherited_saved_admission_passed':True,'actual_normal':actual_normal,
            'endpoints':answers,'new_finite_risk_points':len(maths.points),
            'fixed_mu_and_reweighting':saved_extension,
            'fixed_mu_independent_saved_verification':extension_verification,
            'selected_policy_optimality':saved_policy_status,
            'selected_policy_independent_saved_verification':policy_status_verification,
            'new_fixed_mu_gradient_training':False,
            'new_enclosure_operations':maths.operations,'point_records_checked':verifier.checks,
            'all_requested_bellman_alias_and_optional_residual_relations_checked':True,
            'new_model_native_codec_target_calls':0,'new_scientific_endpoint_or_weight_update':False,
            'observations_total_bytes':observations.total,'actor_predictions_provided':data['predictions'] is not None,
            'current_saved_own_policy_upper_was_not_used_as_optimal_upper':True,
            'paid_J_acceptance_or_selected_owner_modified':False,'external_adoption':False}
        writer.json('RESULT.json',result)
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        work_end=time.monotonic();clock.close()
        if writer is not None:
            if error is not None:
                try:writer.json('FAILED_PREFIX.json',{'error':error,'new_risk_points_completed':0 if maths is None else len(maths.points),
                    'accounted_operations':0 if maths is None else maths.operations})
                except BaseException as exc:errors.append({'phase':'failure_prefix','error':repr(exc)})
                if maths is not None:
                    try:writer.json('FAILED_NEW_NUMERICAL_RECORDS.json',{'points':maths.points,
                        'complete_normalized_graphs':wire(graphs),'completed_endpoint_reports':answers,
                        'completed_fixed_mu_and_reweighting':extension,
                        'completed_selected_policy_optimality':policy_status,
                        'these_are_failed_prefix_originals_not_a_PASS':True})
                    except BaseException as exc:errors.append({'phase':'numerical_prefix','error':repr(exc)})
            if progress is not None:
                try:progress.flush()
                except BaseException as exc:errors.append({'phase':'admission_reports','error':repr(exc)})
        if archive is not None:
            try:archive.close()
            except BaseException as exc:errors.append({'phase':'original_archive_close','error':repr(exc)})
        if writer is not None:
            try:
                after=I.source_tree(own,args.source_sha,clock.check);C.need(after==before,'Complete own source before/after')
                writer.json('SOURCE_AFTER.json',after)
                if parent_before is not None:
                    _,parent_after=jwr_sources.tree(parent,C.PARENT_MANIFEST,clock.check)
                    C.need(parent_before==parent_after,'Whole unchanged frozen original source')
                    writer.json('PARENT_SOURCE_BEFORE.json',parent_before);writer.json('PARENT_SOURCE_AFTER.json',parent_after)
                if parent_pin_before is not None:
                    current=I.source_tree(parent,C.PARENT_MANIFEST,clock.check,member_limit=1024)
                    C.need(current==parent_pin_before,'Every frozen parent source content and stat token is unchanged')
                    writer.json('PARENT_COMPLETE_SOURCE_AFTER.json',current)
                writer.json('LOADED_MODULES.json',loaded_paths(parent,own))
                for desc,cap in inputs:I.read(Path(desc['path']),cap,clock.check,desc)
                use=resource.getrusage(resource.RUSAGE_SELF)
                writer.json('PROCESS.json',{'error':error,'preservation_errors':errors,
                    'work_wall_seconds':work_end-clock.start,'closing_deadline_offset':clock.end-clock.start,
                    'user_cpu_seconds':use.ru_utime,'system_cpu_seconds':use.ru_stime,'max_rss_kib':use.ru_maxrss,
                    'new_model_native_codec_target_calls':0,'resources':C.resources()})
                archive_report=I.seal(writer,output/'ORIGINALS.zip',clock.check)
                I.write(output/'ARCHIVE_REPORT.json',I.json_bytes(archive_report),clock.check)
            except BaseException as exc:errors.append({'phase':'source_inputs_process_archive_close','error':repr(exc)})
        receipt={'schema':C.PROFILE+'.receipt','passed':bool(error is None and not errors and result and archive_report),
            'error':error,'preservation_errors':errors,'archive':None if archive_report is None else
                {k:archive_report[k] for k in ('path','bytes','sha256','member_count','passed')},
            'wall_seconds':time.monotonic()-clock.start,'new_model_native_codec_target_calls':0,
            'new_finite_enclosure_points':0 if maths is None else len(maths.points),
            'deadline_preserves_only_the_already_durable_prefix':True,'automatic_retry':False,'external_adoption':False}
        if writer is not None:
            try:I.write(output/'RECEIPT.json',I.json_bytes(receipt),clock.check,2<<20)
            except BaseException as exc:
                receipt['passed']=False;receipt['preservation_errors'].append({'phase':'terminal_receipt','error':repr(exc)})
        clock.check();print(I.json_bytes(receipt).decode('ascii'),end='',flush=True)
        clock.check();os._exit(0 if receipt['passed'] else 1)


if __name__=='__main__':main()
