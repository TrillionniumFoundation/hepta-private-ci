"""Read every saved return; no scientific replay in final verification."""
from collections import Counter
from fractions import Fraction
import io,hashlib,math,struct
import numpy as np
from actor72_io import save,write
from n4_return_reader import read_captures,read_events
from a72g_typed import decode_capture,ImmutableNPYCache,assert_original_words
from tb2_counts import EXPECTED,NAMED_CALLS,CAPTURES,EVENTS,FRAMES,assert_actual

def save_T_owners(result,out):
    owners={'zero':result['zero_T_owner'],**{k:v['owner'] for k,v in result['new_T_proposals'].items()}}
    answer={}
    for name,owner in owners.items():
        owner.validate();buf=io.BytesIO();np.savez(buf,weight=owner.weight,bias=owner.bias)
        raw=buf.getvalue();pin=write(out/('T_OWNER_'+name+'.npz'),raw)
        with np.load(io.BytesIO(raw),allow_pickle=False,max_header_size=65536) as z:
            if set(z.files)!={'weight','bias'}:raise ValueError('Complete T checkpoint')
            for key,a in owner.arrays():
                b=z[key]
                if b.dtype!=a.dtype or b.shape!=a.shape or b.tobytes()!=a.tobytes():raise ValueError('T checkpoint words')
        answer[name]={'file':'T_OWNER_'+name+'.npz',**pin,'identity':owner.identity,
            'base_owner_identity':owner.base_owner_identity,'source_manifest':owner.source_manifest_sha256,
            'beta':owner.beta,'parameter_words':6392,'all_words_read_back':True,'automatic_adoption':False}
    save(out/'T_OWNER_IDENTITIES.json',answer);return answer

def readback(store,meter,result,result_name,close,out):
    counts=assert_actual(meter.record());names=tuple(sorted(store.names))
    if (len(names)!=CAPTURES or close['status']!='ACKNOWLEDGED_COMPLETE'
        or close['error'] is not None or close['storage_failed']
        or any(close[k]!=CAPTURES for k in ('captures_recorded','captures_durable'))
        or any(close[k]!=EVENTS for k in ('events_recorded','events_durable'))
        or any(close['frontier'][k]!=FRAMES for k in ('completed_frames','durable_frames'))
        or close['pending_capture_names'] or close['pending_content_records'] or close['pending_array_cache_entries']
        or close['failed_frames_recorded'] or close['failed_frames_durable']):
        raise ValueError('Exact complete successful storage frontier')
    roles=Counter();pins={};native=[];requests={};initial_frame=final_frame=None;result_found=False
    cache=ImmutableNPYCache();iterator=read_captures(store.root,names)
    value=cap=None;comparison=None;read_failure=None
    try:
        for name,cap in iterator:
            m=cap['manifest'];pin={'manifest_sha256':m['frame']['manifest_sha256'],
                'frame_sha256':m['frame']['sha256'],'frame_sequence':m['frame_sequence'],
                'capture_sequence':m['capture_sequence']};pins[name]=pin
            # The original framing reader still rereads/hashes every referenced
            # content. Share only completely checked immutable NPY buffers.
            value=decode_capture(cap,actual_actor24_classes=False,array_cache=cache)
            call=m['computation_returned']
            if call is not None:
                if call['phase']!='T_v2':raise ValueError('Unexpected scientific phase')
                if call['role']=='actual_return_before_any_assert':roles[call['operation']]+=1
                elif call['role']=='before_actual_call':requests.setdefault(call['operation'],[]).append(m['frame_sequence'])
            if name.endswith('_INITIAL_GENERATION_certificate'):initial_frame=m['frame_sequence']
            if name.endswith('_FINAL_GENERATION_certificate'):final_frame=m['frame_sequence']
            if name.endswith('_native_original'):native.append(value)
            if name==result_name:
                comparison=assert_original_words(value,result)
                result_found=True
            # Do not keep the previous decoded graph while the next expands.
            value=cap=None
    except BaseException as e:
        read_failure=e
        try:e.add_note('T v3 readback cache before release: '+str(cache.report()))
        except BaseException:pass  # Optional diagnostics never replace first failure.
        raise
    finally:
        try:iterator.close()
        except BaseException as e:
            if read_failure is None:raise
            try:read_failure.add_note('Additional reader close failure: '+repr(e))
            except BaseException:pass
        finally:
            value=cap=None
            cache_report=cache.close()
            read_failure=None
    save(out/'ALL_CAPTURE_IDENTITIES.json',pins)
    if dict(roles)!=EXPECTED or not result_found:raise ValueError('Every complete actual return graph')
    events=list(read_events(store.root));save(out/'COMPLETE_ORIGINAL_EVENTS.json',events)
    if (len(events)!=2 or initial_frame is None or final_frame is None or not initial_frame<final_frame
        or len(requests.get('target_payload_read',()))!=8
        or any(v<=initial_frame for v in requests['target_descriptor_read'])
        or not all(initial_frame<v<final_frame for v in requests['target_payload_read'][:2])
        or not all(v>final_frame for v in requests['target_payload_read'][2:])
        or not all(v>final_frame for v in requests['actual_joint_hard_score'])):
        raise ValueError('Exact initial generation -> text training -> final generation -> all-target scoring order')
    commands=[r['command'] for r in native if r.get('operation')=='native_numeric' and r.get('phase')=='request']
    terminals=[r for r in native if r.get('operation')=='native_worker_terminal']
    if (len(native)!=39 or commands!=['HELLO']+['LINEARIZE']*8+['QUIT'] or len(terminals)!=1
        or terminals[0]['exit_code']!=0 or terminals[0]['failed']):
        raise ValueError('One fresh native session, no VJP/old handle')
    answer={'schema':'ndu.text-block.complete-readback.v2','passed':True,'counts':counts,
        'complete_result':{'name':result_name,**pins[result_name]},'native_callback_count':39,
        'native_commands':commands,'native_terminal':terminals[0],
        'initial_seal_frame':initial_frame,'final_seal_frame':final_frame,
        'target_payload_request_frames':requests['target_payload_read'],
        'all_capture_typed_words_expanded':CAPTURES,'source_scientific_replay_calls':0,
        'immutable_readback_cache':cache_report,'complete_original_word_equality':comparison,
        'new_target_replay_reads':0,'archive_and_normal_success_still_required':True}
    save(out/'COMPLETE_RETURN_READBACK.json',answer);return answer

