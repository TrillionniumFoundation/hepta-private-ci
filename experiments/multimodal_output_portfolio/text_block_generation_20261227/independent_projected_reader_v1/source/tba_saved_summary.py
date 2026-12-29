"""Bind the saved JSON result to the independently decoded original graph.

No producer helper, model, solver, codec, transcendental or native call runs.
Projection below is a transport conversion of already-returned values only.
"""
from fractions import Fraction
import hashlib
import math
import struct
import numpy as np
from actor72_io import save
from tba_contract import SOURCE_SHA,EXECUTOR_SHA,COMPLETE,MODES
from tba_words import equal_json,words


def json_projection(value):
    visits=0
    def convert(x,depth=0):
        nonlocal visits
        visits+=1
        if visits>4_000_000 or depth>256:
            raise ValueError('Fixed complete saved JSON projection bound')
        if type(x) is np.ndarray:return convert(x.tolist(),depth+1)
        if isinstance(x,np.generic):return convert(x.item(),depth+1)
        if type(x) is bytes:
            return {'bytes_hex':x.hex(),'bytes':len(x),'sha256':hashlib.sha256(x).hexdigest()}
        if type(x) is Fraction:
            return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
        if type(x) is float and not math.isfinite(x):
            return {'F64_word':struct.pack('>d',x).hex()}
        if x is None or type(x) in (str,bool,int,float):return x
        if type(x) in (tuple,list):return [convert(v,depth+1) for v in x]
        if type(x) is dict:
            if all(type(k) is str for k in x):return {k:convert(v,depth+1) for k,v in x.items()}
            return [{'key':convert(k,depth+1),'value':convert(v,depth+1)} for k,v in x.items()]
        raise TypeError('Only already-saved plain summary values')
    return convert(value)


