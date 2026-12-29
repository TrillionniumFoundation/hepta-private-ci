"""Independent saved-word joins from actual hard returns to the strict input.

This does not call the original mapper, evaluator, native process or codec.
Metadata-only old ACK references remain distinct from copied graph bodies.
"""
from fractions import Fraction
import struct
from saved_words import WordArray
from sr_words import need, original_scalar, word_ratio
from sr_io import encoded, pin, parse
import sr_contract as C

COLUMNS=('J','H_T','H_I','H_A','H_V')
KEYS=(('stop',),)+tuple(('paid',m,s) for m in range(4) for s in (-1,1))


def project(v):
    if type(v) is float or type(v) is Fraction:return original_scalar(v)
    if type(v) is bytes:return {'bytes_hex':v.hex()}
    if type(v) in (tuple,list):return [project(x) for x in v]
    if type(v) is dict:
        need(all(type(k) is str for k in v),'String-key recorded metadata')
        return {k:project(x) for k,x in v.items()}
    need(v is None or type(v) in (str,int,bool),'Only saved scalar/container metadata')
    return v


def same(a,b):
    return encoded(project(a))==encoded(project(b))


def words(array,n):
    need(type(array) is WordArray and array.dtype=='<f8' and array.shape==(n,)
         and array.order=='C','Complete original immutable F64 vector')
    out=[array.raw[i:i+8].hex() for i in range(0,len(array.raw),8)]
    for w in out:word_ratio(w)
    return out


def be_word(value):
    need(type(value) is str and len(value)==16 and value==bytes.fromhex(value).hex(),
         'Canonical original native BE word')
    out=bytes.fromhex(value)[::-1].hex();word_ratio(out);return out


def cell(v,n,normalized):
    need(v['normalized'] is normalized and original_scalar(v['eta'])=={'f64_le':'0000000000001040'},
         'Original raw/normalized eta4 cell')
    return {'normalized':normalized,
      **{k:original_scalar(v[k])['f64_le'] for k in ('value','raw_value','zero_value')},
      **{k:words(v[k],n) for k in ('values','log_words','posterior','prior')}}


