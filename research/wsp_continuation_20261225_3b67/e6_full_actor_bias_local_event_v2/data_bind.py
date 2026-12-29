"""Bind immutable old-support rows to original states; no graph/PMF propagation."""
from collections import Counter
import gzip
import io
import selection_contract as c
from source_graph import actions_npy

WORLDS=tuple(f'{i:04}' for i in range(128))
NAMES={f'worlds/{w}.json.gz' for w in WORLDS}|{f'actions/{w}.e6_actions.npy' for w in WORLDS}
NAMES|={f'u4_rows/{w}.jsonl.gz' for w in WORLDS}|{f'thresholds/{w}.jsonl.gz' for w in WORLDS}
NAMES|={'CHECKPOINT.json.gz','U4.f64le','PARENT4.f64le','B2_PARENT.f64le','B2_CANDIDATE.f64le',
        'EVENT_PACKAGE_MANIFEST.json','THRESHOLD_ROWS_MANIFEST.json','THRESHOLD_RESULT.json',
        'EVENT_RESULT.json','CURVE.private.jsonl.gz','FRONTIER_RESULT.json','UPSTREAM_RECEIPT_REFERENCES.json'}
U_KEYS={'all_four_parent_words_verified','decision','fee_aliases','hidden49_source_words',
        'layout','legal','parent4','parent4_offset','parent_action','physical_id','row_number',
        'source_choices','source_npz','tick','u4','u4_offset','world'}
T_KEYS={'world','physical_id','tick','legal','legal_q','parent_action','terminal_action','terminal_word',
        'fee_aliases','canonical_u4_record','hidden_word_identity','threshold_word','threshold_word_hex',
        'components','whole_domain_rank_lock'}

def expanded(raw,cap):
    c.need(type(raw) is bytes and len(raw)<=16<<20,'COMPRESSED_INPUT_CAP')
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        out=stream.read(cap+1)
        c.need(len(out)<=cap and stream.read(1)==b'','EXPANDED_INPUT_CAP')
    return out

def lines(raw,identity,counts,tag):
    decoded=expanded(raw,8<<20)
    if identity is not None:
        c.need(c.pin(decoded)==c.check_pin(identity),'THRESHOLD_DECODED_IDENTITY')
    values=decoded.splitlines(keepends=True)
    c.need(1<=len(values)<=5461 and all(v.endswith(b'\n') and len(v)<=1<<20 for v in values),
           'COMPLETE_BOUNDED_ROW_FILE')
    rows=[c.document(v) for v in values]
    counts[tag+'_row_files_decoded']+=1
    counts[tag+'_rows_decoded']+=len(rows)
    return rows

