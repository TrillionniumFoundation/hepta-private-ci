"""Two fixed scalar identities and three refusal checks; no solver."""
from fractions import Fraction as F
import core


def run():
    safe = ({F(-1): F(1, 4), F(1): F(3, 4)}, F(1))
    glob = ({F(-2): F(1, 50), F(1): F(49, 50)}, F(7))
    a, b = core.statistics(*safe), core.statistics(*glob)
    q = core.touching_ratio(a, b, F(21, 20))
    assert q == F(1, 8)
    candidate = core.statistics(*core.mixture(safe, glob, q))
    s = core.secant(a, b)
    assert candidate['risk'] == F(21, 20) and s['total_hinge_penalty'] == 19
    assert candidate['J'] == F(11, 40)
    assert core.crossing(F(-1, 3), F(2, 3))['zero'] == F(1, 3)
    rejected = 0
    for fn in (lambda: core.mixture(safe, glob, F(-1)),
               lambda: core.touching_ratio(a, a, F(21, 20)),
               lambda: core.distribution({F(1): F(2)})):
        try:
            fn()
        except ValueError:
            rejected += 1
    assert rejected == 3
    return {'fixed_scalar_identity_groups': 2, 'refusals': rejected,
            'new_model_DP_LP_calls': 0}
