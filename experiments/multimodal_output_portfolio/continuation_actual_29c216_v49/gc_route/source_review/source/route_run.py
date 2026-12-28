"""Complete source/old-point admission, bounded new sampler+codec, durable close."""
from pathlib import Path
import os
import resource
import shutil
import time
import traceback
from rm_io import need,parse,pin,canonical,same,path
from route_files import RouteFiles,source,environment
from route_capture import Capture,SamplerJournal
import route_contract as C


def work(args,root,files,typed,journal,state):
    need(root==C.SOURCE and path(args.output)==C.OUTPUT
         and path(args.binding)==C.REMOTE/'BINDING.json','Fixed independent namespace')
    need(shutil.disk_usage(C.REMOTE).free>=512<<20,'512 MiB available for complete capped evidence and ZIP')
    files.json('REQUEST.json',vars(args))
    raw=files.take_path(args.binding,1<<20)
    need(pin(raw)['sha256']==args.binding_sha,'Actual complete input binding')
    b=parse(raw);need(set(b)=={'schema','source_manifest_sha256','sampler_manifest_sha256',
        'point','current_environment','root_review'},'Exact independent input fields')
    need(b['schema']==C.PROFILE+'.binding' and b['source_manifest_sha256']==args.source_sha
         and b['sampler_manifest_sha256']==C.SAMPLER_SHA,'Same frozen sampler and new outer')
    fixed=parse((root/'provenance/PREPARE_TEN_INPUT.original.json').read_bytes())['point']
    same(b['point'],fixed,'One original point descriptor, no caller-selected row/source')
    state['before']=source(files,root,args.source_sha)
    files.json('SOURCE_BEFORE.json',state['before'])
    unsigned={k:v for k,v in b.items() if k!='root_review'}
    review=files.value(b['root_review'],1<<20)
    expected={'schema':C.PROFILE+'.review','source_manifest_sha256':args.source_sha,
        'binding_without_review_sha256':pin(canonical(unsigned))['sha256'],
        **{k:True for k in C.ROOT_FLAGS},'global_first_run_assertion':None,
        'new_target_access_authorized':False,'new_generation_or_training_authorized':False}
    same(review,expected,'Root independently admits this exact finite functional run')
    env=environment(files)
    same(env,files.value(b['current_environment'],1<<20),'Complete new environment observation original')
    files.json('ENVIRONMENT_BEFORE.json',env);state['environment']=env
    from route_origin import load
    view=load(files,b['point'],state)
    evidence=state['evidence'];archive=state['archive']
    selected={'selected_graphs':[evidence.checked[k] for k in sorted(evidence.checked)],
              'selected_only_not_whole_original_graph_readback':True}
    evidence.close();state['evidence']=None
    selected['archive_scope']=archive.close();state['archive']=None
    files.json('SELECTED_ORIGINALS.json',selected)
    files.unchanged()
    from route_work import run
    answer=run(view,files,typed,journal)
    answer.update(source_manifest_sha256=args.source_sha,input_identity=args.binding_sha,
        original_source_manifest_sha256=C.POINT_SHA,sampler_source_manifest_sha256=C.SAMPLER_SHA)
    files.json('RESULT.json',answer)
    files.budget.work_check()
    return answer


def main(args,root,budget):
    files=None;typed=journal=None;state={'archive':None,'evidence':None,'before':None}
    primary=None;errors=[];answer=None;archived=None;indexes={};math_end=None
    usage_start=resource.getrusage(resource.RUSAGE_SELF)
    try:
        files=RouteFiles(args.output,budget);typed=Capture(files);journal=SamplerJournal(files)
        answer=work(args,root,files,typed,journal,state)
    except BaseException as exc:
        primary={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        math_end=time.monotonic();usage=resource.getrusage(resource.RUSAGE_SELF);budget.close()
        for name in ('evidence','archive'):
            obj=state.get(name)
            if obj is not None:
                try:obj.close();state[name]=None
                except BaseException as e:errors.append({'stage':name,'error':repr(e)})
        if files is not None:
            if primary is not None:
                try:files.json('ERROR.json',primary)
                except BaseException as e:errors.append({'stage':'error_preservation','error':repr(e)})
            for name,obj in (('typed',typed),('sampler',journal)):
                if obj is not None:
                    try:indexes[name]=obj.close()
                    except BaseException as e:errors.append({'stage':name+'_close','error':repr(e)})
            try:
                if state['before'] is not None:
                    after=source(files,root,args.source_sha)
                    same(after,state['before'],'Full new source unchanged')
                    files.json('SOURCE_AFTER.json',after)
                if 'environment' in state:
                    after=environment(files);same(after,state['environment'],'Actual interpreter/numpy unchanged')
                    files.json('ENVIRONMENT_AFTER.json',after)
                files.unchanged()
            except BaseException as e:errors.append({'stage':'source_environment_postimage','error':repr(e)})
            try:
                files.json('PROCESS.json',{'schema':C.PROFILE+'.process','error':primary,
                    'preservation_errors':list(errors),'work_expired':budget.expired,
                    'work_wall_seconds':math_end-budget.start,'cpu_user_seconds':usage.ru_utime-usage_start.ru_utime,
                    'cpu_system_seconds':usage.ru_stime-usage_start.ru_stime,'maxrss_KiB':usage.ru_maxrss,
                    'closing_absolute_offset_seconds':budget.deadline-budget.start,
                    'typed_records':0 if typed is None else len(typed.records),
                    'sampler_records':0 if journal is None else len(journal.rows),'indexes':indexes,
                    'candidate_models_or_gradients_called':False,'randomness_tested':False})
                archived=files.archive()
            except BaseException as e:errors.append({'stage':'archive','error':repr(e)})
        passed=answer is not None and primary is None and not errors and archived is not None and not budget.expired
        receipt={'schema':C.PROFILE+'.receipt','passed':passed,'source_manifest_sha256':args.source_sha,
            'input_identity':args.binding_sha,'archive':archived,'error':primary,
            'preservation_errors':errors,'elapsed_seconds':time.monotonic()-budget.start,
            'closing_seconds':time.monotonic()-math_end,'automatic_retry':False,
            'randomness_generation_quality_or_global_optimality_claimed':False}
        if files is not None:
            try:files.json('RECEIPT.json',receipt)
            except BaseException:os._exit(1)
        budget.check()
        print(canonical(receipt).decode('ascii'),flush=True)
        budget.check()
        os._exit(0 if passed else 1)  # Timer remains armed through stdout; no normal interpreter unwind.