def metadata(data,binding,raw_source,counts):
    c.need(type(data) is dict and set(data)==NAMES and len(data)==524,'EXACT_FIXED_INPUT_SCOPE')
    c.need(type(binding) is dict and set(binding)=={'schema','files','candidate_identity',
           'candidate_origin','provenance_references'}
           and binding['schema']=='hepta.e6.full-actor-bias.input-binding.v1',
           'EXACT_ACTOR_INPUT_BINDING')
    c.need(type(binding['files']) is dict and set(binding['files'])==NAMES,
           'COMPLETE_INPUT_FILE_BINDING')
    c.check_pin(binding['candidate_identity'])
    c.need(binding['candidate_identity']['bytes']==32
           and binding['candidate_origin'] in ('recorded_frontier_buffer','recorded_owned_returned_buffer'),
           'SINGLE_PRESELECTED_32_BYTE_BUFFER_ORIGIN')
    total=0
    for name,raw in sorted(data.items()):
        c.need(c.pin(raw)==c.check_pin(binding['files'][name]) and len(raw)<=16<<20,'BOUND_INPUT:'+name)
        total+=len(raw);c.need(total<=64<<20,'ALL_INPUTS_BYTE_CAP')
        counts['input_payloads_verified_before']+=1
    c.need(c.pin(data['CHECKPOINT.json.gz'])==c.CHECKPOINT_PIN
           and c.pin(data['B2_PARENT.f64le'])==c.PARENT_BIAS_PIN
           and c.pin(data['B2_CANDIDATE.f64le'])==binding['candidate_identity'],
           'ACTUAL_CHECKPOINT_PARENT_AND_CANDIDATE_INPUTS')
    cache=c.document(raw_source['reference/U4_CACHE_MANIFEST.private.json'])
    prior=c.document(raw_source['reference/U4_DATA_RESULT.json'])
    c.need(prior['passed'] is True and prior['finite_support_head_capture_verified'] is True
           and prior['source_after_complete'] is True and prior['environment_after_complete'] is True
           and prior['numeric_controls_after_complete'] is True
           and prior['all_allowlisted_inputs_after_complete'] is True,'COMPLETE_OLD_U4_QUALIFICATION')
    c.need(cache['schema']=='hepta.e6.original-four-output-prebias-cache.v1'
           and cache['rows']==1386 and cache['columns']==4 and cache['checkpoint']==c.CHECKPOINT_PIN
           and cache['all_positive_support_by_tick']==list(c.EXPECTED_TICKS)
           and c.pin(data['U4.f64le'])==cache['U4'] and c.pin(data['PARENT4.f64le'])==cache['parent4']
           and len(data['U4.f64le'])==len(data['PARENT4.f64le'])==44352,'FIXED_OLD_U4_PARENT_AXES')
    head=c.document(raw_source['reference/PARENT_HEAD_IDENTITIES.private.json'])
    c.need(head['artifact_family']=='renewal' and head['artifact_schema']=='joint-policy-v1'
           and type(head['n_grid']) is int and head['n_grid']==31
           and head['compressed_checkpoint']==c.CHECKPOINT_PIN
           and head['decoded_checkpoint']==c.DECODED_CHECKPOINT_PIN
           and head['full_Actor_methods_loaded'] is False
           and head['matrix_order']=='complete original 4x48 ndarray matmul then separate add'
           and c.canonical(head['network'])==c.canonical(cache['head_network']),
           'COMPLETE_ORIGINAL_CAPTURE_NETWORK_METADATA_CHAIN')
    origins=c.document(raw_source['reference/KNOWN_ORIGINS.private.json'])
    c.need(c.pin(data['EVENT_PACKAGE_MANIFEST.json'])=={'bytes':299372,'sha256':'43e046cbd6a87388ccddd82a3cd57790582fc6d919aed072d3b278be3403afcf'},'FROZEN_ORIGINAL_EXTRACTION_MANIFEST')
    package=c.document(data['EVENT_PACKAGE_MANIFEST.json'])
    c.need(package['schema']=='hepta.e6.saved-train-event-input-package.v1'
           and package['input_index']==origins['original_input_index']
           and c.canonical(package['original_input_files'])==c.canonical(origins['original_train_members'])
           and package['world_ids']==list(WORLDS) and package['payload_count']==384,
           'ORIGINAL_WORLD_AND_ACTION_PACKAGE')
    row_manifest=c.document(data['THRESHOLD_ROWS_MANIFEST.json'])
    threshold=c.document(data['THRESHOLD_RESULT.json'])
    event=c.document(data['EVENT_RESULT.json'])
    frontier_record=c.document(data['FRONTIER_RESULT.json'])
    refs=c.document(data['UPSTREAM_RECEIPT_REFERENCES.json'])
    c.need(c.canonical(refs)==c.canonical(binding['provenance_references'])
           and type(refs) is dict and set(refs)=={'u4_trusted_terminal','u4_archive_receipt',
               'threshold_trusted_terminal','threshold_collection_receipt',
               'event_trusted_terminal','event_collection_receipt',
               'frontier_trusted_terminal','frontier_source_and_input_receipt','candidate_origin_receipt'},
           'ROOT_REVIEWED_UPSTREAM_REFERENCE_SET')
    for identity in refs.values():c.check_pin(identity)
    c.need(row_manifest['schema']=='hepta.e6.threshold-row-results.v1'
           and threshold['row_output_manifest']==c.pin(data['THRESHOLD_ROWS_MANIFEST.json'])
           and event['summary']['source_threshold_result']==c.pin(data['THRESHOLD_RESULT.json'])
           and event['artifacts_before_result']['CURVE.private.jsonl.gz']==c.pin(data['CURVE.private.jsonl.gz']),
           'THRESHOLD_TO_COMPLETE_EVENT_RESULT_AND_CURVE_BYTES')
    c.need(row_manifest['source_bundle']==threshold['source_bundle']
           and row_manifest['data_input_archive']==threshold['data_archive']
           and set(row_manifest['files'])=={f'rows/{w}.jsonl.gz' for w in WORLDS},
           'ORIGINAL_THRESHOLD_SOURCE_INPUT_CHAIN')
    c.need(frontier_record['schema']=='hepta.e6.actual-radius-frontier.result.v1'
           and frontier_record['operation_key']=='wsp-3b67-e6-actual-radius-frontier-v1-q1'
           and frontier_record['passed'] is True and frontier_record['phase']=='completed'
           and frontier_record['source_and_inputs_after_equal'] is True
           and frontier_record['after_errors']==[]
           and c.canonical(frontier_record['source_and_inputs_before'])==
               c.canonical(frontier_record['source_and_inputs_after'])
           and frontier_record['proposal_emitted'] is True
           and frontier_record['proposal_identity']==binding['candidate_identity']
           and frontier_record['artifacts_before_result']['B2_CANDIDATE.private.f64le']==binding['candidate_identity']
           and frontier_record['curve']==c.pin(data['CURVE.private.jsonl.gz'])
           and frontier_record['event_result']==c.pin(data['EVENT_RESULT.json'])
           and frontier_record['threshold_result']==c.pin(data['THRESHOLD_RESULT.json'])
           and frontier_record['original_bias4']==c.PARENT_BIAS_PIN
           and frontier_record['adoption_authorized'] is False
           and frontier_record['production_eligible'] is False
           and frontier_record['decision'] is None,'ACTUAL_COMPLETED_FRONTIER_OUTPUT_CHAIN')
    entries=[v['identity'] for name,v in frontier_record['source_and_inputs_before'].items()
             if name.endswith('/SELECT_ACTUAL.py')]
    c.need(entries==[c.pin(raw_source['reference/FRONTIER_SELECT_ACTUAL.py'])],
           'PINNED_ACTUAL_FRONTIER_PRODUCER_SOURCE')
    admission=c.admit(data['B2_PARENT.f64le'],data['B2_CANDIDATE.f64le'],
                      binding['candidate_identity'],threshold,event,frontier_record['selection'],counts)
    return cache,origins,package,row_manifest,admission

