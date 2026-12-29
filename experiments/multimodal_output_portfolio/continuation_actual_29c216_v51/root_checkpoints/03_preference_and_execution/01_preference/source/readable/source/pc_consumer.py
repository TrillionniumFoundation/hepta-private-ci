"""Only exact rational interval algebra; no exp/log/model/native evaluation.

Different comparison families are explicit: the two new inputs are saved-table
interventions. This consumer never invokes the old same-family accept routine.
"""
from fractions import Fraction
import pc_contract as C
import pc_io as io

def checked(x):
    io.need(type(x) is Fraction and max(abs(x.numerator).bit_length(), x.denominator.bit_length()) <= 2048
            and x.denominator & (x.denominator - 1) == 0, 'Bounded exact dyadic rational')
    return x

def interval(value):
    io.need(type(value) is dict and set(value) == {'dyadic192'}, 'Complete original Q192 interval')
    pair = value['dyadic192']
    io.need(type(pair) is list and len(pair) == 2, 'Two original interval words')
    out = []
    for text in pair:
        io.need(type(text) is str and 0 < len(text) <= 97, 'Bounded signed hex endpoint')
        n = int(text, 16)
        io.need(format(n, 'x') == text and abs(n).bit_length() <= 384, 'Canonical exact endpoint')
        out.append(checked(Fraction(n, 1 << 192)))
    io.need(out[0] <= out[1], 'Ordered strict enclosure')
    return tuple(out)

def rational(x):
    checked(x)
    return {'numerator': str(x.numerator), 'denominator': str(x.denominator)}

def saved(x):
    return {'lo': rational(x[0]), 'hi': rational(x[1])}

def add(x, y):
    return checked(x[0] + y[0]), checked(x[1] + y[1])

def sub(x, y):
    return checked(x[0] - y[1]), checked(x[1] - y[0])

def sign(x):
    if x[0] > 0:
        return 'strictly_positive'
    if x[1] < 0:
        return 'strictly_negative'
    if x[0] == x[1] == 0:
        return 'exactly_zero'
    return 'unknown_interval_not_separated_from_zero'

def quality(data):
    return {'context': data['context_log_f64_le'], 'rows': [
        {'policy': r['policy_log_f64_le'], 'events': [e['quality_log_f64_le'] for e in r['events']],
         'terminals': [[t['key'], t['values'][1:]] for t in r['terminals']]} for r in data['rows']]}

