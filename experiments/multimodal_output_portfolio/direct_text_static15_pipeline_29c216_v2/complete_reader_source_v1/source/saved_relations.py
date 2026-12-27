"""Compare saved words, typed fields and ordinary Fraction bookkeeping only.
No model, codec, exp/log, affine-reference, quantizer, objective or VJP evaluation.
"""
from collections import Counter
from fractions import Fraction as F
import hashlib
import json
import struct
import numpy as np
from audit_io import pin, encoded, parse
from cas_reader import public_value, array_pin, word

KEY = ('static', 15)
PHASES = {'admission':2, 'public_restore':65, 'owner_restore_and_replace':23,
          'fees':3, 'fixed_endpoint':78, 'saved_reference_comparison':21,
          'exposed_exports':6, 'original_smooth_forward':3}
WORK_KEYS = ('input','initial','readout','head4','actor','kernel','q_step','actuator',
             'scalar_multiply','scalar_add','tanh','sigmoid','critic','routing_policy',
             'serialize','decode','visible_check','compose')
EXTRA_LABELS = {
 'mm4.input.complete_public_return':1, 'fixed.complete_original_public_and_old23_kernel_return':1,
 'fixed.original_full_old23_kernel_nontext_words':1, 'fixed.complete_owner_replacement':1,
 'fixed.original_fee_policy_and_all_row_fee_words':1, 'modal.complete_root_return':2,
 'modal.actuator_partial':14, 'modal.complete_direct_return':8, 'modal.complete_common_static_return':2,
 'modal.complete_hard_output_return':2, 'fixed.complete_row_generation_seal':2,
 'fixed.complete_generation_graph':1, 'fixed.complete_cohort_generation_seal':1,
 'fixed.exports.original8payload_admission':1, 'Direct.export.request':3,
 'Direct.export.raw_return':3, 'Direct.export.parsed_return':3,
 'Direct.complete_fixed_target_export_admission':1, 'fixed.exports.complete_admission':1,
 'Direct.cache.reuse_request':1, 'Direct.cache.complete_return':1,
 'fixed.complete_hard_evaluation_return_before_checks':1,
 'fixed_smooth.complete_direct_static_forward':1, 'fixed.complete_original_smooth_forward_return':1,
 'fixed.complete_pipeline_return_before_final_checks':1, 'fixed.complete_phase_ledgers':1}


def fraction(value):
    if type(value) is F:
        return value
    if type(value) is dict and set(value) == {'numerator','denominator'}:
        result = F(int(value['numerator']), int(value['denominator']))
        if public_value(result) != value:
            raise ValueError('reduced exact saved Fraction')
        return result
    raise TypeError('exact saved Fraction')


def digest(value):
    return hashlib.sha256(json.dumps(public_value(value), sort_keys=True, separators=(',',':'),
                                    ensure_ascii=True, allow_nan=False).encode()).hexdigest()


def same_saved(a, b):
    # Structural equality of selected saved returns, never numerical reevaluation.
    if type(a) is not type(b):
        return False
    if type(a) is np.ndarray:
        return a.dtype == b.dtype and a.shape == b.shape and a.tobytes(order='C') == b.tobytes(order='C')
    if type(a) is float:
        return struct.pack('<d', a) == struct.pack('<d', b)
    if type(a) in (list, tuple):
        return len(a) == len(b) and all(same_saved(x,y) for x,y in zip(a,b))
    if type(a) is dict:
        return list(a) == list(b) and all(same_saved(a[k],b[k]) for k in a)
    return a == b


