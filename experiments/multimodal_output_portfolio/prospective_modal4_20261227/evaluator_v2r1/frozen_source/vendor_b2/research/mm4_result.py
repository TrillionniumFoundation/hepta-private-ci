"""Small phase references and a fixed finite endpoint menu; no graph replay."""
from fractions import Fraction as F
import math
import modal_finite_table as table
from mm4_contract import GAIN_MARGIN, PROFILE, EPISODES, ORDINALS


def _rows(rows, scores):
    answer = []
    for row, score in zip(rows, scores):
        if score['row_identity'] != row['identity']:
            raise ValueError('Actual score/frame source identity')
        returned = []
        for key in row['emitted']:
            g = score['scores'][key]
            if (type(g['joint']) is not F or not 0 <= g['joint'] <= 1
                    or len(g['per_modality']) != 4
                    or g['joint'] != sum(g['per_modality'], F())/8 + min(g['per_modality'])/2
                    or g['quality_is_exact_rational'] is not True or g['soft_gradient_claimed'] is not False):
                raise ValueError('Original complete joint hard quality')
            returned.append({'key': key, 'frame_identity': row['frames'][key].identity,
                'output_identity': row['frames'][key].output.identity,
                'quality': g, 'complete_return_receipt': row['emitted'][key]['complete_return_receipt'],
                'payloads': tuple(p for p in row['metadata']['payloads'] if p['key'] == key)})
        answer.append({'row_identity': row['identity'], 'packet_identity': row['packet'].identity,
            'base_identity': row['root'].base_identity, 'actuator_identity': row['root'].actuator_identity,
            'target_law_identity': score['target_law_identity'], 'outputs': tuple(returned)})
    return tuple(answer)


def compact_full(returned, phase_id):
    if phase_id not in ('baseline', 'shared'):
        raise ValueError('Two fixed full endpoint phases')
    table.verify_closed(returned['rows'], returned['generation_close'])
    return {'kind': 'full', 'phase_id': phase_id,
        'rows': _rows(returned['rows'], returned['scores']),
        'generation_close': returned['generation_close'],
        'local_objectives': returned['objectives'], 'global_objectives': returned['global'],
        'actual_native_LINEARIZE': returned['new_native_LINEARIZE'], 'actual_native_VJP': 0,
        'cohort_identity': returned['generation_close']['value']['cohort_identity'],
        'baseline_pre_first_scientific_target_release': phase_id == 'baseline',
        'post_supervision_development_outputs': phase_id != 'baseline',
        'full_typed_graph_not_duplicated_in_summary': True}


def compact_direct(returned):
    import mm4_direct
    mm4_direct.verify_closed(returned['rows'], returned['generation_close'])
    return {'kind': 'direct', 'phase_id': 'direct', 'rows': _rows(returned['rows'], returned['scores']),
        'generation_close': returned['generation_close'], 'static_comparators': returned['static_comparators'],
        'fee_contracts': returned['fee_contracts'], 'fee_identities': returned['fee_identities'],
        'cohort_identity': returned['generation_close']['value']['cohort_identity'],
        'post_supervision_development_outputs': True, 'native_calls': 0,
        'full_typed_graph_not_duplicated_in_summary': True}


def _static(report):
    return report['global_objectives']['static_comparators'] if report['kind'] == 'full' else report['static_comparators']


def select(baseline, shared, direct):
    reports = (baseline, shared, direct)
    if tuple(r['phase_id'] for r in reports) != ('baseline', 'shared', 'direct'):
        raise ValueError('Complete fixed three-endpoint menu, no omitted negative result')
    for r in reports:
        if (r['cohort_identity'] != baseline['cohort_identity']
                or tuple(x['packet_identity'] for x in r['rows']) != tuple(x['packet_identity'] for x in baseline['rows'])
                or tuple(x['target_law_identity'] for x in r['rows']) != tuple(x['target_law_identity'] for x in baseline['rows'])
                or tuple(x['base_identity'] for x in r['rows']) != tuple(x['base_identity'] for x in baseline['rows'])):
            raise ValueError('Same exact cohort, original owner and released target law')
    # Mask0 carries only the frozen original heads. No new parameter may change it.
    for i in range(2):
        originals = [next(x for x in r['rows'][i]['outputs'] if x['key'] == ('static', 0)) for r in reports]
        if any(x['payloads'] != originals[0]['payloads'] or x['quality'] != originals[0]['quality']
               for x in originals[1:]):
            raise ValueError('Original baseline/static-bypass bytes changed between candidates')
    menu = []
    for report in reports:
        for item in _static(report):
            menu.append({'phase': report['phase_id'], 'mode': 'constant_static_subset', 'mask': item['mask'],
                'NDU': float(item['value']), 'external_CE': float(item['value']),
                'same_mode_for_both_contexts': True, 'target_reading_inference_router': False})
        if report['kind'] == 'full':
            g = report['global_objectives']
            menu.append({'phase': report['phase_id'], 'mode': 'visible_five_action_policy', 'mask': None,
                'NDU': float(g['recursive_NDU']), 'external_CE': float(g['external_CE']),
                'same_mode_for_both_contexts': True, 'target_reading_inference_router': False})
    if len(menu) != 50 or any(not math.isfinite(x[k]) for x in menu for k in ('NDU', 'external_CE')):
        raise ValueError('Exactly50 finite reported alternatives including the incumbent')
    reference = menu[0]
    eligible = [0]; gates = []
    for index, row in enumerate(menu):
        risk = F.from_float(row['external_CE']) >= F.from_float(reference['external_CE'])
        improved = F.from_float(row['NDU']) > F.from_float(reference['NDU']) + GAIN_MARGIN
        accepted = index == 0 or risk and improved
        if index and accepted:
            eligible.append(index)
        gates.append({'index': index, 'actual_hard_CE_not_below_original_static': risk,
            'observed_net_NDU_gain_exceeds_frozen_margin': improved, 'eligible': accepted})
    selected = max(eligible, key=lambda i: (F.from_float(menu[i]['NDU']), -i))
    direct_index = max(range(34, 50), key=lambda i: (F.from_float(menu[i]['NDU']), -i))
    shared_static_index = max(range(17, 33), key=lambda i: (F.from_float(menu[i]['NDU']), -i))
    return {'profile': PROFILE, 'ordinals': ORDINALS, 'episodes': EPISODES,
        'menu': tuple(menu), 'gates': tuple(gates), 'eligible': tuple(eligible), 'selected_index': selected,
        'selected': menu[selected], 'baseline_index': 0,
        'independently_trained_Direct_best_constant_subset_index': direct_index,
        'same_shared_owner_best_constant_subset_index': shared_static_index,
        'shared_policy_minus_independent_Direct': menu[33]['NDU'] - menu[direct_index]['NDU'],
        'shared_policy_minus_same_owner_static': menu[33]['NDU'] - menu[shared_static_index]['NDU'],
        'adoption_threshold': GAIN_MARGIN, 'strict_real_or_IEEE_gain_certificate': False,
        'ordinary_saved_F64_word_acceptance_only': True,
        'one_predeclared_proposal_not_global_Direct_or_network_optimum': True,
        'training_supervision_does_not_make_later_outputs_blind': True,
        'online_sampler_or_production_switch_implemented': False,
        'automatic_adoption': False, 'new_unseen_or_population_generalization': False}
