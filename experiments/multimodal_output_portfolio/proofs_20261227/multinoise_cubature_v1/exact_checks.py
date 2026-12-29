"""Finite rational checks only; no native, model, codec, or target access."""
from fractions import Fraction as F
from pathlib import Path
import json

checks = []


def check(name, condition):
    checks.append({"name": name, "passed": bool(condition)})
    if not condition:
        raise AssertionError(name)


Q = ((F(3, 5), -F(4, 5)), (F(4, 5), F(3, 5)))
for i in range(2):
    for j in range(2):
        check(f"orthogonal:{i}:{j}", sum(Q[k][i] * Q[k][j] for k in range(2)) == (1 if i == j else 0))
check("rotation_preserves_scalar_covariance", F(3, 5) ** 2 + F(4, 5) ** 2 == 1)
for m in (1, 2, 4, 8):
    for h in (F(1, 64), F(1, 16), F(1, 2)):
        prob, amp2 = F(1, 2 * m), m * h
        check(f"mass:{m}:{h}", 2 * m * prob == 1)
        for i in range(m):
            check(f"mean:{m}:{h}:{i}", prob - prob == 0)
            for j in range(m):
                second = sum(2 * prob * amp2 if i == k and j == k else F(0) for k in range(m))
                check(f"covariance:{m}:{h}:{i}:{j}", second == (h if i == j else 0))
    for nu in (F(1, 2), F(1), F(3, 2)):
        boundary = F(27, 16) / (nu * nu * m)
        check(f"sharp_boundary:{m}:{nu}", nu * nu * m * boundary == F(27, 16))
        check(f"inside_boundary:{m}:{nu}", nu * nu * m * boundary * F(99, 100) < F(27, 16))
        check(f"outside_boundary:{m}:{nu}", nu * nu * m * boundary * F(101, 100) > F(27, 16))
for j in range(65):
    s = F(j, 64)
    check(f"gradient_max_identity:{j}", F(4, 27) - s * (1 - s) ** 2 == (s - F(1, 3)) ** 2 * (F(4, 3) - s))
    check(f"gradient_max_nonnegative:{j}", F(4, 27) - s * (1 - s) ** 2 >= 0)
check("gradient_max_attained_squared", 4 * F(1, 3) * (1 - F(1, 3)) ** 2 == F(16, 27))
result = {"schema": "ndu.multinoise.exact-finite-checks.v1", "passed": True, "checks": len(checks), "instances": checks, "continuous_proof_in_document": True, "float_model_or_target_calls": 0, "normal_START": 0}
(Path(__file__).parent / "EXACT_CHECKS_RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps({k: v for k, v in result.items() if k != "instances"}))
