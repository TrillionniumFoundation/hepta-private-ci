"""Exact finite arithmetic for the original constructed example, with no model/data access."""
from fractions import Fraction as Q
from pathlib import Path
import json
import time

def main():
    start = time.perf_counter()
    # Encoding aliases two equally likely inputs. Full input selects different actions.
    p1, p2, c = Q(1, 4), Q(3, 4), Q(1, 2)
    full = (max(p1, c) + max(p2, c)) / 2
    encoded = max((p1 + p2) / 2, c)
    assert full == Q(5, 8) and encoded == Q(1, 2) and full > encoded
    rows = []
    for i in range(65):
        w = Q(i, 64)
        outcomes = (w, 1-w)
        assert sum(outcomes)/2 == Q(1, 2)
        rows.append({'w': str(w), 'outcomes': [str(v) for v in outcomes],
                     'mean': str(sum(outcomes)/2)})
    assert rows[32]['outcomes'] == ['1/2', '1/2']
    thresholds = []
    for cost in (Q(0), Q(1, 10), Q(1, 2), Q(3, 4)):
        adaptive_rhs, static_rhs = 1-cost, Q(1, 2)
        difference = adaptive_rhs-static_rhs
        assert (difference > 0) == (cost < Q(1, 2))
        assert (difference == 0) == (cost == Q(1, 2))
        thresholds.append({'cost': str(cost), 'adaptive_rhs': str(adaptive_rhs),
                           'optimal_static_rhs': str(static_rhs), 'difference': str(difference)})
    # In the no-new-information example, a static output already realizes the ceiling.
    assert 1-Q(1, 10) < 1
    result = {'schema': 'ndu.original-finite-information-example.v1', 'passed': True,
              'scope': 'exact arithmetic only; proof of continuum static optimality is in the document',
              'encoder_example': {'full_input_value': str(full), 'encoded_value': str(encoded),
                                  'gap': str(full-encoded)},
              'static_grid_checks': rows, 'adaptive_cost_thresholds': thresholds,
              'tanh_or_cubic_root_numerically_evaluated': False,
              'model_executions': 0, 'original_target_reads': 0,
              'wall_seconds': time.perf_counter()-start}
    (Path(__file__).parent/'RESULT.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({'passed': True, 'exact_static_checks': len(rows),
                      'exact_cost_checks': len(thresholds), 'encoder_gap': str(full-encoded),
                      'model_executions': 0, 'original_target_reads': 0}))

if __name__ == '__main__':
    main()