def consume(corner_raw, new_raw, new_inputs, baseline_raw, trial_raw, maps):
    io.need(tuple(corner_raw) == C.CORNERS and tuple(new_raw) == C.CUTS and tuple(new_inputs) == C.CUTS,
            'Only three historical values plus exactly two new cuts, in fixed order')
    old = {k: io.parse(v) for k, v in corner_raw.items()}
    new = {k: io.parse(v) for k, v in new_raw.items()}
    baseline, trial = io.parse(baseline_raw), io.parse(trial_raw)
    io.need(io.pin(baseline_raw) == C.BASELINE and io.pin(trial_raw) == C.TRIAL, 'Original literal identities')
    all_bindings = [baseline['binding'], trial['binding']]
    for name, value in old.items():
        io.need(value['schema'] == 'ndu.shared-W.saved-counterfactual.literal5.v1'
            and value['corner'] == name and value['kernel_manifest_sha256'] == C.KERNEL_SHA
            and value['evaluation_completed'] is True and value['counts'] == C.EXPECTED
            and value['records_including_result'] == 138 and value['actual_endpoint_or_model_adoption'] is False
            and value['baseline_input_sha256'] == C.BASELINE['sha256']
            and value['trial_input_sha256'] == C.TRIAL['sha256']
            and value['all_original_source_bindings'] == all_bindings, 'Exact historical corner meaning and input lineage')
    for name, value in new.items():
        data = io.parse(new_inputs[name])
        io.need(value['schema'] == 'ndu.finite-n2.saved-digital-real-interval.v1.result'
            and value['evaluation_completed'] is True and value['input_sha256'] == io.pin(new_inputs[name])['sha256']
            and value['counts'] == C.EXPECTED and value['records_before_this_result'] == 135
            and value['binding'] == data['binding'] and value['candidate_id'] == data['candidate_id']
            and value['comparison_family_sha256'] == data['comparison_family_sha256']
            and (value['a_definition'], value['terminal_mode'], value['support_size'], value['payoff_semantics']) ==
                ('rn64_one_plus_rho', 'literal5', 1, 'retained_numeric_atoms')
            and value['actual_adoption_authorized'] is False and 0 < value['arithmetic_operations'] <= 20000000,
            'Complete new literal5 evaluation, same algebra and own explicit provenance')
        io.need(maps[name]['label'] == name and maps[name]['derivation_sha256'] == data['binding']['source_mapping_sha256'],
                'Exact saved intervention map')
    # Rebuild only the H arguments from saved JSON; no numerical evaluator here.
    hybrid = dict(trial, rows=[dict(r, terminals=b['terminals']) for r, b in zip(trial['rows'], baseline['rows'])])
    io.need(quality(io.parse(new_inputs[C.CUTS[0]])) == quality(hybrid)
        and quality(io.parse(new_inputs[C.CUTS[1]])) == quality(trial), 'All four H input arguments invariant in each preference cut')
    out = {}; negative = {}
    for column in C.COLUMNS:
        v0, vh, v1 = (interval(old[k]['values'][column]) for k in C.CORNERS)
        wh, w1 = (interval(new[k]['values'][column]) for k in C.CUTS)
        P0, P1, A0, D0 = sub(vh, wh), sub(v1, w1), sub(w1, wh), sub(wh, v0)
        interaction = sub(P1, P0)
        alternate = sub(sub(v1, vh), A0)
        io.need(interaction == alternate, 'Exact interval algebra of the two interaction expressions')
        net = sub(v1, v0); sum_parts = add(add(D0, A0), P1)
        io.need(sum_parts[0] <= net[0] <= net[1] <= sum_parts[1], 'Exact telescoping enclosure')
        terms = {'P0': P0, 'P1': P1, 'A0': A0, 'D0': D0, 'interaction': interaction}
        out[column] = {'values': {k: saved(v) for k, v in zip(('v0', 'vh', 'v1', 'wh', 'w1'), (v0, vh, v1, wh, w1))},
            'terms': {k: {'interval': saved(v), 'sign': sign(v)} for k, v in terms.items()},
            'original_net_interval': saved(net), 'telescoping_sum_enclosure': saved(sum_parts),
            'alternate_interaction_enclosure': saved(alternate), 'telescoping_identity_enclosed': True}
        if column != 'J_raw':
            io.need(P0[0] <= 0 <= P0[1] and P1[0] <= 0 <= P1[1],
                    'H negative control cannot certify a nonzero preference effect')
            zero = rational(Fraction(0))
            negative[column] = {'exact_preference_difference': {'P0': zero, 'P1': zero},
                'reason': 'Identical complete H arguments; unchanged H path has no preference or C0 input',
                'separate_interval_differences': {'P0': saved(P0), 'P1': saved(P1)},
                'same_returned_endpoint_words': {'P0': old[C.CORNERS[1]]['values'][column] == new[C.CUTS[0]]['values'][column],
                    'P1': old[C.CORNERS[2]]['values'][column] == new[C.CUTS[1]]['values'][column]},
                'both_differences_enclose_zero': True}
    return {'schema': C.PROFILE + '.exact-rational-consumer', 'columns': out,
        'four_H_negative_controls': negative,
        'five_value_origins': {'v0': io.pin(corner_raw[C.CORNERS[0]]), 'vh': io.pin(corner_raw[C.CORNERS[1]]),
            'v1': io.pin(corner_raw[C.CORNERS[2]]), 'wh': io.pin(new_raw[C.CUTS[0]]), 'w1': io.pin(new_raw[C.CUTS[1]])},
        'new_strict_evaluations': 2, 'old_corner_evaluations_repeated': 0,
        'exact_rational_analysis_calls': 1, 'no_interval_separation_means_unknown': True,
        'old_acceptance_changed': False, 'adoption_authorized': False,
        'unique_causal_interpretation_claimed': False, 'NDU_only_graph_inferred': False,
        'preference_manipulation_or_user_preference_validity_proved': False}
