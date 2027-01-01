"""Exact arithmetic for an explicitly conditional, finite-model setup bound."""
from dataclasses import dataclass
from fractions import Fraction
import math


def rational(value):
    if type(value) is Fraction:
        return value
    if type(value) is int:
        return Fraction(value)
    if type(value) is float and math.isfinite(value):
        return Fraction.from_float(value)
    raise ValueError('a finite int, Fraction, or binary64 value is required')


@dataclass(frozen=True)
class Prefix:
    delta: Fraction
    rho: Fraction
    lam: Fraction

    def __post_init__(self):
        for name in ('delta', 'rho', 'lam'):
            object.__setattr__(self, name, rational(getattr(self, name)))
        if not (self.delta > 0 and self.rho > self.lam >= 0):
            raise ValueError('require delta > 0 and rho > lambda >= 0')

    @property
    def inverse_lipschitz(self):
        return 1 / (1 + self.delta * (self.rho - self.lam))


def require_comparable(candidate, baseline):
    """Reject metadata contradictions; this cannot prove semantic feasibility."""
    required = ('input', 'model', 'objective', 'cost_schema', 'state_map',
                'initial_generation_budget', 'horizon', 'legal_action_set',
                'common_setup_fee_ticks', 'prefix_profile')
    for item in (candidate, baseline):
        if any(item.get(name) is not True for name in (
                'setup_admitted', 'setup_completed', 'generation_completed',
                'feasible_in_common_generation_graph')):
            raise ValueError('successful common-model comparison not established')
        if any(name not in item or item[name] is None for name in required):
            raise ValueError('missing comparison binding')
    if any(candidate[name] != baseline[name] for name in required):
        raise ValueError('different declared comparison problems')


def setup_bound(prefix, gap, work, work_price_ticks, tick_scale,
                candidate_model_error=0, baseline_model_error=0):
    """Return exact conditional loss bound, without execution authority."""
    if (type(work) is not int or work < 0 or type(work_price_ticks) is not int
            or work_price_ticks < 0 or type(tick_scale) is not int or tick_scale <= 0):
        raise ValueError('invalid integer work or price contract')
    gap, ep, eb = map(rational, (gap, candidate_model_error, baseline_model_error))
    if min(gap, ep, eb) < 0:
        raise ValueError('negative control or model error bound')
    extra_fee = Fraction(work * work_price_ticks, tick_scale)
    loss = prefix.inverse_lipschitz * (gap + ep + eb + prefix.delta * extra_fee)
    return {'loss_upper': loss, 'advantage_lower': -loss,
            'extra_fee': extra_fee, 'control_gap': gap,
            'candidate_model_error': ep, 'baseline_model_error': eb,
            'inverse_lipschitz': prefix.inverse_lipschitz,
            'audit_model_error_allowance': prefix.inverse_lipschitz * (ep + eb)}


def combine_audit(bound, candidate_interval, baseline_interval,
                  audit_is_generation_model=False):
    """Intervals enclose complete values; true/model domain must be explicit."""
    if type(audit_is_generation_model) is not bool:
        raise ValueError('audit domain must be explicit')
    if len(candidate_interval) != 2 or len(baseline_interval) != 2:
        raise ValueError('two interval endpoints required')
    lp, up = map(rational, candidate_interval)
    lb, ub = map(rational, baseline_interval)
    if lp > up or lb > ub:
        raise ValueError('reversed interval')
    error = bound['audit_model_error_allowance'] if audit_is_generation_model else 0
    audit_lower, audit_upper = lp - ub - error, up - lb + error
    lower = max(audit_lower, bound['advantage_lower'])
    if lower > audit_upper:
        raise ValueError('analytic bound and audit intervals are inconsistent')
    return {'advantage_lower': lower, 'advantage_upper': audit_upper,
            'audit_only_lower': audit_lower,
            'conditional_lower_bound_is_positive': lower > 0}


def generation_gain_lower(prefix, generation_advantage_lower, extra_fee):
    """Signed common-prefix implication; useful only after assumptions hold."""
    net = rational(generation_advantage_lower) - prefix.delta * rational(extra_fee)
    if rational(extra_fee) < 0:
        raise ValueError('negative extra fee')
    divisor = 1 + prefix.delta * (prefix.rho + prefix.lam if net >= 0
                                  else prefix.rho - prefix.lam)
    return net / divisor


def rational_record(value):
    value = rational(value)
    return {'numerator': value.numerator, 'denominator': value.denominator}
