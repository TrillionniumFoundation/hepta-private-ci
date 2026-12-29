"""Joint target/token moment intervals and exact simplex lower envelopes."""
from fractions import Fraction as F
from interval_core import Interval, point, fraction
from model_contract import VISIBLE, MISSING
from simplex_lp import maximize


def square(engine, value):
    engine.enter('square')
    low = 0 if value.lo <= 0 <= value.hi else min(value.lo**2, value.hi**2)
    return engine.leave('square', engine.rounded(low, max(value.lo**2, value.hi**2)))


def mse_interval(engine, context, target, pixels):
    visible = (square(engine, point(fraction(context.observed[j]-target[j]))) for j in VISIBLE)
    missing = (square(engine, engine.sub(p, point(target[j])))
               for j, p in zip(MISSING, pixels))
    total = engine.add(engine.sum(visible), engine.sum(missing))
    return engine.clip(engine.div(total, point(64)), 0, 1)


def terminal_bounds(engine, context, outputs, chi, need_upper):
    if not 0 < chi.lo <= chi.hi < 1:
        raise ArithmeticError('Token payoff factor enclosure must stay strictly within(0,1)')
    rows, lows, all_intervals = [], [], []
    for alpha, label, target in zip(context.alpha, context.labels, context.targets):
        mse = mse_interval(engine, context, target, outputs['missing_pixels'])
        exponent = engine.mul(point(-2), engine.sub(point(1), mse))
        factor = engine.exp(exponent if need_upper else point(exponent.lo))
        weighted = engine.mul(point(alpha), factor)
        lows.append(weighted.lo)
        token_factor = engine.sub(point(1), engine.mul(chi, outputs['token'][label]))
        if engine.journal is not None:
            engine.journal('joint_atom_factor_returned', alpha=alpha, label=label, mse=mse,
                           image_factor=factor, weighted=weighted, token_factor=token_factor)
        if token_factor.lo <= 0:
            raise ArithmeticError('Outward token payoff factor lost strict positivity')
        complete = engine.mul(weighted, token_factor) if need_upper else None
        if complete is not None:
            all_intervals.append(complete)
        row = {'alpha': alpha, 'label': label, 'mse': mse,
                     'image_exponential': factor, 'weighted_lower': weighted.lo,
                     'token_factor': token_factor, 'complete_moment': complete}
        if engine.journal is not None:
            engine.journal('joint_atom_returned', **row)
        rows.append(row)
    coefficients = tuple(fraction(sum((a for a, label in zip(lows, context.labels)
        if label == j), F(0))) for j in range(10))
    engine.enter('simplex_maximize')
    if engine.journal is not None:
        engine.journal('simplex_started', coefficients=coefficients, token_boxes=outputs['token'])
    witness = maximize(coefficients, tuple(p.lo for p in outputs['token']),
                        tuple(p.hi for p in outputs['token']))
    engine.leave('simplex_maximize', point(witness['maximum']))
    if engine.journal is not None:
        engine.journal('simplex_returned', witness=witness)
    lower = fraction(sum(lows, F(0))-chi.hi*witness['maximum'])
    if lower <= 0:
        raise ArithmeticError('Joint lower envelope must be strictly positive')
    root_interval = engine.sum(all_intervals) if need_upper else None
    if root_interval is not None and lower > root_interval.hi:
        raise ArithmeticError('Joint lower envelope exceeds its direct upper enclosure')
    return {'lower': lower, 'direct_interval': root_interval,
            'joint_atoms': tuple(rows), 'simplex': witness}
