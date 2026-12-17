"""Exact consequence of an already independently verified first cost conflict.

No graph DP, model forward, parameter optimization or data selection occurs.
The state is the producer's fixed lexicographically first conflict. Partition
actions by the actual grammar: continuation 1/2/3 versus terminal 0/4/5.
"""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import time


def main():
    start = time.perf_counter()
    root = Path(__file__).resolve().parent
    raw = (root / 'output/RESULT.json').read_bytes()
    expected = 'a16b1c1531d39c02b76d9f149b49ffa9a16374b9634eaa9733f32bf3de7a701e'
    assert hashlib.sha256(raw).hexdigest() == expected
    audit = json.loads(raw)
    assert audit['status'] == 'PASS' and audit['all_certificates_verified'] and audit['inputs_unchanged']
    witness = audit['verified_aggregate']['first_lexicographic_strict_cost_conflict']
    left, right = witness['pair']
    assert witness['ordinal'] == 3 and witness['native_state_index'] == 6
    assert left['cost_raw'] == 0 and right['cost_raw'] == 569083167
    continuation = {1, 2, 3}
    assert left['action'] in continuation and right['action'] not in continuation
    bounds = [{r[0]: (F(r[1]), F(r[2])) for r in item['action_bounds_exact']} for item in (left, right)]
    assert set(bounds[0]) == set(bounds[1]) == {0, 1, 2, 4, 5}
    left_lower = bounds[0][left['action']][0]
    right_lower = bounds[1][right['action']][0]
    gap1 = left_lower - max(b[1] for a, b in bounds[0].items() if a not in continuation)
    gap2 = right_lower - max(b[1] for a, b in bounds[1].items() if a in continuation)
    assert gap1 > 0 and gap2 > 0
    deterministic = min(gap1, gap2)
    randomized = gap1 * gap2 / (gap1 + gap2)
    optimum_group_probability = gap1 / (gap1 + gap2)
    assert gap1 * (1 - optimum_group_probability) == gap2 * optimum_group_probability == randomized
    # If p <= p*, the first affine lower bound is >= the bound. Otherwise
    # the second is >= it. This verifies the exact crossing; monotonicity is
    # the elementary argument for all p in [0,1], not a numerical grid test.
    assert 0 < optimum_group_probability < 1 and 0 < randomized < deterministic
    def number(value):
        return {'exact': str(value), 'display_only': float(value)}
    result = {'schema': 'hepta.ndu.cost-unobservability-minimax-regret-corollary.v1', 'status': 'PASS',
              'parent_audit_sha256': expected, 'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'witness': witness, 'partition': {'continuation': [1, 2, 3], 'terminal': [0, 4, 5]},
              'costs': [number(F(left['cost_raw'], 1 << 32)), number(F(right['cost_raw'], 1 << 32))],
              'context0_outside_continuation_regret_lower': number(gap1),
              'context1_inside_continuation_regret_lower': number(gap2),
              'deterministic_simultaneous_context_worst_regret_lower': number(deterministic),
              'randomized_simultaneous_context_worst_regret_lower': number(randomized),
              'minimizer_of_two_affine_lower_bounds_continuation_probability': number(optimum_group_probability),
              'this_probability_claimed_optimal_for_actual_environment': False,
              'scope': 'one fixed native State at two additional costs, every common law inside the qualified boxes, identical cost-independent first-action distribution',
              'root_average_regret_lower_claimed': False, 'market_performance_claimed': False,
              'new_model_forwards': 0, 'new_dynamic_programs': 0, 'new_parameter_edits': 0,
              'wall_seconds': time.perf_counter() - start}
    output = (json.dumps(result, sort_keys=True, indent=2) + '\n').encode()
    with (root / 'COST_OBSERVATION_COROLLARY_RESULT.json').open('xb') as stream:
        stream.write(output)
    print(json.dumps({'status': 'PASS', 'result_bytes': len(output), 'result_sha256': hashlib.sha256(output).hexdigest(),
                      'deterministic_lower': float(deterministic), 'randomized_lower': float(randomized),
                      'wall_seconds': result['wall_seconds']}))


if __name__ == '__main__':
    main()
