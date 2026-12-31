"""Exact rational necessary condition for an ideal real-arithmetic row edit.

One pair is selected numerically, then recomputed from stored binary floats
as exact rationals. The conclusion is not about floating-point execution or
full-model infeasibility.
"""
from fractions import Fraction
import math
import numpy as np


def rational(value):
    return Fraction.from_float(float(value))


def necessary_row_budget(features, labels, base, parent_a, parent_b,
                         norm_cap, margin=.01, tolerance=1e-5):
    values = [np.asarray(x) for x in (features, base, parent_a, parent_b)]
    if any(x.dtype != np.float32 or not np.isfinite(x).all() for x in values):
        raise ValueError('Exact observation check requires stored finite float32 arrays')
    h, wb, pa, pb = values
    if h.ndim != 3:
        raise ValueError('Expected sample/choice/width feature tensor')
    y = np.asarray(labels)
    n, classes, width = h.shape
    if (wb.shape != (1, width) or pa.shape != wb.shape or pb.shape != (1, 1)
            or y.shape != (n,) or y.dtype.kind not in 'iu' or np.any(y < 0)
            or np.any(y >= classes) or classes < 2 or n < 1):
        raise ValueError('Invalid scorer constraint shape')
    if any(not math.isfinite(x) or x < 0 for x in (norm_cap, margin, tolerance)) or margin <= tolerance:
        raise ValueError('Invalid scalar margin or norm budget')
    real_parent = wb.astype(float)[0] + float(pb[0, 0])*pa.astype(float)[0]
    pairs = [(i, int(y[i]), j) for i in range(n) for j in range(classes) if j != y[i]]
    d = np.array([h[i, target].astype(float)-h[i, rival] for i, target, rival in pairs])
    b = margin-tolerance-d @ real_parent
    norms = np.array([math.hypot(*row) for row in d])
    index = int(np.argmax(b-norm_cap*norms))
    i, target, rival = pairs[index]
    dr = [rational(a)-rational(c) for a, c in zip(h[i, target], h[i, rival])]
    wr = [rational(a)+rational(pb[0, 0])*rational(c) for a, c in zip(wb[0], pa[0])]
    br = rational(margin)-rational(tolerance)-sum((a*c for a, c in zip(dr, wr)), Fraction(0))
    norm_squared = sum((a*a for a in dr), Fraction(0))
    gap = br**2-rational(norm_cap)**2*norm_squared
    lower = float(br)/math.sqrt(float(norm_squared)) if norm_squared > 0 else None
    return {
        'scope': 'ideal real row; mathematical adapter norm, without protection; not FP32 execution',
        'exact_binary_rational_comparison': True,
        'selected_sample_index': i, 'target_class': target, 'competing_class': rival,
        'residual_is_positive': br > 0, 'exact_squared_gap_is_positive': gap > 0,
        'row_budget_obstructed_in_stated_scope': br > 0 and gap > 0,
        'exact_squared_gap_numerator': str(gap.numerator),
        'exact_squared_gap_denominator': str(gap.denominator),
        'required_norm_lower_bound_display': lower, 'declared_norm_cap': norm_cap,
        'proof': 'D delta >= b and ||delta|| <= rho imply b <= rho ||D|| by Cauchy-Schwarz',
        'full_model_impossible_claim': False, 'numerical_pair_selection_exhaustive': False,
    }
