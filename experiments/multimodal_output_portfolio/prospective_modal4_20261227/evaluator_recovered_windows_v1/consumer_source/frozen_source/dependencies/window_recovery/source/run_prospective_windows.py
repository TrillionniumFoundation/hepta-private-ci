"""One bounded source-published operator stage; this file never starts jobs."""
import argparse
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'source'),str(ROOT/'source'/'vendor_window')]
from pp_io import read,external,parse,pin,save,source,preserve,require_archive,relative
from pp_contract import PROFILE,LIMITS,inventory


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--phase',choices=('select','head','window','collect'),required=True)
    ap.add_argument('--ordinal',type=int,default=None)
    for k in ('binding','publication','output'):ap.add_argument('--'+k,type=Path,required=True)
    for k in ('binding-sha256','publication-sha256','source-manifest','published-commit'):
        ap.add_argument('--'+k,required=True)
    args=ap.parse_args();began=time.monotonic()
    if args.phase not in ('window','collect'):
        raise ValueError('Recovery inherits original select and HEAD; no new selection or HEAD')
    if (args.phase=='window')!=(args.ordinal is not None) or (args.ordinal is not None and args.ordinal not in range(7)):
        raise ValueError('Only one window stage has an exact fixed ordinal')
    files=source(ROOT,args.source_manifest)
    interpreter=parse(read(ROOT/'metadata'/'CODEC_ENVIRONMENT_PROJECTION.json',16384))
    if (sys.version_info[:3]!=(3,12,3) or sys.implementation.name!='cpython'
            or sys.executable!=interpreter['invoked_python']
            or str(Path(sys.executable).resolve())!=interpreter['resolved_python']
            or pin(read(sys.executable,16<<20))!={k:interpreter['python'][k] for k in ('bytes','sha256')}):
        raise ValueError('Original desktop codec interpreter; no inferred GPU/CPU substitution')
    raw_binding=read(args.binding,2<<20);raw_publication=read(args.publication,131072)
    if pin(raw_binding)['sha256']!=args.binding_sha256 or pin(raw_publication)['sha256']!=args.publication_sha256:
        raise ValueError('Full actual binding/publication identity')
    binding,publication=parse(raw_binding),parse(raw_publication)
    if (binding['schema']!='ndu.modal4.prospective-window-binding.v2'
            or binding['phase']!=args.phase or binding['ordinal']!=args.ordinal
            or publication['schema']!='ndu.modal4.prospective-window-publication.v2'
            or publication['commit']!=args.published_commit
            or publication['source_manifest_sha256']!=args.source_manifest
            or publication['binding_sha256']!=args.binding_sha256
            or publication['authorize_once']!=binding['normal_key']
            or publication['source_full_readback_passed'] is not True
            or publication['actual_checkpoint_export_and_mode_freeze_verified'] is not True
            or publication['scientific_evaluation_or_training_authorized'] is not False):
        raise ValueError('This exact future operator stage authorization')
    if not args.output.is_absolute() or args.output.exists() or args.output.is_symlink():
        raise ValueError('New absolute output; no retry or replacement of a failed stage')
    lim=LIMITS[args.phase]
    os.umask(0o077);resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))
    resource.setrlimit(resource.RLIMIT_CPU,(1200,1260))
    resource.setrlimit(resource.RLIMIT_FSIZE,(256<<20,256<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    def alarm(signum,frame):raise TimeoutError('Frozen operator stage and preservation time bound')
    signal.signal(signal.SIGALRM,alarm);signal.alarm(lim['seconds']+120)
    import shutil
    if shutil.disk_usage(args.output.parent).free<(1<<30 if args.phase=='window' else 128<<20):
        raise OSError('Predeclared free-space admission; no media/model operation occurred')
    from fresh_io import Output
    out=Output(args.output,lim['seconds'],lim['raw_bytes']);failure=None;result=None;archive=None
    actual_private={'whole_annotation_source_attempts':0,'whole_annotation_source_returns':0,
        'private_plan_attempts':0,'private_plan_returns':0,
        'new_media_GETs':None if args.phase=='window' else 0,
        'encoder_or_model_calls':0,'prospective_score_or_training_calls':0}
    try:
        out.put('BINDING.original.json',raw_binding);out.put('PUBLICATION.original.json',raw_publication)
        from recovery_lineage import admit_recovery
        out.json('RECOVERY_ADMISSION.json',admit_recovery(binding,publication,args,out))
        metadata=parse(read(ROOT/'metadata'/'SEVEN_VIDEO_METADATA.json',65536));inventory(metadata)
        from pp_admission import admit_export,admit_phase
        frozen,checkpoint=admit_export(binding['checkpoint_export'])
        out.json('CHECKPOINT_PREREQUISITE.json',checkpoint)
        if binding['model_freeze_identity']!=frozen['identity']:raise ValueError('Same actual frozen method')
        producer={'source_profile':PROFILE,'source_manifest_sha256':args.source_manifest,
            'source_commit':args.published_commit,'publication_sha256':args.publication_sha256,
            'input_binding_sha256':args.binding_sha256,'model_freeze_identity':frozen['identity'],
            'phase':args.phase,'ordinal':args.ordinal}
        if args.phase=='select':
            from pp_selection import select
            from pp_windows import public_plan
            original=parse(read(ROOT/'source'/'vendor_window'/'CODEC_INPUT_original.json',65536))
            expected=original['window_input']['annotations']
            if binding['annotations']!=expected:raise ValueError('Original exact CSV source paths and identities')
            raws={}
            for name,rec in expected.items():
                out.check();actual_private['whole_annotation_source_attempts']+=1
                raw=external(rec,16<<20)
                actual_private['whole_annotation_source_returns']+=1
                out.put('private/annotation_'+name+'.original.csv',raw);raws[name]=raw
            selected=select(metadata,frozen,raws)
            private_pin=out.json('private/WINDOW_PLAN.json',selected)
            public=public_plan(selected,{k:private_pin[k] for k in ('bytes','sha256')})
            public_pin=out.json('public/WINDOW_PLAN.json',public)
            result={'schema':'ndu.modal4.prospective-selection-result.v2','complete':True,
                'private_plan':private_pin,'public_plan':public_pin,'selection_identity':selected['identity'],
                'model_freeze_identity':frozen['identity'],'producer_identity':producer,
                'operator_whole_CSV_reads':2,'new_media_or_model_calls':0,'replacement':False}
            out.json('RESULT.json',result)
        elif args.phase in ('head','window'):
            selection,proof=admit_phase(binding['selection_job'],source_sha=args.source_manifest,phase='select')
            out.json('SELECTION_PREREQUISITE.json',proof)
            selection_root=Path(binding['selection_job']['root'])
            pub_raw=read(relative(selection_root,selection['public_plan']['name']),65536,selection['public_plan'])
            out.put('PUBLIC_WINDOW_PLAN.original.json',pub_raw);public=parse(pub_raw)
            from pp_windows import head_sources,run_window
            if args.phase=='head':
                result=head_sources(public,metadata,frozen,output=out,producer_identity=producer)
            else:
                head,head_proof=admit_phase(binding['head_job'],source_sha=args.source_manifest,phase='head')
                out.json('HEAD_PREREQUISITE.json',head_proof)
                actual_private['private_plan_attempts']+=1
                selected_raw=read(relative(selection_root,selection['private_plan']['name']),131072,selection['private_plan'])
                actual_private['private_plan_returns']+=1
                out.put('private/WINDOW_PLAN.original.json',selected_raw);selected=parse(selected_raw)
                from range_cohort_runtime import environment,verify_native,verify_files
                original=parse(read(ROOT/'source'/'vendor_window'/'CODEC_INPUT_original.json',65536))
                if binding['codec_environment']!=original['window_input']['environment']:
                    raise ValueError('Exact already-built desktop codec environment; no install or GPU substitution')
                plan_raw=read(ROOT/'source'/'vendor_window'/'CODEC_INSTALL_PLAN.json',65536)
                av,np,env=environment({'environment':binding['codec_environment']},plan_raw,out)
                import neural_media_codecs as codec
                result=run_window(args.ordinal,selected,public,head,metadata,frozen,av=av,np=np,
                    codec=codec,output=out,producer_identity=producer)
                actual_private['new_media_GETs']=len(result['cache']['GET_attempts'])
                out.json('CODEC_AFTER.json',{'native':verify_native(env['codec_environment'],out,'AFTER'),
                    'files':verify_files(env['codec_environment'])})
        else:
            from pp_readback import collect
            result=collect(binding,metadata,frozen,source_sha=args.source_manifest,output=out)
            out.json('RESULT.json',result)
        if source(ROOT,args.source_manifest)!=files:raise ValueError('Every source original unchanged')
        out.json('SOURCE_AFTER.json',{'source_manifest_sha256':args.source_manifest,'files':files,'unchanged':True})
    except BaseException as exc:
        failure={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        if args.phase=='window' and (args.output/'ACTUAL_PREFIX.json').is_file():
            try:
                prefix=parse(read(args.output/'ACTUAL_PREFIX.json',16<<20))
                if prefix['cache'] is not None:actual_private['new_media_GETs']=len(prefix['cache']['GET_attempts'])
                else:actual_private['new_media_GETs']=0
            except BaseException as exc:
                if failure is None:failure={'type':type(exc).__name__,'message':str(exc)}
        if not (args.output/'SOURCE_AFTER.json').exists():
            try:
                actual_source=source(ROOT,args.source_manifest)
                out.json('SOURCE_AFTER.json',{'source_manifest_sha256':args.source_manifest,
                    'files':actual_source,'unchanged':actual_source==files})
            except BaseException as exc:
                if failure is None:failure={'type':type(exc).__name__,'message':str(exc)}
        try:out.json('ACTUAL_OPERATOR_IO.json',actual_private)
        except BaseException as exc:
            if failure is None:failure={'type':type(exc).__name__,'message':str(exc)}
        try:out.finish('PASSED' if failure is None else 'FAILED',failure)
        except BaseException as exc:
            if failure is None:failure={'type':type(exc).__name__,'message':str(exc)}
        archive=preserve(args.output,Path(str(args.output)+'.original.zip'),cap=lim['archive_bytes'])
        try:require_archive(archive)
        except BaseException as exc:
            if failure is None:failure={'type':type(exc).__name__,'message':str(exc)}
        receipt={'schema':'ndu.modal4.prospective-window-receipt.v2','passed':failure is None,
            'error':failure,'archive':archive,'phase':args.phase,'ordinal':args.ordinal,
            'source_manifest_sha256':args.source_manifest,'source_commit':args.published_commit,
            'binding_sha256':args.binding_sha256,'elapsed_seconds':time.monotonic()-began,
            'automatic_retry_or_followup':False,'normal_terminal_separately_required':True}
        save(Path(str(args.output)+'.RECEIPT.json'),receipt);signal.alarm(0)
    print(__import__('json').dumps({'passed':failure is None,'phase':args.phase,'ordinal':args.ordinal,
        'new_encoder_calls':0,'archive':archive['archive_record'],'error':failure},sort_keys=True))
    return 0 if failure is None else 1


if __name__=='__main__':raise SystemExit(main())