def prepare_rows(data,raw_source,cache,origins,package,row_manifest,admission,counts):
    rows=[];ticks=Counter();state_total=0
    for world in WORLDS:
        world_name=f'worlds/{world}.json.gz';action_name=f'actions/{world}.e6_actions.npy'
        origin_name=f'phases/train/worlds/{world}.json.gz'
        c.need(c.pin(data[world_name])==origins['original_train_members'][origin_name]
               ==package['files'][world_name]['identity'],'ORIGINAL_WORLD_BYTES')
        action_record=package['files'][action_name]
        c.need(action_record['original_source']==f'phases/train/worlds/{world}.npz'
               and action_record['original_source_identity']==origins['original_train_members'][action_record['original_source']]
               and action_record['member']=='e6_actions.npy'
               and action_record['transformation']=='exact_original_npy_member_extraction'
               and c.pin(data[action_name])==action_record['identity'],'ORIGINAL_ACTION_MEMBER_BYTES')
        raw_world=expanded(data[world_name],8<<20)
        obj=c.document(raw_world)
        c.need(type(obj) is dict and type(obj['public']) is dict and type(obj['states']) is list
               and type(obj['masks']) is list and 1<=len(obj['states'])<=5461
               and len(obj['masks'])==len(obj['states']),'ORIGINAL_WORLD_STATE_AXES')
        actions=actions_npy(data[action_name],len(obj['states']))
        counts['standalone_original_action_arrays_decoded']+=1
        counts['original_worlds_decoded']+=1
        state_total+=len(obj['states'])
        u_name=f'u4_rows/{world}.jsonl.gz';t_name=f'thresholds/{world}.jsonl.gz'
        expected_u=cache['row_files'][f'rows/{world}.jsonl.gz']
        c.need(c.pin(data[u_name])==expected_u,'ORIGINAL_U4_ROW_FILE')
        tm=row_manifest['files'][f'rows/{world}.jsonl.gz']
        c.need(c.pin(data[t_name])=={k:tm[k] for k in ('bytes','sha256')},'ORIGINAL_THRESHOLD_ROW_FILE')
        ur=lines(data[u_name],None,counts,'u4')
        tr=lines(data[t_name],tm['decoded_identity'],counts,'threshold')
        c.need(type(tm['row_count']) is int and len(ur)==len(tr)==tm['row_count'],'COMPLETE_IDENTICAL_ROW_GROUP')
        previous=-1
        for u,t in zip(ur,tr):
            c.need(type(u) is dict and set(u)==U_KEYS and type(t) is dict and set(t)==T_KEYS,
                   'ORIGINAL_U4_AND_THRESHOLD_ROW_SCHEMA')
            i=u['physical_id'];n=len(rows);offset=32*n
            c.need(type(i) is int and previous<i<len(obj['states']) and type(t['physical_id']) is int
                   and t['physical_id']==i and u['world']==t['world']==world,'ORDERED_SAME_WORLD_PHYSICAL_AXIS')
            previous=i
            c.need(all(type(u[k]) is int and u[k]==v for k,v in
                       (('row_number',n),('u4_offset',offset),('parent4_offset',offset))),
                   'ORIGINAL_GLOBAL_FOUR_WORD_OFFSET')
            u_raw=data['U4.f64le'][offset:offset+32];parent=data['PARENT4.f64le'][offset:offset+32]
            c.need(c.pin(u_raw)==u['u4'] and c.pin(parent)==u['parent4']
                   and u['all_four_parent_words_verified'] is True and u['decision'] is None,
                   'ORIGINAL_CAPTURE_ROW_BYTES')
            c.words(u_raw,4);c.words(parent,4)
            c.need(t['canonical_u4_record']==c.pin(c.canonical(u))
                   and t['hidden_word_identity']==u['hidden49_source_words'],
                   'DERIVED_CANONICAL_U4_RECORD_JOIN')
            state,mask=obj['states'][i],obj['masks'][i]
            c.need(type(state) is dict and state['terminal'] is False and type(state['tick']) is int
                   and 0<=state['tick']<=6 and type(mask) is list and len(mask)==6
                   and all(type(v) is bool for v in mask),'ACTUAL_ORIGINAL_STATE_AND_MASK')
            legal=[a for a,v in enumerate(mask) if v]
            c.need(u['legal']==t['legal']==legal and t['legal_q']==[a for a in legal if a in (1,2,3)]
                   and type(u['tick']) is int and type(t['tick']) is int
                   and u['tick']==t['tick']==state['tick'],'ALL_SIX_LEGAL_ACTIONS_AND_TICK')
            c.need(type(u['parent_action']) is int and type(t['parent_action']) is int
                   and u['parent_action']==t['parent_action']==actions[i] and actions[i] in legal,
                   'ORIGINAL_ACTION_NPY_AND_BOTH_SAVED_RECORDS')
            c.need(u['source_npz']==origins['original_train_members'][f'phases/train/worlds/{world}.npz']
                   and c.canonical(u['fee_aliases'])==c.canonical(t['fee_aliases'])
                   and type(u['fee_aliases']) is list and len(u['fee_aliases'])==1,
                   'ORIGINAL_CACHE_AND_COMPLETE_POSITIVE_FEE_ALIAS')
            alias=u['fee_aliases'][0]
            c.need(type(alias) is dict and set(alias)=={'augmented_id','exact_fee','original_occupancy'}
                   and type(alias['augmented_id']) is int and 0<=alias['augmented_id']<32768,
                   'ONE_ORIGINAL_AUGMENTED_IDENTITY')
            for key,high,strict in (('exact_fee',2,False),('original_occupancy',1,True)):
                value=alias[key]
                c.need(type(value) is str and 0<len(value)<=100000,'CANONICAL_SAVED_FRACTION')
                fraction=c.F(value)
                c.need(str(fraction)==value and (0<fraction<=high if strict else 0<=fraction<=high)
                       and max(abs(fraction.numerator).bit_length(),fraction.denominator.bit_length())<=16384,
                       'POSITIVE_OLD_OCCUPANCY_AND_BOUNDED_EXACT_FEE')
            k=t['threshold_word']
            c.need(type(k) is int and 0<=k<=admission['parameter_last_word']
                   and t['threshold_word_hex']==f'{k:016x}'
                   and t['whole_domain_rank_lock']['whole_domain_continuation_order_proved'] is True,
                   'BOUND_PROVED_COMPLETE_PARAMETER_THRESHOLD')
            c._word(t['terminal_word'])
            c.event_action(t,admission['parameter_word'])
            expected=c.reference_candidate(u_raw,admission['candidate_words'],counts)
            rows.append({'public':obj['public'],'state':state,'mask':mask,'row':t,
                         'parent4':parent,'candidate4_reference':expected,'world_source':c.pin(data[world_name])})
            ticks[state['tick']]+=1
        counts['fixed_world_row_joins_completed']+=1
    c.need(len(rows)==1386 and tuple(ticks[i] for i in range(7))==c.EXPECTED_TICKS
           and state_total==57635 and counts['candidate_score_reference_RN_returns']==5544,
           'COMPLETE_ORIGINAL_1386_STATE_SUPPORT_AND_REFERENCE')
    counts['original_world_physical_states_observed']=state_total
    counts['full_actor_rows_prepared']=len(rows)
    return rows

