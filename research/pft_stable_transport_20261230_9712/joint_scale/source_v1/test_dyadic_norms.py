"""Independent Fraction-per-element oracle, including IEEE edge cases."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import sys
import numpy as np
from dyadic_norms import squared_norm_fraction, sqrt_upper


def main(destination):
    cases = [np.array([0., -0., .5, -3.]),
             np.array([np.nextafter(0., 1.), np.finfo(float).tiny, 1e200]),
             np.array([np.nextafter(np.float32(0), np.float32(1)), -1e-20, 1e20], dtype=np.float32),
             np.arange(20., dtype=np.float64).reshape(4, 5)[:, ::2]]
    checks = []
    for i, a in enumerate(cases):
        expected = sum((F(float(v))**2 for v in a.reshape(-1)), F(0))
        actual = squared_norm_fraction(a)
        bound = sqrt_upper(actual)
        checks.extend([{'id': f'exact_dyadic_case_{i}', 'passed': actual == expected},
                       {'id': f'outward_sqrt_case_{i}', 'passed': bound*bound >= expected
                        and (bound == 0 or (bound-F(1, 1 << 128))**2 < expected)}])
    for name, a in [('nan', np.array([np.nan])), ('inf', np.array([np.inf])),
                    ('integer', np.array([1], dtype=np.int64))]:
        rejected = False
        try:
            squared_norm_fraction(a)
        except ValueError:
            rejected = True
        checks.append({'id': 'reject_'+name, 'passed': rejected})
    root = Path(__file__).resolve().parent
    identities = {n: hashlib.sha256((root/n).read_bytes()).hexdigest()
                  for n in ['dyadic_norms.py', 'test_dyadic_norms.py']}
    result = {'schema': 'hepta.dyadic_norm.synthetic.v1', 'checks': checks,
              'passed': sum(c['passed'] for c in checks), 'total': len(checks),
              'all_passed': all(c['passed'] for c in checks), 'source_sha256': identities,
              'actual_model_inputs_read': 0, 'model_forwards': 0}
    Path(destination).write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({'passed': result['passed'], 'total': result['total'], 'all_passed': result['all_passed']}))
    return 0 if result['all_passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1]))
