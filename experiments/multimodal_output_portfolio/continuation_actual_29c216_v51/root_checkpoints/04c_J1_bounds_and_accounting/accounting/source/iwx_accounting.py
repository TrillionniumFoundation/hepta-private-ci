"""Exact finite differences of retained words; no utility kernel is evaluated."""
from fractions import Fraction
from reader_io import require, same
from iwx_words import number as q, ratio, vector_delta, word
import iwx_contract as C

def subtraction(value, left, right):
    # The original operations may round both a fee conversion and subtraction.
    # This exact identity records their combined gap without replaying them.
    return q(value) - q(left) + q(right)

def cell_pair(a, b):
    require(a['normalized'] is b['normalized'] and a['eta'] == b['eta'] == 4.0,
        'Same fixed CE meaning and eta')
    n = 1 if a['normalized'] else 0
    ea = q(a['value']) - q(a['raw_value']) + n * q(a['zero_value'])
    eb = q(b['value']) - q(b['raw_value']) + n * q(b['zero_value'])
    delta = q(b['value']) - q(a['value'])
    pieces = {'raw_return_change': q(b['raw_value']) - q(a['raw_value']),
        'normalization_return_change': -n * (q(b['zero_value']) - q(a['zero_value'])),
        'saved_subtraction_gap_change': eb - ea}
    require(sum(pieces.values(), Fraction()) == delta, 'Exact CE saved-wrapper identity')
    return {'normalized': a['normalized'], 'delta_saved_value': delta, 'pieces': pieces,
        'saved_subtraction_gap': (ea, eb), 'input_values': vector_delta(a['values'], b['values']),
        'log_words': vector_delta(a['log_words'], b['log_words']),
        'posterior': vector_delta(a['posterior'], b['posterior']),
        'prior': vector_delta(a['prior'], b['prior']),
        'value_and_log_changes_have_no_separate_causal_allocation': True}

def native_pair(a, b):
    s0, s1 = a['step'], b['step']
    y0, y1, mu0, mu1 = (q(v) for v in (s0['value'], s1['value'], s0['mean'], s1['mean']))
    r0, k0, amp0 = map(q, s0['coefficients']); r1, k1, amp1 = map(q, s1['coefficients'])
    require(r0 > 0 and r1 > 0 and k0 >= 0 and k1 >= 0,
        'Observed positive rho and nonnegative cubic coefficient for this identity')
    e0 = mu0 - (1 + r0) * y0 - k0 * y0 ** 3
    e1 = mu1 - (1 + r1) * y1 - k1 * y1 ** 3
    denom = 1 + r1 + k1 * (y1 * y1 + y1 * y0 + y0 * y0)
    require(denom > 0, 'Finite secant denominator is strictly positive')
    pieces = {'mean_word_change': mu1 - mu0, 'rho_word_change': -y0 * (r1 - r0),
        'cubic_word_change': -(y0 ** 3) * (k1 - k0),
        'unresolved_nonlinearity_and_numerical_gap_change': -(e1 - e0)}
    require(sum(pieces.values(), Fraction()) == denom * (y1 - y0),
        'Exact polynomial difference identity of retained F64 words')
    normalized = {k: v / denom for k, v in pieces.items()}
    require(sum(normalized.values(), Fraction()) == y1 - y0,
        'Finite secant account closes exactly without a mixed-point evaluation')
    fee0, fee1 = a['outside_fee'], b['outside_fee']
    gap0 = subtraction(a['net_value'], s0['value'], fee0)
    gap1 = subtraction(b['net_value'], s1['value'], fee1)
    net = q(b['net_value']) - q(a['net_value'])
    require(net == (y1 - y0) - (q(fee1) - q(fee0)) + gap1 - gap0,
        'Exact saved outside-current-fee wrapper')
    return {'delta_native_value': y1 - y0, 'secant_denominator': denom,
        'numerator_pieces': pieces, 'value_pieces': normalized,
        'unresolved_gap': (e0, e1), 'delta_z': q(s1['z']) - q(s0['z']),
        'delta_amplitude': amp1 - amp0,
        'stored_solver_residual': (s0['residual'], s1['residual']),
        'stored_derivative_denominator': (s0['denominator'], s1['denominator']),
        'native_weights': vector_delta(s0['weights'], s1['weights']),
        'native_children': vector_delta(a['children'], b['children']),
        'delta_net_value': net, 'outside_fee_word_change': q(fee1) - q(fee0),
        'outside_fee_subtraction_gap': (gap0, gap1),
        'tanh_square_or_rhs_original_word_available': False,
        'unresolved_gap_is_not_the_exact_risk_penalty': True,
        'stored_solver_residual_is_not_an_exact_real_polynomial_residual': True,
        'this_is_not_a_derivative_or_causal_attribution': True}

def hard_pair(a, b):
    x, y = a['values'], b['values']
    require(len(x) == len(y) == 5 and all(type(v) is Fraction for v in (*x, *y)),
        'Five original exact hard atoms at both endpoints')
    m0, m1 = min(x[1:]), min(y[1:])
    mean_piece = sum((v-u for u,v in zip(x[1:], y[1:])), Fraction()) / 8
    minimum_piece = (m1 - m0) / 2
    require(y[0] - x[0] == mean_piece + minimum_piece,
        'Exact saved mean/min hard-joint identity')
    return {'delta': tuple(v-u for u,v in zip(x,y)),
        'joint_mean_piece': mean_piece, 'joint_minimum_piece': minimum_piece,
        'minimizers': (tuple(C.COLUMNS[i] for i in range(1,5) if x[i] == m0),
                       tuple(C.COLUMNS[i] for i in range(1,5) if y[i] == m1)),
        'new_target_or_quality_evaluation': False}