def row_mapping(source,mapping,row,index,objective,graph,seal,forwards,check):
    rmap=mapping['rows'][index]
    need(len(rmap['event_sources'])==4 and len(rmap['action_diagnostics'])==5,
         'Complete four-event/five-column source mapping')
    original=source.value(rmap['row_entry']);policy=source.value(rmap['policy_entry'])
    fee=source.value(rmap['fee_entry']);locals_=[f['rows'][index] for f in forwards]
    check('mapping.row%d.policy_state_fee_owner'%index,
      rmap['row_entry']['phase']==rmap['policy_entry']['phase']==rmap['fee_entry']['phase']=='fresh_f_row'+str(index)
      and original['identity']==row['row_id']==objective['row_identities'][index]
      and original['packet_identity']==row['packet_id']
      and policy['identity']==original['policy_identity'] and policy['allowed']==(True,)*5
      and original_scalar(policy['inverse_temperature'])=={'f64_le':'0000000000001040'}
      and policy['routing_floor']==0 and words(policy['log_policy'],5)==row['policy_log_f64_le']
      and fee['original']['fee_identity']==original['fee_identity']
      and all(x['row_identity']==row['row_id'] for x in locals_))
    f=fee['original']['fees']
    expected_fees={'source_sha256':rmap['fee_entry']['sha256'],'stop':original_scalar(f['static_total'][15]),
      'terminal':[original_scalar(x) for x in f['terminal']], 'current':[original_scalar(x) for x in f['current']],
      'dynamic_root':original_scalar(f['dynamic_root']),'critic':original_scalar(f['critic'])}
    check('mapping.row%d.fee_exact_Fractions_and_locations'%index,
      type(f['static_total']) is tuple and len(f['static_total'])==16 and row['fees']==expected_fees
      and same(locals_[0]['fees'],f))
    nodes=original['node_returns']
    check('mapping.row%d.complete_nine_nodes'%index,tuple(k for k,_,_ in nodes)==KEYS
          and len(rmap['terminal_sources'])==9)
    for j,(key,node,tmap) in enumerate(zip(KEYS,row['terminals'],rmap['terminal_sources'])):
        t=source.value(tmap['terminal']);h=source.value(tmap['hard']);join=source.value(tmap['provider_join'])
        emitted=seal['value']['entries'][9*index+j];values=h['hard_return']
        exact=(values['joint'],*values['per_modality'])
        check('mapping.row%d.terminal%d.hard_atom_and_release_join'%(index,j),
          node['source_sha256']==tmap['terminal']['sha256']
          and tmap['terminal']['label']=='gc.terminal.'+str(index)+'.'+repr(key)+'.return'
          and h['row']==join['row']==emitted['row']==index and h['key']==join['key']==emitted['key']==key
          and t['node_identity']==h['node_identity']==join['node_identity']==emitted['node_identity']==nodes[j][1]
          and tmap['node_identity']==nodes[j][1]
          and h['output_identity']==join['output_identity']==emitted['output_identity']==tmap['output_identity']
          and values['quality_is_exact_rational'] is True and values['soft_gradient_claimed'] is False
          and len(exact)==5 and all(type(x) is Fraction for x in exact)
          and node['values']==[original_scalar(x) for x in exact] and t['values']==exact
          and t['kinds']==('retained_hard_constant',)*5 and t['derivatives']==(None,)*5
          and t['hard_gradient'] is False and t['definitions']==graph['definitions']
          and t['provider_source_sha256']==graph['provider_source_sha256']
          and source.ack_entry(join['hard_receipt'],'gh.bound_hard_return')==tmap['hard']
          and source.ack_entry(h['bundle_receipt'],'gh.complete_bundle')==tmap['bundle_ACK_entry']
          and same(h['bundle_receipt'],emitted['receipt'])
          and same(h['generation_receipt'],objective['generation_receipt'])
          and same(h['target_release_receipt'],objective['target_release_receipt'])
          and h['generation_identity']==objective['generation_identity']
          and h['target_law_identity']==objective['target_law_identity']
          and project(emitted['payload_pins'])==tmap['payload_pins'] and len(tmap['payload_pins'])==4
          and tmap['bundle_ACK_entry']['sequence']<mapping['generation_seal']['sequence']
              <mapping['target_release_ACK_entry']['sequence']<tmap['hard']['sequence']
              <tmap['provider_join']['sequence']<tmap['terminal']['sequence'])
    for c,local in enumerate(locals_):
        d=cell(local['action'],5,c!=0)
        check('mapping.row%d.column%d.policy_diagnostic'%(index,c),d==rmap['action_diagnostics'][c]
              and d['log_words']==row['policy_log_f64_le'])
    for m,(e,emap) in enumerate(zip(row['events'],rmap['event_sources'])):
        req=source.value(emap['gc_request']);native=source.value(emap['native_request'])
        ret=source.value(emap['native_return']);logs=words(source.value(emap['event_log_return']),2)
        cond=native['conditioning'];step=ret['step'];rho,kappa,amplitude=native['coefficients']
        expected={'mode':m,'source_sha256':emap['native_request']['sha256'],
          'raw_weight_f64_le':[be_word(x) for x in cond['raw_weight_words']],
          'increment_f64_le':[be_word(x) for x in cond['increment_words']],
          'quality_log_f64_le':logs,
          **{k+'_f64_le':original_scalar(v)['f64_le'] for k,v in [('rho',rho),('kappa',kappa),('amplitude',amplitude)]}}
        check('mapping.row%d.event%d.complete_original_words'%(index,m),e==expected
          and emap['gc_request']['label']=='gc.native.'+str(m)+'.request'
          and emap['native_request']['label']==emap['native_return']['label']=='gc.native_callback'
          and emap['event_log_return']['label']=='gc.event_log_words.'+str(index)+'.'+str(m)+'.return'
          and (native['operation'],native['phase'])==('native_c0_scalar','request')
          and (ret['operation'],ret['phase'])==('native_c0_scalar','returned')
          and req['actual_row']==cond['tree_identity']==row['row_id']
          and cond['node_identity']==nodes[0][1] and cond['row']==0 and cond['path']==()
          and cond['action']==m+1 and cond['input_identity']
          and req['child_node_identities']==tuple(nodes[1+2*m+s][1] for s in (0,1))
          and [original_scalar(x) for x in req['child_terminal_values']]==[row['terminals'][1+2*m+s]['values'][0] for s in (0,1)]
          and original_scalar(req['terminal_fee'])==row['fees']['terminal'][m]
          and original_scalar(req['current_fee'])==row['fees']['current'][m]
          and req['state_words_identity']==row['state_sha256']
          and len(cond['full_state_words'])==400
          and [be_word(x) for x in cond['full_state_words']]==rmap['state_word_f64_le']
          and same(req['conditioning'],{k:cond[k] for k in req['conditioning']})
          and same(native['coefficients'],step['coefficients'])
          and step['conditioning_digest']==native['conditioning_digest']==emap['conditioning_digest']
          and project(step)==emap['original_native_step']
          and list(cond['child_words'])==emap['original_native_child_words']
          and [be_word(x) for x in cond['child_words']]==[original_scalar(x)['f64_le'] for x in req['children']]
          and cond['current_fee_word']==emap['current_fee_F64']
          and be_word(cond['current_fee_word'])==original_scalar(ret['outside_fee'])['f64_le']
          and list(cond['feature_words'])==emap['preference_feature_words']
          and emap['gc_request']['sequence']<emap['native_request']['sequence']<emap['native_return']['sequence'])
        for local in locals_[1:]:
            event=local['events'][m]
            need(cell(event['cell'],2,True)['log_words']==logs
              and original_scalar(event['probability_plus'])['f64_le']==e['raw_weight_f64_le'][1],
              'Each H uses original event-log words; they are not synthesized from q/p')


