"""Fixed finite-word repair of a saved proposal; no optimization or model calls."""
from fractions import Fraction
import math

from exact_projection import Arithmetic, qualify

ALPHAS = (1.0, 1.0 - 2.0**-40, 0.5, 0.0)


def repair_saved(problem, proposal):
    original = qualify(problem, proposal, Arithmetic())
    if not original['zero_feasible'] or not original['dual_nonnegative']:
        raise ValueError('zero-feasible problem and original nonnegative dual required')

    def radius_ok(check):
        return Fraction(check['actual_point_norm_squared']) <= Fraction(check['radius_reference_norm_squared'])

    if original['exact_linear_feasible'] and radius_ok(original):
        return dict(mode='REUSE_EXACT_FEASIBLE_WORDS', selected_index=None,
                    selected_proposal=proposal, selected_exact=original,
                    zero_fallback=all(float.fromhex(v) == 0.0 for v in proposal['point']),
                    records=[], new_projections=0, exact_qualifications=1)
    points = [float.fromhex(v) for v in proposal['point']]
    records = []
    for ordinal, alpha in enumerate(ALPHAS):
        values = [0.0 if alpha == 0.0 else alpha*x for x in points]
        if not all(math.isfinite(v) for v in values):
            raise ArithmeticError('nonfinite repaired coordinate')
        candidate = dict(proposal, point=[v.hex() for v in values],
                         status='FIXED_WORD_REPAIR_REQUIRES_EXACT_CHECK')
        check = qualify(problem, candidate, Arithmetic())
        valid = check['exact_linear_feasible'] and radius_ok(check)
        if check['dual_lower_bound'] != original['dual_lower_bound']:
            raise AssertionError('unchanged saved dual lower bound')
        records.append(dict(index=ordinal, alpha_hex=alpha.hex(), proposal=candidate,
                            exact=check, radius_passed=radius_ok(check), selectable=valid))
    feasible = [r for r in records if r['selectable']]
    if not feasible:
        raise AssertionError('canonical zero must remain feasible and inside radius')
    chosen = min(feasible, key=lambda r: (Fraction(r['exact']['objective']), r['index']))
    return dict(mode='FIXED_AXIS_WORD_REPAIR', selected_index=chosen['index'],
                selected_proposal=chosen['proposal'], selected_exact=chosen['exact'],
                zero_fallback=all(float.fromhex(v) == 0.0 for v in chosen['proposal']['point']),
                records=records, new_projections=0, exact_qualifications=5)