def check_calls(r, science, audit):
    calls = science.json('FINAL_CALLS.json')
    contract = science.json('frozen_source/COUNT_CONTRACT.json')
    audit.check('calls.phase_contract', set(calls) == set(PHASES)
                and contract['success_named_call_boundaries'] == PHASES)
    used = set()
    total_work = dict.fromkeys(WORK_KEYS, 0)
    summaries = []
    for phase, count in PHASES.items():
        data = calls[phase]
        limit = dict.fromkeys(WORK_KEYS, 0)
        if phase == 'public_restore':
            limit['decode'] = 8
        if phase == 'fixed_endpoint':
            limit.update(input=2, initial=2, readout=2, head4=2, actuator=8,
                         scalar_multiply=579440, scalar_add=609264, tanh=29824,
                         serialize=8, decode=16, visible_check=16, compose=2)
        audit.check('calls.phase:' + phase, len(data['rows']) == count
                    and data['limits'] == data['reserved'] == data['returned_work'] == limit
                    and data['failed'] is False and data['hardware_time_calibrated'] is False
                    and data['target_release_authorized'] is False)
        cumulative = dict.fromkeys(WORK_KEYS, 0)
        previous_request = 0
        for i, row in enumerate(data['rows'], 1):
            audit.check('calls.flags:%s:%d' % (phase,i), row['id'] == i and set(row) == {
                'id','label','reservation_accepted','request_retained','operator_entered','returned',
                'return_retained','work','request_receipt','return_receipt'} and all(row[k] is True for k in
                ('reservation_accepted','request_retained','operator_entered','returned','return_retained')))
            req = r.ack(row['request_receipt'], row['label'] + ':request')
            ret = r.ack(row['return_receipt'], row['label'] + ':return')
            audit.check('calls.order:%s:%d' % (phase,i), previous_request < req < ret
                        and req not in used and ret not in used)
            previous_request = req
            used.update((req, ret))
            audit.check('calls.work_domain:%s:%d' % (phase,i), set(row['work']) == set(WORK_KEYS)
                        and all(type(v) is int and v >= 0 for v in row['work'].values()))
            for k in WORK_KEYS:
                cumulative[k] += row['work'][k]
                total_work[k] += row['work'][k]
            with r.open(req) as nav:
                keys = [nav.view.materialize(k) for k,v in nav.node()['items']]
                audit.check('calls.request:%s:%d' % (phase,i), set(keys) == {'id','args','kwargs','work','reserved'}
                            and nav.get('id') == i and nav.get('work') == row['work']
                            and nav.get('reserved') == cumulative and nav.node('args')['kind'] == 'tuple'
                            and nav.node('kwargs')['kind'] == 'dict')
            if row['work']['decode']:
                with r.open(ret) as nav:
                    result = nav.node()
                    audit.check('calls.decode_saved_success:%s:%d' % (phase,i), result['kind'] == 'tuple'
                                and len(result['items']) == 3 and nav.get(0) is True)
            summaries.append({'phase':phase, 'id':i, 'label':row['label'],
                              'request':row['request_receipt'], 'return':row['return_receipt'], 'work':row['work']})
        audit.check('calls.actual_integer_sum:' + phase, cumulative == limit)
    audit.check('calls.201_402', len(summaries) == 201 and len(used) == 402)
    extras = Counter(r.entries[i-1]['label'] for i in range(1,459) if i not in used)
    audit.check('calls.56_source_extra_snapshots', dict(extras) == EXTRA_LABELS and sum(extras.values()) == 56)
    audit.check('calls.final_typed_ledger', public_value(r.get('fixed.complete_phase_ledgers')) == calls)
    audit.save('NAMED_CALLS_AND_ACKS.json', {'named':201,'request_return_captures':402,
        'extra_snapshots':dict(extras),'logical_captures':458,'rows':summaries,
        'total_recorded_work':total_work,'counter_scope':'named/residual work, not every CPU instruction'})
    return calls


