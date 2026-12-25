"""Six fixed analytical fixture groups and three input refusals.

This is mathematical qualification, not a Hepta model-quality benchmark.
Expected values are derived independently in QUALIFICATION_DERIVATIONS.md.
"""
from fractions import Fraction as F
from math import isqrt
from risk_core import solve, vector_lp, checked_catalog, quantize_two_support, need


def atom(reward, calls=0):
    return {(F(reward), calls): F(1)}


def run(emit):
    completed = []

    def record(name, body):
        value = {'name': name, 'status': 'passed', **body}
        completed.append(value)
        emit(value)

    stats = {}
    answer = vector_lp([(F(1), F()), (F(), F(1)), (F(2, 5), F(2, 5))], stats)
    need(answer['value'] == F(1, 2) and answer['weights'] == (F(1, 2), F(1, 2), F()),
         'root randomization must preserve complementary specialists')
    record('weighted_hull_vs_pure_minimax', {'answer': answer, 'stats': stats})

    symmetric = {(F(-1), 1): F(1, 2), (F(1), 1): F(1, 2)}
    catalog = [[dict(symmetric), dict(symmetric)] for _ in range(3)]
    answer = solve(catalog)
    need(answer['lower'] == answer['upper'] == F(-13, 50)
         and answer['distribution_degeneracy_proved']
         and answer['root_lottery_search_skipped'], 'identical distributions must skip search')
    record('identical_three_controller_catalog', {'answer': answer})

    answer = solve([[atom(F(-1, 5), 7), atom(F(-1, 5), 7)]])
    need(answer['lower'] == answer['upper'] == F(-8, 25)
         and answer['worst_prior']['metrics']['calls'] == 7,
         'physical reward and inclusive calls must remain distinct')
    record('constant_loss_with_inclusive_call_cost', {'answer': answer})

    interior = [[atom(1), {(F(-10), 0): F(1, 10), (F(3), 0): F(9, 10)}]]
    answer = solve(interior, cost=F())
    need(answer['lower'] == answer['upper'] == F(-23, 20)
         and answer['worst_prior']['theta'] == F(1, 2)
         and answer['worst_prior']['eta'] == F(43, 5),
         'common eta and worst prior can both be interior')
    record('interior_worst_prior_and_common_eta', {'answer': answer})

    specialists = [[atom(1), atom(0)], [atom(0), atom(1)]]
    answer = solve(specialists, alpha=F(1, 2), cost=F())
    need(answer['lower'] == answer['upper'] == F(1, 2)
         and answer['weights'] == (F(1, 2), F(1, 2)), 'complete specialist mixture')
    quantized = quantize_two_support(specialists, answer, alpha=F(1, 2), cost=F())
    need(quantized['probability_error'] == quantized['uniform_J_error_bound'] == 0,
         'half lottery is exactly represented in Q48')
    record('nondegenerate_exact_root_lottery', {'answer': answer, 'Q48': quantized})

    symmetric_tail = {(F(-2), 0): F(1, 2), (F(4), 0): F(1, 2)}
    asymmetric_tail = {(F(-2), 0): F(3, 4), (F(14), 0): F(1, 4)}
    irrational = [[atom(0), symmetric_tail], [dict(symmetric_tail), asymmetric_tail]]
    answer = solve(irrational, alpha=F(1, 2), gamma=F(1), cost=F())
    scale = 1 << 192
    floor = isqrt(2 * scale * scale)
    need(floor*floor <= 2*scale*scale < (floor+1)*(floor+1), 'independent sqrt-two enclosure')
    sqrt_interval = (F(floor, scale), F(floor+1, scale))
    reference = (2-2*sqrt_interval[1], 2-2*sqrt_interval[0])
    need(answer['lower'] <= reference[1] and answer['upper'] >= reference[0]
         and answer['gap'] <= F(1, 10**18), 'irrational optimum enclosure')
    need(any(x['kind'] == 'quadratic_root' for x in answer['candidates']),
         'loss-knot-only search must not pass the irrational fixture')
    need(answer['lower'] > -1, 'interior optimum must beat all boundary branches')
    quantized = quantize_two_support(irrational, answer, alpha=F(1, 2), gamma=F(1), cost=F())
    need(quantized['probability_error'] <= F(1, 1 << 49), 'nearest-even Q48 bound')
    record('irrational_joint_global_optimum', {
        'answer': answer, 'independent_V_interval': reference,
        'independent_eta_interval': (2-sqrt_interval[1], 2-sqrt_interval[0]),
        'independent_q_interval': (sqrt_interval[0]-1, sqrt_interval[1]-1), 'Q48': quantized})

    invalid = [
        ('missing_component', [[atom(0)]]),
        ('negative_probability', [[{(F(), 0): F(-1)}, atom(0)]]),
        ('incomplete_mass', [[{(F(), 0): F(1, 2)}, atom(0)]])]
    refused = []
    for name, bad in invalid:
        try:
            checked_catalog(bad, F(19, 20), F(1, 4), F(1, 100))
        except ValueError as error:
            refused.append({'name': name, 'status': 'refused', 'reason': str(error)})
        else:
            raise AssertionError('invalid catalogue was accepted: ' + name)
    emit({'name': 'three_invalid_catalogues', 'status': 'passed', 'refusals': refused})
    return {'analytical_groups': completed, 'invalid_inputs': refused,
            'model_calls': 0, 'graph_DP_calls': 0, 'gradient_calls': 0,
            'new_native_calls': 0, 'new_random_draws': 0}
