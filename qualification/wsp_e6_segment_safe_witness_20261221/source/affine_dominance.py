"""A sufficient exact-real obstruction for a closed affine head segment."""
from fractions import Fraction as F


def unsafe_dominates_allowed(scores0, scores1, lower, upper, allowed, unsafe):
    if not (F(0) <= lower <= upper <= F(1)):
        raise ValueError('closed original segment interval required')
    if not allowed or len(set(allowed)) != len(allowed) or unsafe in allowed:
        raise ValueError('nonempty unique allowed actions excluding the unsafe action required')
    if any(type(a) is not int or not 0 <= a < 6 for a in list(allowed)+[unsafe]):
        raise ValueError('six-action identities required')
    if set(scores0) != set(range(6)) or set(scores1) != set(range(6)):
        raise ValueError('all frozen affine scores required')
    if any(type(x) is not F for scores in (scores0,scores1) for x in scores.values()):
        raise ValueError('exact Fraction scores required')
    comparisons=[]
    for action in sorted(allowed):
        left=scores0[unsafe]-scores0[action]
        right=scores1[unsafe]-scores1[action]
        margins=[left+t*(right-left) for t in (lower,upper)]
        strict=unsafe > action
        good=all([x > 0 if strict else x >= 0 for x in margins])
        comparisons.append(dict(allowed_action=action,unsafe_action=unsafe,strict=strict,
            q0_margin_exact=str(left),e6_margin_exact=str(right),
            lower_margin_exact=str(margins[0]),upper_margin_exact=str(margins[1]),passed=good))
    return dict(excludes_every_allowed_winner=all(x['passed'] for x in comparisons),
                comparisons=comparisons,endpoint_comparisons=2*len(comparisons))
