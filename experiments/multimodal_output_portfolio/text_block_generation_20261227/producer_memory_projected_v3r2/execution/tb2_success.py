"""Independent saved-result gates: no candidate or numerical replay."""
from fractions import Fraction
import hashlib,json,math
from actor72_io import read,record

MODES=('base_static','zero_T_static','zero_T_dynamic','shared_T_static','shared_T_dynamic','strong_direct_T')

def validate(out,source_files,source_sha,executor_sha,commit,protocol,cohort_sha):
    result=json.loads(read(out/'RESULT.json',16<<20))
    process=json.loads(read(out/'PROCESS.json',16<<20))
    readback=json.loads(read(out/'COMPLETE_RETURN_READBACK.json',16<<20))
    counts=json.loads(read(out/'ACTUAL_COUNTS.json',16<<20))
    close=json.loads(read(out/'CLOSE_RETURN.original.json',16<<20))
    after=json.loads(read(out/'SOURCE_AFTER.json',1<<20))
    imports=json.loads(read(out/'IMPORTED_SOURCES.json',1<<20))
    setup={k:True for k in ('source','environment','native_copy_admitted','cohort_binding_received',
        'study_returned','owner_words_saved','group_closed','complete_readback')}
    if (result['schema']!='ndu.text-block.actual-result.v2' or result['passed'] is not True
        or result['published_commit']!=commit or result['source_manifest_sha256']!=source_sha
        or result['executor_manifest_sha256']!=executor_sha or process['status']!='PASSED'
        or process['error'] is not None or process['finalization_errors']!=[]
        or process['setup']!=setup or counts['setup']!=setup
        or process['scientific_return_received'] is not True or process['automatic_retry'] is not False
        or process['new_compile_runs']!=0 or process['new_encoder_calls']!=0
        or result['automatic_adoption'] is not False or result['base_original_words_unchanged'] is not True
        or result['all_16_contexts_development_no_new_holdout'] is not True):
        raise ValueError('Complete new T outcome, immutable original owner, development scope')
    if record(out/'COHORT_BINDING.original.json',65536)['sha256']!=cohort_sha:
        raise ValueError('Actual root-admitted cohort binding')
    expected=protocol['named_calls'];total=sum(expected.values());c=counts['counts']
    wanted={'T_v2:'+k:{'requested':n,'attempted':n,'returned':n,'failed':0,'refused_before_call':0}
        for k,n in expected.items()}
    if (total!=1208 or c['calls']!=wanted or any(c[k]!=total for k in
        ('actual_returned_calls','recorded_return_calls','durable_return_calls'))
        or any(c[k] for k in ('pending_return_ids','logging_errors','open_call_ids','actual_returned_without_complete_capture_ids'))
        or readback['passed'] is not True or readback['counts']['named_calls']!=1208
        or readback['counts']['actual_record']!=c or result['complete_return_readback']!=readback):
        raise ValueError('All1208 complete actual/recorded/durable returns')
    if (readback['all_capture_typed_words_expanded']!=3063 or readback['counts']['captures']!=3063
        or readback['counts']['events']!=2 or readback['counts']['frames']!=3065
        or close['status']!='ACKNOWLEDGED_COMPLETE' or close['error'] is not None or close['storage_failed']
        or close['captures_durable']!=3063 or close['events_durable']!=2
        or close['frontier']['durable_frames']!=3065 or close['pending_capture_names']
        or close['failed_frames_recorded'] or close['failed_frames_durable']
        or readback['native_callback_count']!=39
        or readback['native_commands']!=['HELLO']+['LINEARIZE']*8+['QUIT']
        or readback['native_terminal']['exit_code']!=0 or readback['native_terminal']['failed']):
        raise ValueError('Complete frame graph and one fresh8-primal native session')
    cache=readback['immutable_readback_cache'];equality=readback['complete_original_word_equality']
    if (cache['schema']!='ndu.T.immutable-readback-cache.v3' or cache['closed'] is not True
        or cache['held_entries']!=0 or cache['held_NPY_bytes']!=0
        or cache['cap_bytes']!=128<<20 or cache['cap_entries']!=32768
        or not 0<=cache['unique_NPY_bytes']<=cache['cap_bytes']
        or not 0<=cache['unique_contents']<=cache['cap_entries']
        or cache['array_appearances']!=cache['cache_hits']+cache['unique_contents']
        or cache['every_appearance_hash_and_declaration_checked'] is not True
        or cache['backing_storage_is_original_immutable_bytes'] is not True
        or equality['passed'] is not True or equality['complete_ordered_typed_words'] is not True
        or not 0<equality['visits']<=2_000_000 or not 0<=equality['max_depth']<=48
        or equality['original_model_seal_recomputed'] is not False):
        raise ValueError('Complete bounded original words and released immutable cache')
    released=json.loads(read(out/'READBACK_MEMORY_RELEASE.json',65536))
    if (released['schema']!='ndu.T.readback-memory-release.v3'
        or released['scientific_return_received'] is not True
        or released['large_actual_and_decoded_graph_locals_released'] is not True
        or type(released['gc_unreachable_objects_collected']) is not int
        or released['gc_unreachable_objects_collected']<0
        or released['archive_member_read_bytes']!=1<<20
        or released['archive_memory_or_success_guaranteed'] is not False
        or released['original_journal_and_checkpoints_unchanged'] is not True):
        raise ValueError('Separate archive preparation memory-release original')
    if not 0<=result['work_seconds']<protocol['resources']['science_seconds']:
        raise ValueError('Original bounded work interval')
    if result['planned_semantic_counts']!=protocol['semantic_counts']:
        raise ValueError('Fixed semantic matrix, not padded actual counts')
    for phase in ('initial_generation_seal','final_generation_seal'):
        seal=result[phase]
        if seal['all_expected_values']!=12 or len(seal['captures'])!=12 or seal['complete_typed_return_readback'] is not True:
            raise ValueError('Twelve complete bundles at each durable generation boundary')
    gate=result['target_gate'];frames=readback['target_payload_request_frames']
    if (gate['failed'] or gate['target_descriptor_reads']!=2 or gate['target_payload_reads']!=8
        or gate['target_postcheck_rereads']!=0 or len(gate['released'])!=8 or len(frames)!=8
        or not all(readback['initial_seal_frame']<f<readback['final_seal_frame'] for f in frames[:2])
        or not all(f>readback['final_seal_frame'] for f in frames[2:])
        or gate['inference_input_contains_target'] is not False):
        raise ValueError('Separate text-supervision and final-scoring release')
    if len(result['hard_scores'])!=24:raise ValueError('All24 joint hard terminal rows')
    hard_payloads=0
    for item in result['hard_scores']:
        payloads=item['value']['payloads']
        if len(payloads)!=4:raise ValueError('Four complete hard payloads per row')
        for p in payloads:
            raw=bytes.fromhex(p['bytes_hex'])
            if len(raw)!=p['bytes'] or hashlib.sha256(raw).hexdigest()!=p['sha256']:
                raise ValueError('Complete returned hard payload bytes')
            hard_payloads+=1
    if hard_payloads!=96:raise ValueError('Exact96 actual hard payloads')
    objectives=result['actual_objectives']
    if set(objectives)!=set(MODES) or sum(o['new_native_scalar_forwards'] for o in objectives.values())!=8:
        raise ValueError('Six actual full objectives; exactly8 fresh scalar forwards')
    for mode,o in objectives.items():
        if (o['new_native_scalar_forwards']!=(4 if mode.endswith('_dynamic') else 0)
            or o['new_native_VJP']!=0 or len(o['rows'])!=2
            or not all(math.isfinite(o[k]) for k in ('recursive_ndu','external_ce'))
            or o['hard_generation_and_complete_reachable_scoring'] is not True
            or o['hard_codec_gradient'] is not False):
            raise ValueError('Complete objective and honest derivative scope')
    # Only rational comparisons of original returned binary64 scalars. No new
    # CE, cubic, model, target access or candidate function is called here.
    base=objectives['base_static'];eligible=['base_static'];wanted_gates={}
    for mode in MODES[1:]:
        kind='shared_T' if mode.startswith('shared_T') else 'strong_direct_T'
        constructed=True if mode.startswith('zero_T') else result['full_reachable_realization'][kind]['construction_usable']
        ceok=Fraction.from_float(objectives[mode]['external_ce'])>=Fraction.from_float(base['external_ce'])
        nduok=Fraction.from_float(objectives[mode]['recursive_ndu'])>Fraction.from_float(base['recursive_ndu'])+Fraction(1,1<<24)
        wanted_gates[mode]={'all_reachable_construction_usable':constructed,'same_cohort_hard_CE_baseline':ceok,
            'net_NDU_improvement_exceeds_margin':nduok,'accepted_for_finite_menu':constructed and ceok and nduok}
        if constructed and ceok and nduok:eligible.append(mode)
    selected=max(eligible,key=lambda m:(Fraction.from_float(objectives[m]['recursive_ndu']),-MODES.index(m)))
    menu=result['finite_menu']
    if (menu['fixed_order']!=list(MODES) or menu['eligible']!=eligible or menu['selected_global_mode']!=selected
        or menu['gates']!=wanted_gates or menu['automatic_adoption'] is not False):
        raise ValueError('Original exact-word finite menu and unchanged baseline fallback')
    owners=json.loads(read(out/'T_OWNER_IDENTITIES.json',65536))
    if set(owners)!={'zero','shared_T','strong_direct_T'} or result['T_owners']!=owners:
        raise ValueError('Three complete new6392-word T owners')
    for row in owners.values():
        if (row['parameter_words']!=6392 or row['all_words_read_back'] is not True
            or row['automatic_adoption'] is not False
            or row['base_owner_identity']!=result['base_owner_identity']
            or record(out/row['file'],1<<20)!={k:row[k] for k in ('bytes','sha256')}):
            raise ValueError('Actual T checkpoint identity')
    if after!={'files':source_files,'unchanged':True}:raise ValueError('All frozen source words after')
    for row in imports.values():
        if row['relative'] not in source_files or {k:row[k] for k in ('bytes','sha256')}!=source_files[row['relative']]:
            raise ValueError('Every actual project import is source-bound')
    return {'passed':True,'named_returns':1208,'captures':3063,'frames':3065,'hard_payloads':96,
        'target_payload_reads':8,'LP_calls':2,'native_LINEARIZE':8,'native_VJP':0,'new_compile':0,
        'candidate_gain_not_required_for_experiment_success':True,'selected_global_mode':selected,
        'candidate_intermediate_reuse_explicit':True,'single_path_fee_not_actual_enumeration_cost':True,
        'automatic_adoption':False,'new_holdout_claimed':False}