def saved_owner_words(r, science, result, audit):
    data = science.json('frozen_source/DATA_BINDINGS.json')
    original = science.json('frozen_source/vendor_direct/CHECKPOINT_METADATA.json')
    base_paths = {'stem_w':('input_weights','stem_w'), 'stem_b':('input_weights','stem_b'),
        'fusion_w':('input_weights','fusion_w'), 'fusion_b':('input_weights','fusion_b')}
    for m in range(4):
        base_paths['head_w'+str(m)] = ('head_owner','weights',m)
        base_paths['head_b'+str(m)] = ('head_owner','biases',m)
    for k in ('body','adapter','driver_raw','actor_w','actor_b','actor_mass'):
        base_paths[k] = (k,)
    for k in ('gain','bias','mix'):
        base_paths['initial_'+k] = ('initial_weights',k)
    for k in ('potentials','mix'):
        base_paths['readout_'+k] = ('readout_weights',k)
    frozen = r.get('fixed.original_full_old23_kernel_nontext_words')
    rows = []
    with r.open('fixed.complete_original_public_and_old23_kernel_return') as n:
        audit.check('owner.base_kernel_identity', n.get('base','identity') == result['base_identity']
                    == original['original_base_identity'] == frozen['base_identity']
                    and n.get('kernel','source_id') == result['kernel_identity']
                    == original['kernel_identity'] == frozen['kernel_identity'])
        total_words = 0
        for name, path in base_paths.items():
            a = n.get('base', *path)
            p = array_pin(a)
            expected = original['arrays']['base__'+name]
            audit.check('owner.base23:' + name, p['dtype'] == expected['dtype'] and p['shape'] == expected['shape']
                        and {k:p[k] for k in ('bytes','sha256')} == expected['raw_words']
                        and a.tobytes(order='C') == frozen['base'][name])
            total_words += a.size
            rows.append({'scope':'base','name':name,**p})
        audit.check('owner.base23_words', len(base_paths) == len(frozen['base']) == 23 and total_words == 829287)
        for name in ('weight','bias'):
            a = n.get('kernel',name);p=array_pin(a);expected=original['arrays']['kernel__'+name]
            audit.check('owner.kernel:' + name, p['shape'] == expected['shape'] and p['dtype'] == expected['dtype']
                        and {k:p[k] for k in ('bytes','sha256')} == expected['raw_words']
                        and a.tobytes(order='C') == frozen['kernel_'+name])
            rows.append({'scope':'kernel','name':name,**p})
    blocks = {'T_weight':('text_owner','weight'), 'T_bias':('text_owner','bias'),
              'modal_drive':('drive_raw',)}
    for i, mode in enumerate(('I','A','V')):
        blocks[mode+'_weight']=('weights',i)
        blocks[mode+'_bias']=('biases',i)
    with r.open('fixed.complete_owner_replacement') as n:
        audit.check('owner.old_new_ids', n.get('old_owner','identity') == result['original_actuator_identity']
            and n.get('old_control','identity') == result['original_critic_identity']
            and n.get('new_owner','identity') == result['new_actuator_identity']
            and n.get('new_control','identity') == result['new_critic_identity']
            and n.get('old_owner','source_manifest_sha256') == n.get('new_owner','source_manifest_sha256') == frozen['owner_source']
            and word(n.get('old_owner','beta')) == word(n.get('new_owner','beta')) == word(float.fromhex(frozen['beta_word'])))
        for name, path in blocks.items():
            old,new = n.get('old_owner',*path),n.get('new_owner',*path)
            oldpin,newpin = array_pin(old),array_pin(new)
            audit.check('owner.old11:' + name, oldpin == data['original_after_metadata']['blocks'][name])
            if name.startswith('T_'):
                raw = science.read('frozen_source/' + data['files'][name]['file'])
                audit.check('owner.new_T:' + name, new.tobytes(order='C') == raw
                            and pin(raw) == result['candidate_parameters'][name])
            else:
                audit.check('owner.nontext_words:' + name, old.tobytes(order='C') == new.tobytes(order='C')
                            == frozen['nontext'][name])
            rows.append({'scope':'actuator','name':name,'old':oldpin,'new':newpin})
        for key in ('weight','bias'):
            old,new=n.get('old_control',key),n.get('new_control',key)
            audit.check('owner.critic_words:' + key, array_pin(old) == data['original_after_metadata']['blocks']['critic_'+key]
                        and old.tobytes(order='C') == new.tobytes(order='C') == frozen['nontext']['critic_'+key])
            rows.append({'scope':'critic','name':key,'old':array_pin(old),'new':array_pin(new)})
        audit.check('owner.replacement_scope', n.get('new_text_words') == 6392
            and n.get('all_nontext_raw_words_unchanged') is True
            and n.get('critic_identity_rebound_but_parameter_words_unchanged') is True
            and n.get('critic_forward_calls') == n.get('new_parameter_training_or_analytic_design_calls') == 0
            and n.get('actual_owner_constructors_old_plus_new') == 6)
    audit.save('SAVED_OWNER_WORD_BINDINGS.json', {'base_words':829287,'new_T_words':6392,
        'rows':rows,'old_external_197MB_archive_not_reread_by_this_reader':True,
        'original_provenance_from_pinned_saved_inputs_and_original_admission':True,
        'new_owner_constructors_called':0})