def compare(left, right, slope):
    require(left['scope'] == C.SCOPES[0] and right['scope'] == C.SCOPES[1]
        and left['target_law_identity'] == right['target_law_identity']
        and same(left['definitions'], right['definitions']), 'Same two saved utility definitions')
    require(set(left['cells']) == set(right['cells']) and len(left['cells']) == 47,
        'All47 paired original CE cells')
    cells = {label: cell_pair(left['cells'][label], right['cells'][label]) for label in left['cells']}
    endpoints = {name: q(right['values'][i]) - q(left['values'][i]) for i,name in enumerate(C.COLUMNS)}
    rows = []; hard = []; native = []; outputs = []
    for i, (a,b) in enumerate(zip(left['rows'], right['rows'])):
        require(a['packet_identity'] == b['packet_identity'] and same(a['fees'], b['fees']),
            'Same old observation and every exact fee value/position')
        fs = a['fees']; fee_rows = []
        for mode in range(4):
            pa, pb = a['native'][mode], b['native'][mode]
            native.append({'row': i, 'mode': mode, **native_pair(pa,pb)})
            gaps = []
            for sign in range(2):
                ha = a['terminals'][1+2*mode+sign]['values'][0]
                hb = b['terminals'][1+2*mode+sign]['values'][0]
                ca, cb = pa['children'][sign], pb['children'][sign]
                ga = q(ca) - (ha-fs['terminal'][mode]); gb = q(cb) - (hb-fs['terminal'][mode])
                require(q(cb)-q(ca) == hb-ha+gb-ga, 'Exact terminal-fee-to-child wrapper')
                gaps.append({'terminal_fee': fs['terminal'][mode], 'saved_child_gap': (ga,gb),
                    'delta_child': q(cb)-q(ca), 'delta_exact_hard': hb-ha})
            av = a['J_action_values'][mode+1]; bv = b['J_action_values'][mode+1]
            dg0 = subtraction(av,pa['net_value'],fs['dynamic_root'])
            dg1 = subtraction(bv,pb['net_value'],fs['dynamic_root'])
            require(q(bv)-q(av) == q(pb['net_value'])-q(pa['net_value'])+dg1-dg0,
                'Exact whole common-prefix fee wrapper')
            fee_rows.append({'mode':mode,'child_wrappers':gaps,'dynamic_root_fee':fs['dynamic_root'],
                'dynamic_root_combined_conversion_and_subtraction_gap':(dg0,dg1)})
        stopa, stopb = a['terminals'][0]['values'][0], b['terminals'][0]['values'][0]
        sa, sb = a['J_action_values'][0], b['J_action_values'][0]
        sg0, sg1 = q(sa)-(stopa-fs['static_total'][15]), q(sb)-(stopb-fs['static_total'][15])
        require(q(sb)-q(sa) == stopb-stopa+sg1-sg0, 'Exact Stop cash wrapper')
        ca, cb = a['J_row_value'], b['J_row_value']
        ag0 = subtraction(ca,a['J_action_value'],fs['critic'])
        ag1 = subtraction(cb,b['J_action_value'],fs['critic'])
        require(q(cb)-q(ca) == q(b['J_action_value'])-q(a['J_action_value'])+ag1-ag0,
            'Exact final critic-fee wrapper')
        rows.append({'row':i,'packet_identity':a['packet_identity'],
            'policy_log_words':vector_delta(a['policy_log_words'],b['policy_log_words']),
            'native_fee_wrappers':fee_rows,'stop_fee':fs['static_total'][15],
            'stop_combined_conversion_and_subtraction_gap':(sg0,sg1),'critic_fee':fs['critic'],
            'critic_combined_conversion_and_subtraction_gap':(ag0,ag1),
            'delta_J_row_value':q(cb)-q(ca)})
        for j,(ta,tb) in enumerate(zip(a['terminals'],b['terminals'])):
            require(ta['key'] == tb['key'], 'Same finite original node key')
            hard.append({'row':i,'key':ta['key'],**hard_pair(ta,tb)})
            for mode,(ap,bp) in enumerate(zip(ta['payload_pins'],tb['payload_pins'])):
                outputs.append({'row':i,'key':ta['key'],'modality':mode,
                    'current':ap,'trial':bp,'same_descriptor':ap==bp})
    require(len(rows)==2 and len(native)==8 and len(hard)==18 and len(outputs)==72,
        'Complete two-scope accounting cardinalities')
    require(type(slope) is Fraction and slope>0, 'Original independently checked positive word-dot')
    return {'schema':C.PROFILE+'.accounting','scope_order':C.SCOPES,
        'delta_final_values':endpoints,'conditional_linear_prediction':slope,
        'finite_conditional_prediction_residual':endpoints['J']-slope,
        'prediction_residual_is_not_curvature_or_a_codec_causal_share':True,
        'rows':rows,'native_pairs':native,'hard_terminal_pairs':hard,'CE_cell_pairs':cells,
        'payload_descriptor_pairs':outputs,'changed_payload_descriptors':sum(not x['same_descriptor'] for x in outputs),
        'same_payload_descriptors':sum(x['same_descriptor'] for x in outputs),
        'quality_recomputed':False,'native_C0_or_CE_recomputed':False,
        'mixed_point_evaluations':0,'causal_percentage_allocation':None,
        'old_HOLD_decision_changed':False,'new_owner_selection':False}
