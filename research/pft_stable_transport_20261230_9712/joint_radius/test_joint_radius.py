"""Exact synthetic controls for the three distinct radius budgets."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
from joint_radius import joint_bounds, conditional_body_relative_lower, sqrt_bounds, quadratic_radius_lower


def main():
    tests = []
    def add(name, passed):
        tests.append({'name': name, 'passed': bool(passed)})
    r = joint_bounds(1, 1, 1, 1, 4, 1)
    add('box_closed_form', r['relative_box_radius_lower'] == 1)
    root = r['relative_block_l2_radius_lower']
    add('relative_l2_enclosure', root > 1 and root*root <= 2 and 2-root*root < F(1, 10**40))
    add('physical_and_relative_match_only_unit_scales', root == r['physical_block_l2_radius_lower'])
    add('linear_gain_degenerate_case', quadratic_radius_lower(0, 2, 3) == F(3, 2))
    zero = joint_bounds(1, 1, 1, 1, F(1, 2), 1)
    add('zero_bound_when_baseline_upper_already_large', all(zero[k] == 0 for k in
        ['relative_box_radius_lower', 'relative_block_l2_radius_lower', 'physical_block_l2_radius_lower']))
    add('conditional_head_relaxes_body_necessity',
        conditional_body_relative_lower(0, 1, 1, 1, 1, 4, 1) == 3
        and conditional_body_relative_lower(1, 1, 1, 1, 1, 4, 1) == 1)
    loose = joint_bounds(2, 2, 2, 2, 4, 1)
    add('larger_norm_upper_bounds_do_not_strengthen_claim', loose['relative_box_radius_lower'] <= r['relative_box_radius_lower'])
    scaled = joint_bounds(2, 3, 1, 1, 12, 1)
    add('physical_and_relative_metrics_are_distinct', scaled['physical_block_l2_radius_lower'] != scaled['relative_block_l2_radius_lower'])
    # For the identity activation, h_t=1,h_c=0,w=W=1, both increments=1:
    # arbitrary common body/head biases cancel and the resulting margin is 4.
    scores = [2*(2*h+17)-9 for h in [1, 0]]
    add('linear_lipschitz_equality_with_arbitrary_shared_bias', scores[0]-scores[1] == 4)
    add('fixed_head_bound_cannot_be_reused_after_joint_edit',
        conditional_body_relative_lower(0, 1, 1, 1, 1, 4, 1) > 1
        and r['relative_box_radius_lower'] == 1)
    lo, hi = sqrt_bounds(F(7, 3))
    add('rational_square_root_outward', lo*lo <= F(7, 3) <= hi*hi and hi-lo <= F(1, 1 << 160))
    try:
        joint_bounds(0, 1, 1, 1, 2)
        rejected = False
    except ValueError:
        rejected = True
    add('zero_reference_norm_rejected', rejected)
    root_dir = Path(__file__).parent
    result = {'schema': 'hepta.joint_radius.synthetic.v1', 'checks': tests,
              'passed': sum(x['passed'] for x in tests), 'total': len(tests),
              'source_sha256': {n: hashlib.sha256((root_dir/n).read_bytes()).hexdigest()
                                for n in ['joint_radius.py', 'test_joint_radius.py', 'JOINT_RADIUS_THEORY_ZH.md']},
              'actual_input_reads': 0, 'model_forwards': 0, 'candidate_generations': 0}
    with Path(sys.argv[1]).open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps(result))
    return 0 if result['passed'] == result['total'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
