"""Exact small controls: algebraic equivalence, conflicts, and byte accounting."""
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import random
import sys
import time
from compressed_token_margin import compile_constraints, compressed_slacks, dot
from compressed_token_margin import full_vocabulary_slacks, summary_array_bytes


def main():
    started = time.perf_counter()
    checks = []

    def check(name, value, **details):
        checks.append({'name': name, 'passed': bool(value), **details})

    h = [[1, 0], [0, 1], [1, 1]]
    logits = [[F(i-j, 4) for j in range(5)] for i in range(3)]
    targets, edited = [1, 3, 1], [1, 3]
    compiled = compile_constraints(h, logits, targets, edited, F(1, 2))
    equivalent = True
    for values in itertools.product([-1, 0, 1], repeat=4):
        update = [values[:2], values[2:]]
        small = compressed_slacks(compiled, update)
        full = full_vocabulary_slacks(h, logits, targets, edited, update, F(1, 2))
        equivalent &= all(min(small[2*i:2*i+2]) == min(full[i]) for i in range(3))
        equivalent &= (all(x >= 0 for x in small) == all(x >= 0 for row in full for x in row))
    check('proper_subset_exact_slack_and_feasibility', equivalent, update_assignments=81, observations=3)
    check('constraint_count', len(compiled['matrix']) == 6 and compiled['constraints_per_observation'] == 2)
    check('repeated_target_uses_shared_physical_row', len(compiled['matrix'][0]) == 4)
    rng = random.Random(41973)
    full_set = list(range(5))
    compiled_full = compile_constraints(h, logits, targets, full_set, F(1, 2))
    full_ok = True
    for _ in range(20):
        update = [[F(rng.randrange(-8, 9), 4) for _ in range(2)] for _ in full_set]
        small = compressed_slacks(compiled_full, update)
        full = full_vocabulary_slacks(h, logits, targets, full_set, update, F(1, 2))
        full_ok &= all(min(small[4*i:4*i+4]) == min(full[i]) for i in range(3))
    check('whole_vocabulary_has_no_outside_constraint', full_ok and compiled_full['constraints_per_observation'] == 4,
          update_assignments=20)
    single = compile_constraints([[1]], [[0, 0, 0]], [1], [1], 1)
    check('single_edited_token', compressed_slacks(single, [[1]]) == [0])
    for name, bad_h, bad_logits, bad_targets, bad_update in [
            ('observation_length', [[1], [1]], [[0, 0]], [1, 1], [[1]]),
            ('update_width', [[1]], [[0, 0]], [1], [[1, 2]])]:
        try:
            full_vocabulary_slacks(bad_h, bad_logits, bad_targets, [1], bad_update, 1)
            rejected = False
        except ValueError:
            rejected = True
        check('full_oracle_'+name+'_rejected', rejected)
    for name, tokens, ts, margin in [('duplicate_token', [1, 1], [1], 1),
                                    ('uncovered_target', [0], [1], 1),
                                    ('zero_margin', [1], [1], 0)]:
        try:
            compile_constraints([[1]], [[0, 0]], ts, tokens, margin)
            rejected = False
        except ValueError:
            rejected = True
        check(name+'_rejected', rejected)
    conflict = compile_constraints([[1], [1]], [[0, 0], [0, 0]], [0, 1], [0, 1], 1)
    check('opposite_targets_exact_infeasibility_witness',
          all(sum(row[j] for row in conflict['matrix']) == 0 for j in range(2))
          and sum(conflict['rhs']) == 2)
    local_a, local_b = [0, 1], [1, 0]
    merged = [x+y for x, y in zip(local_a, local_b)]
    check('local_protection_does_not_imply_merged_protection',
          dot([1, 0], local_a) == dot([0, 1], local_b) == 0
          and dot([1, 0], merged) == dot([0, 1], merged) == 1)
    deficient = compile_constraints([[1], [1]], [[0, 0], [0, 0]], [1, 1], [1], 1)
    check('rank_deficient_system_can_still_satisfy_margins', compressed_slacks(deficient, [[1]]) == [0, 0],
          incompatible_prescribed_scores=[1, 2])
    check('nonorthogonal_coordinates_need_physical_metric', dot([2, 0], [2, 0]) == 4 and dot([1, 0], [1, 0]) == 1)
    size = summary_array_bytes(12, 128, 3, 50304)
    check('declared_payload_arithmetic', size['full_logit_array_bytes'] == 2414592
          and size['summary_array_bytes'] == 6384 and size['physical_sparse_update_bytes'] == 1536)
    root = Path(__file__).parent
    value = {'schema': 'hepta.sparse_head.constraints.controls.v1', 'checks': checks,
             'passed': sum(c['passed'] for c in checks), 'total': len(checks),
             'exact_arithmetic': 'integers and Fraction; no model or numerical solver',
             'array_layout_example': size, 'wall_seconds': time.perf_counter()-started,
             'source_sha256': {n: hashlib.sha256((root/n).read_bytes()).hexdigest()
                               for n in ['compressed_token_margin.py', Path(__file__).name,
                                         'SPARSE_VOCABULARY_AND_MERGE_ZH.md']},
             'real_model_reads': 0, 'native_forwards': 0, 'network_measurements': 0,
             'scope': 'Finite algebraic controls and hypothetical array sizes; no actual model or distributed speed claim.'}
    with Path(sys.argv[1]).open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')
    print(json.dumps(value))
    return 0 if value['passed'] == value['total'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