def human(x):
    if type(x) is np.ndarray:return human(x.tolist())
    if isinstance(x,np.generic):return human(x.item())
    if type(x) is bytes:return {'bytes_hex':x.hex(),'bytes':len(x),'sha256':hashlib.sha256(x).hexdigest()}
    if type(x) is float and not math.isfinite(x):return {'F64_word':struct.pack('>d',x).hex()}
    if x is None or type(x) in (str,bool,int,float,Fraction):return x
    if type(x) in (tuple,list):return [human(v) for v in x]
    if type(x) is dict:
        if all(type(k) is str for k in x):return {k:human(v) for k,v in x.items()}
        return [{'key':human(k),'value':human(v)} for k,v in x.items()]
    raise TypeError('Explicit result summary projection only')

def summary(result,owners,readback,seconds,commit,source_sha,executor_sha):
    proposals={}
    for name,p in result['new_T_proposals'].items():
        c=p['proposal_check'];raw=p['complete_solver_return']
        proposals[name]={'solver_status':raw.get('status'),'solver_message':raw.get('message'),
            'fallback_to_zero':p['fallback_to_zero'],'supported':c['supported'],'reason':c['reason'],
            'minimum_exact_margin':c.get('minimum_exact_margin'),'constraints':c['constraint_count'],
            'same_parameter_capacity':6392,'proposed_texts':[{'row':s['ordinal'],'path':s['path'],
                'old':s['alignment']['incumbent'],'new':s['alignment']['proposed_bytes'],
                'distance_before':s['original_distance'],'distance_after':s['alignment']['minimum_distance']}
                for s in p['samples']],'T_checkpoint':owners[name]}
    hard={}
    for key,r in result['hard_scores']['rows'].items():hard[key]={
        'qualities':r['quality']['per_modality'],'joint':r['quality']['joint'],
        'payloads':r['actual_payloads'],'target_identity':r['target_identity'],
        'emission_identity':r['emission_identity']}
    return human({'schema':'ndu.text-block.actual-result.v2','passed':True,'published_commit':commit,
        'source_manifest_sha256':source_sha,'executor_manifest_sha256':executor_sha,'work_seconds':seconds,
        'input_provenance':result['input_provenance'],'development_exposure':result['development_exposure'],
        'base_owner_identity':result['base_owner_identity'],'base_original_words_unchanged':True,
        'T_owners':owners,'proposals':proposals,'hard_scores':hard,
        'actual_objectives':result['actual_objectives'],'finite_menu':result['finite_menu'],
        'full_reachable_realization':result['candidate_generation']['realization'],
        'initial_generation_seal':result['initial_generation']['seal'],
        'final_generation_seal':result['candidate_generation']['seal'],
        'target_gate':result['target_gate'],'planned_semantic_counts':result['planned_semantic_counts'],
        'fee_contract':result['fee_contract'],'complete_return_readback':readback,
        'candidate_generation_uses_own_new_T_plus_this_run_actual_shared_intermediates':True,
        'candidate_does_not_rerun_encoder_QVI_head':True,
        'offline_enumeration_work_separate_from_normative_single_path_fee':True,
        'ordinary_F64_objectives_not_strict_real_gain_certificate':True,
        'all_16_contexts_development_no_new_holdout':True,'automatic_adoption':False})