def generation_and_reference(r, science, result, audit):
    proof = science.json('GENERATION_FULL_READBACK.json')
    closed = result['generation_close']
    seal_seq = r.ack(closed['receipt'], 'fixed.complete_cohort_generation_seal')
    graph_seq = r.sequence('fixed.complete_generation_graph')
    seal = r.get(seal_seq)
    audit.check('generation.seal_exact', public_value(seal) == closed['value']
        and digest(seal) == closed['identity'] == proof['generation_identity']
        and seal['bundles'] == 2 and seal['payloads'] == 8 and seal['mask'] == 15
        and seal['new_private_target_source_reads'] == 0 and seal['already_exposed_development'] is True)
    audit.check('generation.readback_original_pin', {k:closed['readback'][k] for k in ('bytes','sha256')}
                == science.members['GENERATION_FULL_READBACK.json'])
    audit.check('generation.closed_graph_ACK', r.ack(seal['complete_graph_receipt'], 'fixed.complete_generation_graph') == graph_seq < seal_seq)
    audit.check('generation.full_prefix_before_exports', proof['passed'] is True and proof['bundles'] == 2
        and proof['payloads'] == 8 and proof['mask'] == 15
        and proof['target_export_body_reads_before_this_seal'] == 0
        and proof['typed_prefix'] == {'through_sequence':seal_seq,'all_prior_graphs_fully_validated':True,
                                      'graphs':seal_seq,'new_scientific_calls':0}
        and proof['full_graph_comparison']['typed'] == r.reports[graph_seq-1]['typed'])
    comparison = science.json('REFERENCE_WORDS_AND_OLD_PAYLOADS.json')
    typed_comp = r.get('fixed.compare_752_logits_and_original_payloads:return')
    projected = dict(typed_comp)
    projected['row_checks'] = [dict(x,actual_features=x['actual_features'].hex(),
        actual_original_selected_head=x['actual_original_selected_head'].hex()) for x in typed_comp['row_checks']]
    audit.check('reference.original_comparison_json', public_value(projected) == comparison)
    data = science.json('frozen_source/DATA_BINDINGS.json')
    meta = science.json('frozen_source/data/reference_result.json')
    old_payload = science.json('frozen_source/data/payload_comparisons.json')
    oldmap = {(v['row'],v['mode']):v for v in old_payload['pairs'] if v['key'] == ['static',15]}
    expected_slots = {(v['slot'],v['row']):v for v in meta['rows']}
    declared_words = {(v['row'],v['slot'],v['class_ascii']):v for v in comparison['all_752_logit_words']}
    audit.check('reference.complete_752_keys', len(comparison['all_752_logit_words']) == len(declared_words) == 752
        and set(declared_words) == {(i,s,c) for i in range(2) for s in range(4) for c in range(33,127)})
    payloads, words, tape_pins, visible_counts = [],[],[],[]
    with r.open(graph_seq) as n:
        audit.check('generation.two_rows', n.node('rows')['kind'] == 'tuple' and len(n.node('rows')['items']) == 2)
        for i in range(2):
            row=('rows',i)
            metadata=n.get(*row,'metadata')
            audit.check('generation.row_seal:%d'%i, public_value(metadata)==closed['value']['rows'][i]['metadata']
                and n.get(*row,'identity')==closed['value']['rows'][i]['row_identity']
                and metadata['row']==i and metadata['mask']==15 and metadata['target_source_reads']==0
                and metadata['packet_identity']==n.get(*row,'packet','identity')
                and metadata['base_identity']==result['base_identity']
                and metadata['actuator_identity']==result['new_actuator_identity']
                and n.get(*row,'frames',KEY,'kind')=='static_subset'
                and n.get(*row,'frames',KEY,'action')==15
                and metadata['frame_identity']==n.get(*row,'frames',KEY,'identity')
                and metadata['output_identity']==n.get(*row,'frames',KEY,'output','identity'))
            ct=n.get(*row,'root','composed_tape','identity')
            audit.check('generation.common_root:%d'%i,
                n.same_reference(row+('common_static','root'),row+('root',))
                and n.get(*row,'frames',KEY,'composed_tape','identity')==ct
                and n.get(*row,'frames',KEY,'output','history')==tuple((m,0,ct) for m in range(4))
                and n.get(*row,'common_static','frame','output','identity')==metadata['output_identity'])
            for mode in range(4):
                step=row+('common_static','steps',mode)
                audit.check('generation.selected_common_step:%d:%d'%(i,mode),
                    n.get(*step,'kind')=='direct' and n.get(*step,'action')==mode+1
                    and n.get(*step,'composed_tape','identity')==ct
                    and n.get(*step,'output','rows',mode).tobytes()==n.get(*row,'frames',KEY,'output','rows',mode).tobytes())
            row_receipt=n.get(*row,'seal_receipt')
            audit.check('generation.row_before_cohort:%d'%i, r.ack(row_receipt,'fixed.complete_row_generation_seal') < graph_seq)
            audit.check('generation.row_seal_value:%d'%i, public_value(r.get(row_receipt['sequence']))==public_value(metadata))
            for m in range(4):
                raw=n.get(*row,'emitted',KEY,'emitted','payloads',m)
                p=metadata['payloads'][m]
                audit.check('payload.original:%d:%d'%(i,m), type(raw)is bytes and p['row']==i and p['mode']==m
                    and p['key']==KEY and p['file']=='payloads/row%d_mode%d.bin'%(i,m)
                    and pin(raw)=={k:p[k] for k in ('bytes','sha256')}
                    and science.read(p['file'],65536)==raw)
                payloads.append(public_value(p))
                cmp=next(x for x in comparison['payload_comparisons'] if x['row']==i and x['mode']==m)
                old=oldmap[i,m];previous={'bytes':old['after_bytes'],'sha256':old['after_sha256']}
                audit.check('payload.old_after:%d:%d'%(i,m), cmp['actual']==pin(raw) and cmp['original_after']==previous
                    and cmp['required_unchanged']==(m!=0) and cmp['same_raw_bytes_by_full_SHA']==(pin(raw)==previous)
                    and (m==0 or pin(raw)==previous))
            vcount=0
            for m in range(4):
                memory=row+('packet','memories',m)
                audit.check('generation.memory_class:%d:%d'%(i,m), n.node(*memory)['class']=='memory_codec.Memory'
                    and n.get(*memory,'mode')==m and n.node(*memory,'values')['kind']=='tuple'
                    and n.node(*memory,'missing')['kind']=='tuple')
                vcount += len(n.node(*memory,'values')['items'])-len(n.node(*memory,'missing')['items'])
            visible_counts.append(vcount)
            tape=row+('common_static','steps',0,'actuator_tape','text_tape')
            audit.check('reference.BlockTape:%d'%i,n.node(*tape)['class']=='text_block.BlockTape')
            positions=n.get(*tape,'selected_positions');features=n.get(*tape,'features')
            original=n.get(*tape,'original_text');output=n.get(*tape,'text_output')
            predicted=n.get(*tape,'predicted_ascii')
            old=science.json('frozen_source/data/raw_after_%d.json'%i)
            selected=b''.join(original[p,33:127].tobytes(order='C') for p in positions)
            audit.check('reference.original_row_inputs:%d'%i, list(positions)==old['selected_positions']
                and old['actuator_identity']==result['original_actuator_identity']
                and features.tobytes(order='C').hex()==old['features_words']
                and selected.hex()==old['original_selected_words']
                and struct.pack('<d',n.get(*tape,'owner','beta')).hex()==old['beta_word']
                and all(n.get(*tape,k)==old[k] for k in ('packet_identity','composed_identity','state_identity'))
                and comparison['row_checks'][i]['actual_features']==features.tobytes(order='C').hex()
                and comparison['row_checks'][i]['actual_original_selected_head']==selected.hex()
                and all(comparison['row_checks'][i]['conditions'].values()))
            for slot, offset in enumerate(positions):
                ref=science.json('frozen_source/data/ref_%d_%d.json'%(slot,i))
                expected=expected_slots[slot,i]
                audit.check('reference.original_slot:%d:%d'%(i,slot), len(ref['output'])==94
                    and predicted[slot]==ref['predicted_ascii']==expected['reference_prediction']==expected['target']==old['labels'][slot]
                    and expected['position']==offset)
                actual=output[offset,33:127].tobytes(order='C')
                reference=b''.join(struct.pack('<d',v) for v in ref['output'])
                for c in range(94):
                    rowword={'row':i,'slot':slot,'class_ascii':33+c,'actual_f64le':actual[c*8:c*8+8].hex(),
                        'reference_f64le':reference[c*8:c*8+8].hex(),'equal':actual[c*8:c*8+8]==reference[c*8:c*8+8]}
                    audit.check('reference.word:%d:%d:%d'%(i,slot,c), rowword==declared_words[i,slot,33+c] and rowword['equal'])
                    words.append(rowword)
            tape_pins.append({'row':i,'capture_sequence':graph_seq,'class':'text_block.BlockTape',
                'features':array_pin(features),'original_text':array_pin(original),'text_output':array_pin(output),
                'selected_positions':list(positions),'saved_predicted_ascii':list(predicted)})
    audit.check('payload.full8_list', payloads==proof['payload_checks'] and len(payloads)==8)
    audit.save('PAYLOADS_AND_WORD_REFERENCE.json', {'payloads':payloads,'logit_words':words,'tape_arrays':tape_pins,
        'visible_counts':visible_counts,'logit_word_comparisons':len(words),'IAV_byte_identities':6,
        'new_codec_argmax_or_affine_evaluations':0,'old_IAV_reference_is_full_saved_SHA_not_new_codec_execution':True})
    return visible_counts, seal_seq


