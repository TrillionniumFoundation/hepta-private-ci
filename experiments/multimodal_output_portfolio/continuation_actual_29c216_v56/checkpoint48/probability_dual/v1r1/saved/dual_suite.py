"""Unexecuted fixed-fixture relations and eight deliberately corrupted saves.

Only imports the independent saved checker, never the reference producer.
No square root, floating point, finite difference, model or project call.
The future outer must bind complete original INPUTS and RESULT bytes first.
"""
from copy import deepcopy
from fractions import Fraction as F
import dual_saved as S

NAMES = (
    'beta_zero', 'constant_values', 'singleton', 'uniform16_flow',
    'rare_reference_legal_box', 'initial_fixed_mu', 'exact_support_boundary',
    'off_box_raw_vs_probability', 'omitted_penalty', 'law_gradient',
    'cash_shift', 'small_beta', 'nonuniform4', 'bad_box_good_point',
)


def ends(value):
    return S.rational(value['lower']), S.rational(value['upper'])


def check_complete(inputs, result):
    S.require(tuple(row['name'] for row in inputs['cases']) == NAMES,
              'All fourteen registered fixtures in original order')
    positive = S.verify(inputs, result)
    by_name = dict(zip(NAMES, result['records']))
    rows = dict(zip(NAMES, inputs['cases']))
    r = by_name['rare_reference_legal_box']
    S.require(r['whole_affine_ball_is_probability'] is False
              and r['whole_box_q_nonnegative'] is True
              and r['this_point_G_equals_Gplus'] is True,
              'Entire signed ball and legal optimizing value box are distinct')
    signed_q, nominal = [F(-1, 1000), F(1001, 1000)], [F(1, 1000), F(999, 1000)]
    div = sum(((q - p) ** 2 / p for q, p in zip(signed_q, nominal)), F(0))
    S.require(sum(signed_q) == 1 and min(signed_q) < 0
              and div == F(4, 999) < F(1, 16), 'Explicit negative weight inside signed ball')

    r = by_name['exact_support_boundary']
    S.require(r['exact_zero_q_coordinates'] == [1]
              and r['whole_box_q_nonnegative'] is True
              and min(map(S.rational, r['whole_box_q_margins_squared'])) == 0,
              'Sharp closed-box endpoint supports equality, not strict positivity')
    S.require(ends(r['S']) == (F(5, 4), F(5, 4))
              and ends(r['signed_G']) == (F(1, 6), F(1, 6)),
              'Exact dyadic S and exact rational signed value at the support boundary')
    tau_lo, tau_hi = ends(r['probability_certificate']['tau'])
    S.require(tau_lo < F(2, 3) < tau_hi
              and tau_hi - tau_lo == F(1, 1 << 96)
              and tau_lo * tau_lo < F(4, 9) < tau_hi * tau_hi,
              'Nondyadic exact tau is strictly enclosed by adjacent Q96 square witnesses')
    p, qs, beta, h, scale = [F(4, 5), F(1, 5)], [F(1), F(0)], F(5, 6), F(1), F(5, 4)
    distance = sum(((a - b) ** 2 / a for a, b in zip(p, qs)), F(0))
    primal_gap = F(3, 8) - F(1, 6)
    geometry_gap = scale / (2 * beta) * (distance + h * (beta - F(2, 3)) ** 2)
    S.require(primal_gap == geometry_gap == F(5, 24),
              'Independent exact sphere gap identity at candidate nominal p')
    S.require(F(3, 8) > F(1, 6),
              'A feasible inner minimization candidate objective is an upper, not a lower')

    r = by_name['off_box_raw_vs_probability']
    S.require(r['this_point_G_equals_Gplus'] is False
              and ends(r['signed_G']) == (F(0), F(0))
              and ends(r['q'][1])[1] < 0
              and ends(r['probability_certificate']['probability_value'])[0] > 0,
              'Off-box probability objective strictly differs; no hidden clipping')
    r = by_name['omitted_penalty']
    boundary_q = [F(3, 4), F(1, 4)]
    boundary_d = sum(((q - F(1, 2)) ** 2 / F(1, 2) for q in boundary_q), F(0))
    S.require(boundary_d == F(1, 4)
              and 2 * boundary_q[1] == F(1, 2)
              and ends(r['signed_G'])[0] > F(1, 2),
              'Omitting the positive boundary penalty changes the minimum')

    r = by_name['law_gradient']
    S.require(rows['law_gradient']['p'] == [['1', '2'], ['1', '2']]
              and rows['law_gradient']['v'] == [['0', '1'], ['1', '1']],
              'Exact symmetric law-derivative counterexample input')
    g0, g1 = ends(r['g'][0]), ends(r['g'][1])
    q0, q1 = ends(r['q'][0]), ends(r['q'][1])
    S.require(g1[0] - g0[1] > 0 and q1[1] - q0[0] < 0,
              'Law tangent and incorrectly substituted q have opposite signs')
    # Centered squares are equal, so the true tangent is exactly 1 and
    # the second-logit derivative is exactly 1/4; interval overlap is not used.
    mean = S.rational(r['mean'])
    S.require((F(0) - mean) ** 2 == (F(1) - mean) ** 2 and mean == F(1, 2),
              'Exact cancellation of law-gradient risk term')

    old, shifted = by_name['omitted_penalty'], by_name['cash_shift']
    S.require(S.exactly(old['q'], shifted['q'])
              and S.exactly(old['variance'], shifted['variance']),
              'Cash shift leaves q and variance unchanged')
    S.require(all(ends(b)[0] - ends(a)[0] == 3 and ends(b)[1] - ends(a)[1] == 3
                  for a, b in zip(old['g'], shifted['g']))
              and tuple(b - a for a, b in zip(ends(old['signed_G']), ends(shifted['signed_G']))) == (F(3), F(3)),
              'Cash shift moves both g and G by the same exact constant')
    S.require(by_name['bad_box_good_point']['whole_box_q_nonnegative'] is False
              and by_name['bad_box_good_point']['this_point_G_equals_Gplus'] is True,
              'One legal value is not a certificate for the whole declared box')
    for name in ('constant_values', 'singleton'):
        r = by_name[name]
        m = S.rational(r['mean'])
        S.require(S.rational(r['variance']) == 0 and ends(r['signed_G']) == (m, m),
                  'Constant and singleton degeneracies')
    S.require(by_name['beta_zero']['probability_certificate']['tau'] is None,
              'Beta-zero takes its explicit singleton branch')

    mutations = []
    bad = deepcopy(result); bad['records'].pop()
    mutations.append(('missing_complete_case', bad))
    bad = deepcopy(result); bad['records'][4]['whole_affine_ball_is_probability'] = True
    mutations.append(('whole_ball_falsely_called_probability', bad))
    bad = deepcopy(result); bad['records'][9]['g'] = deepcopy(bad['records'][9]['q'])
    mutations.append(('q_substituted_for_g', bad))
    bad = deepcopy(result)
    bad['records'][7]['probability_certificate']['probability_value'] = deepcopy(bad['records'][7]['signed_G'])
    mutations.append(('off_box_objective_silently_replaced', bad))
    bad = deepcopy(result)
    bad['records'][8]['probability_certificate']['objective'] = {'lower': ['1', '2'], 'upper': ['1', '2']}
    mutations.append(('penalty_omitted_from_candidate_objective', bad))
    bad = deepcopy(result); bad['records'][8]['S']['upper'] = deepcopy(bad['records'][8]['S']['lower'])
    mutations.append(('uncertified_collapsed_square_interval', bad))
    bad = deepcopy(result); bad['records'][8]['mean'] = ['0', '1']
    mutations.append(('wrong_raw_first_moment', bad))
    bad = deepcopy(result); bad['candidate_calls'] = True
    mutations.append(('bool_masquerades_as_exact_count', bad))
    rejected = []
    for name, bad in mutations:
        try:
            S.verify(inputs, bad)
        except ValueError as exc:
            rejected.append({'name': name, 'rejected': True, 'reason': str(exc),
                             'corrupted_result': bad})
        else:
            raise ValueError('Saved negative unexpectedly accepted: ' + name)
    target = F(1, 1000000)
    widths = []
    for name in NAMES:
        lo, hi = ends(by_name[name]['probability_certificate']['probability_value'])
        width = hi - lo
        widths.append({'name': name, 'width': S.wire(width), 'target': S.wire(target),
                       'status': 'LOCAL_WIDTH_MET' if width <= target else 'BUDGET_HOLD'})
    return {'schema': S.SCHEMA + '.fixed-suite', 'passed': True,
            'positive': positive, 'rejected_originals': rejected,
            'negative_count': len(rejected), 'finite_cross_relations_passed': True,
            'local_widths': widths,
            'local_width_status': 'LOCAL_WIDTH_MET' if all(x['status'] == 'LOCAL_WIDTH_MET' for x in widths) else 'BUDGET_HOLD',
            'candidate_imports': 0, 'root_constructions': 0,
            'model_native_calls': 0, 'actual_source_or_runtime_admission_claimed': False,
            'actual': None}
