"""Small analytic fixtures and complete-field tampering controls, not model fits."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json
import sys
import numpy as np
import joint_scale_core as core
from reference import one_row_construct as ref


def main(output):
    checks = []
    def check(name, value):
        checks.append({'id': name, 'passed': bool(value)})
    h = np.array([[[1., 0., .25], [0., 1., -.5]]])
    z = np.array([[[-.25, .75], [.5, -.75]]])
    c, target, w = np.array([[.2, -.1]]), np.array([[.8, -.4]]), np.array([.5, -.25])
    db, dh, a, r = core.construct(h, z, c, target, w)
    s = r['scalar']['head_scale_binary64']
    actual_z = z.reshape(2, 2)+h.reshape(2, 3) @ db.T
    actual_score = ref.gelu(actual_z) @ (w+dh)+c.reshape(-1)
    check('head_scaling_consistency', np.max(np.abs(w+dh-s*w)) < 1e-14)
    check('all_admitted_positive_activations', np.all(a['Y'] >= 5.5))
    check('preactivation_reconstructed', np.max(np.abs(actual_z-a['Z_star'])) < 1e-12)
    check('target_group_gauge_equation', np.ptp(actual_score-target.reshape(-1)) < 1e-11)
    check('finite_single_scale_at_least_one', np.isfinite(s) and s >= 1)
    ex = r['scalar']['exact_rationals']
    rat = lambda name: F(int(ex[name]['numerator']), int(ex[name]['denominator']))
    check('represented_scale_inverse_recorded_exactly', rat('real_inverse_of_stored_scale') == 1/F(s))
    check('rounded_scalar_gap_nonnegative', rat('rounded_scale_envelope_gap_upper') >= 0)
    energy = float(np.sum(db*db)+np.sum(dh*dh))
    check('toy_real_energy_below_declared_envelope', energy <= float(rat('upper_envelope_at_binary64_u'))+1e-12)
    for name, changed in [('rank_deficient', {'h': np.zeros_like(h)}),
                          ('zero_coefficient', {'w': np.array([0., 1.])}),
                          ('nonfinite', {'c': np.array([[np.nan, 1.]])}),
                          ('unfrozen_floor', {'admission_floor': 6.})]:
        kw = dict(h=h, z0=z, c=c, targets=target, w=w)
        kw.update(changed)
        rejected = False
        try:
            core.construct(**kw)
        except (ValueError, ArithmeticError):
            rejected = True
        check('reject_'+name, rejected)
    old = {name: np.zeros((1,), dtype=np.float32) for name in core.base.PARAMETERS}
    old.update(base_w1=np.zeros((6, 6), dtype=np.float32), base_w3=np.zeros(6, dtype=np.float32))
    new = {name: value.copy() for name, value in old.items()}
    new['base_w1'][4] = 1.; new['base_w3'][4:] = [.2, -.2]
    bound = core.parameter_binding(old, new, new['base_w1'], new['base_w3'], np.array([4, 5]))
    check('all_ten_expected_parameter_fields_bound', bound['all_fields_match_expected'] and len(bound['fields']) == 10)
    check('unselected_body_and_head_unchanged', bound['unselected_body_rows_bitwise_unchanged'] and bound['unselected_head_coefficients_bitwise_unchanged'])
    bad = dict(new, base_b3=np.ones(1, dtype=np.float32))
    check('detect_bias_tamper', not core.parameter_binding(old, bad, new['base_w1'], new['base_w3'], np.array([4, 5]))['all_fields_match_expected'])
    bad = {name: value.copy() for name, value in new.items()}; bad['base_w3'][0] = 1.
    check('detect_unselected_head_tamper', not core.parameter_binding(old, bad, new['base_w1'], bad['base_w3'], np.array([4, 5]))['unselected_head_coefficients_bitwise_unchanged'])
    root = Path(__file__).resolve().parent
    names = ['joint_scale_core.py', 'joint_scale.py', 'dyadic_norms.py', 'column_shift_core.py',
             'reference/one_row_construct.py', 'test_joint_scale_core.py']
    result = {'schema': 'hepta.joint_scale_core.synthetic.v1', 'checks': checks,
              'passed': sum(x['passed'] for x in checks), 'total': len(checks),
              'all_passed': all(x['passed'] for x in checks),
              'source_sha256': {n: hashlib.sha256((root/n).read_bytes()).hexdigest() for n in names},
              'actual_model_inputs_read': 0, 'pretrained_model_forwards': 0,
              'scope': 'toy GELU equations and field integrity; no actual sample fitting'}
    Path(output).write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({k: result[k] for k in ['passed', 'total', 'all_passed']}))
    return 0 if result['all_passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1]))