def audit(frames,admitted,out,check,protocol):
    final=frames['final'];rows=admitted['rows'];result=rows['RESULT.json']
    rb=rows['COMPLETE_RETURN_READBACK.json'];counts=rows['ACTUAL_COUNTS.json']['counts']
    original_pins={n:{k:p[k] for k in ('manifest_sha256','frame_sha256','frame_sequence','capture_sequence')}
                   for n,p in frames['pins'].items()}
    check('all3063 producer identities equal independent typed read',rows['ALL_CAPTURE_IDENTITIES.json']==original_pins
          and rb['complete_result']==dict(name=COMPLETE,**original_pins[COMPLETE]))
    check('two exact final event originals',equal_json(rows['COMPLETE_ORIGINAL_EVENTS.json'],json_projection(frames['events'])))
    check('producer complete readback counts',rb['schema']=='ndu.text-block.complete-readback.v2'
          and rb['passed'] is True and rb['all_capture_typed_words_expanded']==3063
          and rb['counts']['named_calls']==1208 and rb['counts']['captures']==3063
          and rb['counts']['events']==2 and rb['counts']['frames']==3065
          and rb['counts']['actual_record']==counts
          and rb['native_callback_count']==39
          and rb['native_commands']==['HELLO']+['LINEARIZE']*8+['QUIT']
          and rb['native_terminal']['exit_code']==0 and rb['native_terminal']['failed'] is False
          and rb['source_scientific_replay_calls']==0 and rb['new_target_replay_reads']==0)
    initial=[p['frame_sequence'] for n,p in frames['pins'].items() if n.endswith('_INITIAL_GENERATION_certificate')]
    final_frames=[p['frame_sequence'] for n,p in frames['pins'].items() if n.endswith('_FINAL_GENERATION_certificate')]
    payload_frames=[r['frame'] for r in frames['requests'].values() if r['operation']=='target_payload_read']
    check('readback actual target/seal frame identities',initial==[rb['initial_seal_frame']]
          and final_frames==[rb['final_seal_frame']] and payload_frames==rb['target_payload_request_frames'])
    from tba_typed import ARRAY_CACHE,ARRAY_BYTES
    cache=rb['immutable_readback_cache'];equality=rb['complete_original_word_equality']
    check('released producer immutable cache complete identity set',cache['schema']=='ndu.T.immutable-readback-cache.v3'
          and cache['closed'] is True and cache['held_entries']==cache['held_NPY_bytes']==0
          and cache['cap_bytes']==128<<20 and cache['cap_entries']==32768
          and cache['unique_contents']==len(ARRAY_CACHE) and cache['unique_NPY_bytes']==ARRAY_BYTES
          and 0<=cache['unique_NPY_bytes']<=128<<20 and 0<=cache['unique_contents']<=32768
          and cache['array_appearances']==cache['cache_hits']+cache['unique_contents']
          and cache['every_appearance_hash_and_declaration_checked'] is True
          and cache['backing_storage_is_original_immutable_bytes'] is True)
    check('producer live versus retained equality bounded receipt',equality['passed'] is True
          and equality['complete_ordered_typed_words'] is True and 0<equality['visits']<=2_000_000
          and 0<=equality['max_depth']<=48 and equality['original_model_seal_recomputed'] is False)
    release=rows['READBACK_MEMORY_RELEASE.json']
    check('large producer graphs released before streaming archive',release['schema']=='ndu.T.readback-memory-release.v3'
          and release['scientific_return_received'] is True
          and release['large_actual_and_decoded_graph_locals_released'] is True
          and type(release['gc_unreachable_objects_collected']) is int and release['gc_unreachable_objects_collected']>=0
          and release['archive_member_read_bytes']==1<<20 and release['archive_memory_or_success_guaranteed'] is False
          and release['original_journal_and_checkpoints_unchanged'] is True)
    owners=rows['T_OWNER_IDENTITIES.json'];proposals={};lp_originals={}
    for rank,(name,p) in enumerate(final['new_T_proposals'].items()):
        c=p['proposal_check'];raw=p['complete_solver_return']
        proposals[name]={'solver_status':raw.get('status'),'solver_message':raw.get('message'),
            'fallback_to_zero':p['fallback_to_zero'],'supported':c['supported'],'reason':c['reason'],
            'minimum_exact_margin':c.get('minimum_exact_margin'),'constraints':c['constraint_count'],
            'same_parameter_capacity':6392,'proposed_texts':[{'row':s['ordinal'],'path':s['path'],
                'old':s['alignment']['incumbent'],'new':s['alignment']['proposed_bytes'],
                'distance_before':s['original_distance'],'distance_after':s['alignment']['minimum_distance']}
                for s in p['samples']],'T_checkpoint':owners[name]}
        entry=frames['selected']['bounded_T_LP'][rank]
        margin_entry=frames['selected']['exact_T_margin_check'][rank]
        lp_originals[name]={'raw_solver_capture':{'name':entry['name'],**frames['pins'][entry['name']]},
            'postprojection_check_capture':{'name':margin_entry['name'],**frames['pins'][margin_entry['name']]},
            'complete_raw_solver_return':words(raw),'complete_postprojection_check':words(c),
            'supported_owner_uses_projected_x_only':True,'raw_return_and_gamma_unmodified':True,
            'no_solver_replay':True,'no_optimality_or_gain_inferred_from_gamma':True}
    hard={key:{'qualities':r['quality']['per_modality'],'joint':r['quality']['joint'],
               'payloads':r['actual_payloads'],'target_identity':r['target_identity'],
               'emission_identity':r['emission_identity']} for key,r in final['hard_scores']['rows'].items()}
    expected={'schema':'ndu.text-block.actual-result.v2','passed':True,'published_commit':admitted['published_commit'],
        'source_manifest_sha256':SOURCE_SHA,'executor_manifest_sha256':EXECUTOR_SHA,
        'work_seconds':rows['PROCESS.json']['work_wall_seconds'],
        'input_provenance':final['input_provenance'],'development_exposure':final['development_exposure'],
        'base_owner_identity':final['base_owner_identity'],'base_original_words_unchanged':True,
        'T_owners':owners,'proposals':proposals,'hard_scores':hard,
        'actual_objectives':final['actual_objectives'],'finite_menu':final['finite_menu'],
        'full_reachable_realization':final['candidate_generation']['realization'],
        'initial_generation_seal':final['initial_generation']['seal'],
        'final_generation_seal':final['candidate_generation']['seal'],'target_gate':final['target_gate'],
        'planned_semantic_counts':final['planned_semantic_counts'],'fee_contract':final['fee_contract'],
        'complete_return_readback':rb,
        'candidate_generation_uses_own_new_T_plus_this_run_actual_shared_intermediates':True,
        'candidate_does_not_rerun_encoder_QVI_head':True,
        'offline_enumeration_work_separate_from_normative_single_path_fee':True,
        'ordinary_F64_objectives_not_strict_real_gain_certificate':True,
        'all_16_contexts_development_no_new_holdout':True,'automatic_adoption':False}
    check('entire actual JSON result equals independent retained-word projection',equal_json(result,json_projection(expected)))
    check('same fixed semantic matrix and six modes',result['planned_semantic_counts']==protocol['semantic_counts']
          and set(result['actual_objectives'])==set(MODES) and len(result['hard_scores'])==24
          and sum(len(v['value']['payloads']) for v in result['hard_scores'])==96)
    checked=rows['outer/OUTER_RESULT.json']['success_validation']
    check('root outer actual saved gate totals',checked['passed'] is True and checked['named_returns']==1208
          and checked['captures']==3063 and checked['frames']==3065 and checked['hard_payloads']==96
          and checked['target_payload_reads']==8 and checked['LP_calls']==2
          and checked['native_LINEARIZE']==8 and checked['native_VJP']==0 and checked['new_compile']==0
          and checked['selected_global_mode']==result['finite_menu']['selected_global_mode'])
    save(out/'RAW_LP_AND_PROJECTED_WORDS.json',lp_originals)
    answer={'passed':True,'all_summary_fields_bound_to_original_typed_graph':True,
            'all3063_capture_identities_matched':True,'raw_solver_and_projected_arrays_preserved':True,
            'gamma_is_not_a_postprojection_margin_bound':True,'new_scientific_calls':0,
            'new_private_target_source_reads':0,'producer_live_memory_equality_is_a_source_bound_original_receipt':True}
    save(out/'SAVED_RESULT_COMPLETE_WORD_BINDING.json',answer)
    return answer
