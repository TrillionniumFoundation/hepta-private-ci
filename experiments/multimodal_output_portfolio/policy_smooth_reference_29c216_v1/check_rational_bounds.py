"""Exact rational checks for displayed analytic inequalities; no model calls."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parent
source = Path(__file__).read_bytes()
proof = (root / 'PROOF_ZH.md').read_bytes()
d = F(271, 50)
a = F(209, 200)
D1 = F(9, 2)
D2 = F(6)
checks = {
    'logit_gradient_squared': d*d*11/16 < D1*D1,
    'logit_hessian_squared': d*d*121/108 < D2*D2,
    'inverse_derivative': 1/a < 1,
    'inverse_second_derivative': F(3, 16)/a**3 < F(1, 6),
    'positive_inverse_domain': F(49, 100)*F(10, 11)**2-F(2, 1000)*(1+F(10, 11)) > 0,
    'node_gradient_squared': 2*D1*D1/16 < F(8, 5)**2,
    'external_hessian': (2*D2+9*D1*D1)/4 == F(777, 16) < 50,
    'first_node_hessian': (D2+F(3, 2)*D1*D1)/4 == F(291, 32) < 10,
    'second_node_hessian': 10+F(1, 6)*F(8, 5)**2+(6+(F(9, 2)+F(32, 5))**2+F(81, 8))/4 == F(21197, 480) < 45,
    'global_ndu_hessian': 45+4*F(16, 5)**2 == F(2149, 25) < 90,
}
result = {
    'schema': 'ndu.smooth-reference.rational-check.v1',
    'passed': all(checks.values()), 'checks': checks,
    'source_sha256': hashlib.sha256(source).hexdigest(),
    'proof_sha256': hashlib.sha256(proof).hexdigest(),
    'scope': 'Exact rational inequalities in a symbolic proof only',
    'new_model_forward_gradient_FD_DP_native_H_calls': 0,
    'actual_binary64_uniform_error_bound_proved': False,
}
with (root / 'RATIONAL_CHECK.json').open('x') as f:
    json.dump(result, f, indent=2)
    f.write('\n')
print(json.dumps({'passed': result['passed'], 'checks': len(checks)}))
raise SystemExit(0 if result['passed'] else 1)