def exports_and_fee_relations(r, science, result, visible_counts, seal_seq, audit):
    deps=science.json('frozen_source/vendor_direct/DEPENDENCIES.json')
    names=('joint_target_export','joint_terminal_export','joint_readback_result')
    audit.check('exports.after_complete_seal', r.sequence('fixed.exports.original8payload_admission') > seal_seq
        and r.sequence('Direct.export.request') > r.sequence('fixed.exports.original8payload_admission'))
    seal_proof = {'schema':'ndu.direct-text.fixed-static15.payload-readback.v1','passed':True,
        'generation_identity':result['generation_close']['identity'],'bundles':2,'payloads':8,'mask':15,
        'record':result['generation_close']['readback'],'old128payload_gate_not_invoked_or_relaxed':True}
    audit.check('exports.seal_proof',public_value(r.get('fixed.exports.original8payload_admission'))==seal_proof)
    private_values={}
    metadata=[]
    for i,name in enumerate(names):
        request=r.get('Direct.export.request',ordinal=i)
        raw_return=r.get('Direct.export.raw_return',ordinal=i)
        returned=r.get('fixed.exposed_export.read:return',ordinal=i)
        parsed=r.get('fixed.exposed_export.parse:return',ordinal=i)
        projected=r.get('Direct.export.parsed_return',ordinal=i)
        audit.check('exports.pin:'+name, request=={'name':name,'pin':deps[name],'byte_cap':2<<20}
            and raw_return['name']==name and raw_return['pin']==deps[name]
            and raw_return['bytes']==returned and pin(returned)=={k:deps[name][k] for k in ('bytes','sha256')})
        # Only already-retained export bytes, never open their original target paths.
        value=parse(returned)
        audit.check('exports.raw_parsed:'+name, public_value(parsed)==value
            and projected['name']==name and public_value(projected['value'])==value)
        private_values[name]=value
        metadata.append({'name':name,'pin':deps[name],
            'request_capture':r.sequence('Direct.export.request',i),
            'raw_capture':r.sequence('Direct.export.raw_return',i),
            'parsed_capture':r.sequence('Direct.export.parsed_return',i)})
    target=private_values['joint_target_export'];terminal=private_values['joint_terminal_export']
    reader=private_values['joint_readback_result']
    audit.check('exports.inherited_reader_pins',reader['passed'] is True
        and reader['exports']['EXPOSED_TARGET_RETURN.json']=={k:deps[names[0]][k] for k in ('bytes','sha256')}
        and reader['exports']['FIXED_TERMINAL_DEFINITION.json']=={k:deps[names[1]][k] for k in ('bytes','sha256')})
    saved_target=r.get('Direct.cache.complete_return')
    audit.check('exports.same_exposed_cohort',target['binding']['stage']=='training'
        and target['binding']['cohort_identity']==result['generation_close']['value']['cohort_identity']
        and target['binding']['observation_identities']==[v['metadata']['packet_identity'] for v in result['generation_close']['value']['rows']]
        and target['binding_identity']==result['target_cache']['binding_identity']
        and digest(target['binding'])==target['binding_identity']
        and target['value']['target_law_identity']==result['target_cache']['target_law_identity']
        and result['generation_close']['identity'] not in target['two_closed_joint_generation_seals'])
    audit.check('exports.admission_metadata',public_value(r.get('fixed.exports.complete_admission','evidence'))
        ==science.json('EXPOSED_EXPORT_ADMISSION.json'))
    audit.check('exports.cache_complete_words',public_value(saved_target)==target['value']
        and digest(saved_target)==target['target_return_digest']==result['target_cache']['target_return_digest'])
    audit.check('exports.original_terminal_words',science.json('TERMINAL_DEFINITION.json')==terminal['definition']
        and digest(terminal['definition'])==terminal['terminal_definition_identity']==result['terminal_definition_identity'])
    cache_request=r.get('Direct.cache.reuse_request')
    audit.check('exports.cache_once_after_seal',cache_request['ordinal']==1
        and cache_request['caller_must_use_new_fixed_static15_verify_closed_8'] is True
        and public_value(cache_request['request'])==result['target_cache']['attempts'][0]
        and cache_request['request']['generation_identity']==result['generation_close']['identity']
        and r.ack(cache_request['request']['generation_receipt'])==seal_seq
        and r.sequence('Direct.cache.reuse_request')>max(x['parsed_capture'] for x in metadata)
        and result['target_cache']['cache_reuses']==1 and result['target_cache']['failed'] is False
        and result['target_cache']['new_private_target_source_reads']==0
        and result['target_cache']['historically_exposed_development'] is True
        and result['target_cache']['prospective_or_unseen'] is False)
    # Public projection deliberately omits retained decoded target arrays and definition body.
    audit.save('EXPORT_ORDER_AND_LAW_BINDING.json',{'exports':metadata,'cohort_seal_sequence':seal_seq,
        'target_return_digest':result['target_cache']['target_return_digest'],
        'terminal_definition_identity':result['terminal_definition_identity'],
        'cache_request_sequence':r.sequence('Direct.cache.reuse_request'),
        'same_historical_law':True,'new_target_source_reads':0,'saved_exports_reused':3,
        'private_raw_and_parsed_bodies_not_exported':True})
    private_values.clear();del target,terminal,reader,saved_target
    fee_snapshot=r.get('fixed.original_fee_policy_and_all_row_fee_words')
    audit.check('fees.actual_typed_projection', public_value(fee_snapshot['price'])==result['fee_policy']
        and public_value(fee_snapshot['fees'])==result['fees'])
    price=fee_snapshot['price'];value=price['value']
    old_fee_source=science.read('frozen_source/vendor_parent/bindings/ORIGINAL_T_FEE_CONTRACT.txt')
    audit.check('fees.policy_hash',digest(value)==price['identity']
        and value['old_fee_source_sha256']==pin(old_fee_source)['sha256']
        and value['hardware_time_calibrated'] is False
        and value['price_nominal']=='1/2000' and value['new_whole_modal_units']==(1,1,1,1))
    priceword=float.fromhex(value['price_actual_hex'])
    audit.check('fees.original_price_word',word(priceword)==word(float(F(1,2000))))
    emit=F(value['emit_actual_fraction']);refine=F(value['refine_actual_fraction'])
    extra=F.from_float(struct.unpack('>d',bytes.fromhex(value['extra_root_F64_word']))[0])
    audit.check('fees.actual_saved_fee_words',emit==price['emit'] and refine==price['refine']
        and extra==price['extra']==F(value['extra_root_exact']))
    rows=[]
    for i,fee in enumerate(fee_snapshot['fees']):
        common=F(value['setup'])+visible_counts[i]*F(value['copy_price'])+extra
        expected=tuple(6*F(1,2000)+emit+common+mask.bit_count()*F(1,2000) for mask in range(16))
        audit.check('fees.static_menu:%d'%i,fee['static_total']==expected and len(expected)==16)
        audit.check('fees.nonstatic_fields:%d'%i,fee['terminal']==(emit+F(1,2000),)*4
            and fee['current']==(refine,)*4 and fee['dynamic_root']==11*F(1,2000)+common
            and fee['critic']==F(1,2000) and fee['resource_policy_sha256']==price['identity']
            and fee['old_fee_record_sha256']==value['old_fee_source_sha256']
            and fee['hardware_time_calibrated'] is False)
        rows.append({'row':i,'visible_count':visible_counts[i],
            'common':public_value(common),'static15':public_value(fee['static_total'][15]),
            'complete_fee_record':public_value(fee)})
    audit.save('ACTUAL_FEE_RELATIONS.json',{'policy':public_value(price),'rows':rows,
        'Fraction_bookkeeping_on_saved_words_only':True,'no_hardware_tariff_claim':True})


