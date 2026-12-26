"""Small artificial contracts only; never read a checkpoint, world or scientific matrix."""
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import hashlib, json, sys, time
from fresh_constraints import (choose_witness, constant_pass, variable_margin,
    q_block_signs, row_quantization_error, exact_new_point)
from full_value_gate import compare, aggregate


def run():
    rows = []
    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        rows.append(name)
    check('ordinary_compares_only_unsafe', choose_witness([0, 1, 2, 5], [1, 2], [9, 3, 3, 0, 0, 7]) == (1, [0, 5]))
    check('forced_compares_all_other_legal', choose_witness([0, 1, 2, 5], [1, 2], [9, 3, 3, 0, 0, 7], 2) == (2, [0, 1, 5]))
    try:
        choose_witness([0, 1], [1], [0]*6, 0)
    except ValueError:
        rejected = True
    else:
        rejected = False
    check('forced_unsafe_rejected', rejected)
    check('preferred_constant_zero_tie_allowed', constant_pass(0, 4, F(0)))
    check('lower_priority_constant_zero_tie_rejected', not constant_pass(5, 4, F(0)))
    check('negative_constant_rejected_even_with_priority', not constant_pass(0, 4, -F(1, 1 << 100)))
    check('strict_constant_tiny_positive_allowed_without_guard', constant_pass(5, 4, F(1, 1 << 100)))
    check('variable_margin_respects_first_index', variable_margin(2, 1) == F(1, 1 << 20) and variable_margin(1, 2) == 0)
    check('two_Q_blocks_have_opposite_sign', q_block_signs(3, 1) == {2: 1, 0: -1})
    check('terminal_has_no_Q_block', q_block_signs(4, 2) == {1: -1} and q_block_signs(0, 5) == {})
    check('domain_error_uses_both_changed_blocks', row_quantization_error(3, 1, [F(1), F(2), F(4)]) == 5)
    check('domain_error_omits_fixed_terminal', row_quantization_error(0, 2, [F(1), F(2), F(4)]) == 2)
    h = [F(1)]+[F(0)]*47+[F(1)]
    theta = [0.0]*196
    theta[0] = theta[49] = 1.0
    data = {'groups': {0: {'H_exact': h}}, 'rows': [
        {'row_index': 0, 'group_index': 0, 'witness': 1, 'competitor': 2,
         'constant_difference_exact': '0', 'has_Q': True, 'original_margin_exact': '0'},
        {'row_index': 1, 'group_index': 0, 'witness': 2, 'competitor': 1,
         'constant_difference_exact': '0', 'has_Q': True, 'original_margin_exact': str(F(1, 1 << 20))},
        {'row_index': 2, 'group_index': 0, 'witness': 0, 'competitor': 4,
         'constant_difference_exact': '0', 'has_Q': False},
        {'row_index': 3, 'group_index': 0, 'witness': 5, 'competitor': 4,
         'constant_difference_exact': '0', 'has_Q': False}]}
    cost = defaultdict(int)
    exact = exact_new_point(theta, data, cost)
    check('stored_exact_gate_zero_ties_and_strict_margin', exact['failed_row_indices'] == [1, 3])
    check('exact_3_forms_reused_per_group', cost['new_exact_group_linear_forms'] == 3 and cost['new_exact_comparisons_checked'] == 4)
    c = compare([F(-1, 9), F(0), F(2, 3)], [F(0)]*3, 1)
    check('hard_baseline_loss_cannot_hide_in_mean', c['negative'] == 1 and c['positive'] == 1 and c['zero'] == 1 and c['minimum_exact'] == '-1/9')
    a = aggregate([c, c])
    check('reporting_counts_and_root_zero_preserved', a['state_law_negative'] == 2 and a['root_zero'] == 2 and a['root_mean_exact'] == '0')
    return rows, dict(cost)


if __name__ == '__main__':
    start, cpu = time.monotonic(), time.process_time()
    rows, internal = run()
    source = Path(__file__).resolve().parent
    result = {'status': 'PASSED', 'artificial_cases': len(rows), 'case_names': rows,
              'artificial_new_exact_checker_invocations': 1, 'artificial_internal_counts': internal,
              'scientific_calls': 0, 'real_checkpoint_or_world_reads': 0, 'optimizer_calls': 0,
              'original_Actor_calls': 0, 'candidate_DAG_passes': 0,
              'sources': {n: hashlib.sha256((source/n).read_bytes()).hexdigest()
                          for n in ('test_extension.py', 'fresh_constraints.py', 'full_value_gate.py', 'load_saved_inputs.py', 'bound_io.py')},
              'wall_seconds': time.monotonic()-start, 'CPU_seconds': time.process_time()-cpu}
    raw = (json.dumps(result, sort_keys=True, indent=2)+'\n').encode()
    if len(sys.argv) == 2:
        with Path(sys.argv[1]).open('xb') as f:
            f.write(raw)
    else:
        raise SystemExit('one new output path required')
    print(raw.decode(), end='')