def audit_mapping(archive,source,data,check):
    mapping=archive.value('generated/LITERAL_SOURCE_MAP.json',no_float=True)
    check('mapping.original156_not_new_evaluation',mapping['selected_entries']==[r['entry'] for r in source.originals]
      and len(mapping['rows'])==2
      and mapping['producer_archive']=={k:source.readback['archive_scope']['archive'][k]
                                      for k in ('bytes','sha256','member_count')}
      and mapping['actual_source_math_recomputed_here'] is False
      and mapping['target_body_materialized_here'] is False
      and mapping['a_was_not_captured_as_a_separate_producer_word'] is True
      and mapping['native_child_words_are_original_diagnostics_not_exact_Fraction_subtraction'] is True
      and mapping['coefficient_a']=='rn64_one_plus_rho'
      and mapping['producer_manifest_sha256']==C.POINT_SHA and mapping['kernel_manifest_sha256']==C.KERNEL_SHA)
    old_result=parse(source.member('RESULT.json'));obj=source.value(mapping['objective_entry'])
    graph=source.value(mapping['graph_entry']);seal=source.value(mapping['generation_seal'])
    check('mapping.actual_saved_point_and_graph',old_result['passed'] is True
      and old_result['source_manifest_sha256']==C.POINT_SHA and old_result['new_model_updates']==0
      and old_result['run_identity']==source.run_identity and same(obj,old_result['objective'])
      and graph['identity']==obj['graph_identity']==data['candidate_id']
      and graph['LINEARIZE']==8 and graph['VJP']==0 and graph['same_generated_graph_for_J_and_H'] is True
      and graph['row_identities']==obj['row_identities'] and graph['definitions']==obj['definitions']
      and same(graph['values'],obj['values']))
    release=source.value(mapping['target_release_request'])
    check('mapping.seal_before_original_target_release',
      source.ack_entry(obj['generation_receipt'],'gh.complete_generation_seal')==mapping['generation_seal']
      and source.ack_entry(seal['value']['full_readback_receipt'],'gh.pre_target_full_readback')==mapping['pre_target_readback_ACK_entry']
      and source.ack_entry(obj['target_release_receipt'],'gh.target_cache.return')==mapping['target_release_ACK_entry']
      and mapping['pre_target_readback_ACK_entry']['sequence']<mapping['generation_seal']['sequence']
         <mapping['target_release_request']['sequence']<mapping['target_release_ACK_entry']['sequence']
      and seal['identity']==obj['generation_identity']==release['generation_identity']
      and same(release['generation_receipt'],obj['generation_receipt'])
      and seal['value']['bundles']==18 and seal['value']['payloads']==72 and len(seal['value']['entries'])==18
      and seal['value']['source_manifest_sha256']==C.POINT_SHA
      and seal['value']['full_typed_readback_passed'] is True and seal['value']['new_target_reads_before_seal']==0
      and old_result['target_cache']['failed'] is False and old_result['target_cache']['returns']==1
      and old_result['target_cache']['full_export_body_reads']==3
      and old_result['target_cache']['new_private_target_source_reads']==0)
    forwards=[]
    for c,name in enumerate(COLUMNS):
        col=mapping['saved_F64_columns'][name];f=source.value(col['entry']);forwards.append(f)
        check('mapping.original_context.'+name,col['entry']['label']=='gc.'+name+'.complete_scalar_forward'
          and f['name']==name and f['terminal_kind']=='retained_hard_constant'
          and f['hard_codec_derivative'] is False and cell(f['context'],2,c!=0)==col['context']
          and col['context']['log_words']==data['context_log_f64_le']==words(graph['context_logs'],2)
          and col['saved_value_f64_le']==original_scalar(f['value'])['f64_le']==original_scalar(obj['values'][c])['f64_le'])
    for i,row in enumerate(data['rows']):row_mapping(source,mapping,row,i,obj,graph,seal,forwards,check)
    utility={'source':C.POINT_SHA,'definitions':list(graph['definitions']),'kernel':C.KERNEL_SHA,'eta':4,
      'a':'rn64_one_plus_rho','J':'raw action/context log law; normalized C0 raw weight words',
      'H':'normalized event/action/context gross-quality CE; zero cash/C0'}
    fee_sha=pin(encoded([r['fees'] for r in data['rows']]))['sha256']
    family={'utility':utility,'fees':fee_sha,'cohort':old_result['public_cohort'],
      'target_law':obj['target_law_identity'],'terminal_mode':'literal5'}
    expected={'producer_manifest_sha256':C.POINT_SHA,'producer_archive_sha256':C.POINT_ARCHIVE_SHA,
      'producer_normal_sha256':pin(encoded(project(mapping['admission']['normal'])))['sha256'],
      'saved_reader_result_sha256':mapping['this_pass_selected_readback']['sha256'],
      'root_origin_admission_sha256':pin(source.member('ROOT_REVIEW.original.json'))['sha256'],
      'source_mapping_sha256':archive.pins['generated/LITERAL_SOURCE_MAP.json']['sha256'],
      'complete_endpoint_sha256':mapping['objective_entry']['sha256'],
      'utility_definition_sha256':pin(encoded(utility))['sha256'],
      'data_definition_sha256':pin(encoded({'terminal':'original hard Fraction atoms','law':'saved F64 words'}))['sha256'],
      'fee_definition_sha256':fee_sha,'cohort_sha256':old_result['public_cohort'],
      'target_release_sha256':mapping['target_release_ACK_entry']['sha256']}
    check('mapping.exact_new_problem_identity',data['binding']==expected
      and data['comparison_family_sha256']==pin(encoded(family))['sha256']
      and mapping['root_review_sha256']==expected['root_origin_admission_sha256']
      and mapping['source_before_sha256']==pin(encoded(project(parse(source.member('SOURCE_BEFORE.json')))))['sha256']
      and tuple(r['packet_id'] for r in data['rows'])==seal['value']['observation_identities'])
    return {'source_graphs':156,'terminal_atom_columns':90,'original_C0_inputs':8,
      'generation_bundles':18,'generation_payloads':72,'new_target_reads':0,
      'generation_and_target_ACKs_checked_against_original_INDEX':True,
      'unselected_generation_or_target_ACK_bodies_redecoded':False,
      'source_mapping_pin':archive.pins['generated/LITERAL_SOURCE_MAP.json']}