def score_relations(r, science, result, audit):
    hard=r.get('fixed.complete_hard_evaluation_return_before_checks')
    smooth=r.get('fixed_smooth.complete_direct_static_forward')
    audit.check('scores.hard_projection',public_value(hard['scores'])==result['new_hard_per_row_complete_scores']
        and public_value(hard['exact_net_fractions'])==result['hard_exact_net_fractions']
        and public_value(hard['fees'])==result['fees']
        and word(hard['value'])==word(result['hard_context_value'])
        and hard['target_law_identity']==result['target_cache']['target_law_identity']
        and hard['native_recursive_calls']==0)
    ce_hard=r.get('fixed.original_hard_context_CE:return')
    ce_smooth=r.get('fixed_smooth.context_CE:return')
    audit.check('scores.hard_CE_return_words',word(ce_hard[0])==word(hard['value'])
        and ce_hard[1].tobytes()==hard['context_posterior'].tobytes())
    audit.check('scores.smooth_full_tape_summary', same_saved(smooth,r.get('fixed.complete_original_smooth_forward_return','returned'))
        and same_saved(smooth,r.get('fixed.complete_pipeline_return_before_final_checks','smooth','returned')))
    audit.check('scores.hard_full_pipeline',same_saved(hard,r.get('fixed.complete_pipeline_return_before_final_checks','hard')))
    audit.check('scores.smooth_CE_return_words',word(ce_smooth[0])==word(smooth['value'])==word(result['smooth_context_value'])
        and ce_smooth[1].tobytes()==smooth['context_posterior'].tobytes()
        and smooth['static_mask']==15 and smooth['critic_or_paid_fees'] is False
        and smooth['new_native_calls']==0 and smooth['terminal_definition_identity']==result['terminal_definition_identity'])
    rows=[]
    for i in range(2):
        score=hard['scores'][i];fee=fraction(result['fees'][i]['static_total'][15])
        per=score['per_modality'];joint=score['joint']
        audit.check('scores.saved_joint_relation:%d'%i,len(per)==4 and all(type(v)is F for v in per)
            and joint==sum(per,F())/8+min(per)/2)
        audit.check('scores.hard_net:%d'%i,hard['exact_net_fractions'][i]==joint-fee
            and word(hard['context_inputs'][i])==word(float(joint-fee)))
        call_hard=r.get('fixed.original_hard_reward:return',ordinal=i)
        audit.check('scores.hard_call_return:%d'%i,public_value(call_hard)==public_value(score))
        terminal=r.get('fixed_smooth.row%d.terminal:return'%i)
        audit.check('scores.smooth_provider_full_links:%d'%i,
            same_saved(terminal,r.get('fixed.complete_original_smooth_forward_return','terminals',i))
            and same_saved(terminal,r.get('fixed.complete_pipeline_return_before_final_checks','smooth','terminals',i)))
        audit.check('scores.smooth_saved_provider:%d'%i,terminal['kind']=='declared_smooth_terminal'
            and terminal['hard_gradient'] is False and type(terminal['value'])is F
            and public_value(terminal['value'])==result['new_original_smooth_terminal_row_values'][i]
            and word(smooth['net_values'][i])==word(float(terminal['value']-fee))
            and terminal['output_identity']==smooth['output_identities'][i]
            and terminal['terminal_definition_identity']==result['terminal_definition_identity'])
        with r.open('fixed.complete_generation_graph') as n:
            gradients=[]
            for m in range(4):
                output=n.get('rows',i,'frames',KEY,'output','rows',m)
                gradient=terminal['output_gradient'][m]
                audit.check('scores.saved_output_gradient:%d:%d'%(i,m),gradient.dtype.str=='<f8'
                    and gradient.shape==output.shape and gradient.flags.writeable is False)
                gradients.append(array_pin(gradient))
        old=result['old_after_static15_per_row_complete_saved_scores'][i]
        audit.check('scores.old_IAV_relations:%d'%i,all(per[m]==F(old['per_modality_exact'][m]) for m in (1,2,3)))
        rows.append({'row':i,'hard_complete_saved_score':public_value(score),
            'old_static15_complete_saved_score':old,'actual_static15_fee':public_value(fee),
            'hard_exact_net':public_value(joint-fee),
            'smooth_saved_gross':public_value(terminal['value']),
            'smooth_exact_subtraction_before_F64_context':public_value(terminal['value']-fee),
            'hard_context_input_f64le':word(hard['context_inputs'][i]),
            'smooth_context_input_f64le':word(smooth['net_values'][i]),
            'saved_output_gradient_arrays':gradients})
    for name,args_name,values in [('fixed.original_hard_context_CE:request','args',hard['context_inputs']),
                                  ('fixed_smooth.context_CE:request','args',smooth['net_values'])]:
        audit.check('scores.context_input_pair:'+name,r.get(name,args_name,0).tobytes()==values.tobytes())
    with r.open('fixed.complete_pipeline_return_before_final_checks') as n:
        pre=n.get('report');expected=dict(result)
        for key in ('actual_named_calls','phase_counts','actual_logical_captures','complete_retention_close'):
            expected.pop(key)
        expected['execution_passed']=False
        audit.check('result.original_pre_final_snapshot',public_value(pre)==expected)
        audit.check('result.saved_hard_link',word(n.get('hard','value'))==word(result['hard_context_value']))
        for i in range(2):
            for mode in range(4):
                saved_payload=n.get('rows',i,'emitted',KEY,'emitted','payloads',mode)
                audit.check('result.final_payload_unchanged:%d:%d'%(i,mode),
                    saved_payload==science.read('payloads/row%d_mode%d.bin'%(i,mode),65536))
        audit.check('result.saved_smooth_link',word(n.get('smooth','returned','value'))==word(result['smooth_context_value']))
    audit.save('SAVED_HARD_SMOOTH_AND_FEES.json',{'rows':rows,
        'hard_context':{'saved':result['hard_context_value'],'f64le':word(result['hard_context_value']),
                        'old_saved':result['old_after_hard_context_value'],
                        'exact_word_difference':public_value(F.from_float(result['hard_context_value'])-F.from_float(result['old_after_hard_context_value']))},
        'smooth_context':{'saved':result['smooth_context_value'],'f64le':word(result['smooth_context_value']),
                        'old_saved':result['old_after_smooth_context_value'],
                        'exact_word_difference':public_value(F.from_float(result['smooth_context_value'])-F.from_float(result['old_after_smooth_context_value']))},
        'context_posterior_arrays':{'hard':array_pin(hard['context_posterior']),'smooth':array_pin(smooth['context_posterior'])},
        'no_exp_log_codec_objective_or_derivative_replay':True,
        'scope':'two historically exposed development rows; not N7/holdout or an IEEE error theorem'})
