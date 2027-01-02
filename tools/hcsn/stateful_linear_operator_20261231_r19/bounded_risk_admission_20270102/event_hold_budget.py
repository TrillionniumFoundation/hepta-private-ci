"""Prepaid bounded holds ending at observed stopping times.

The caller enforces actual stopping times, active/refractory gating and +U
outside the admitted holds. This research ledger does not observe a clock or
execute an owner action. An early close never refunds the prepaid risk charge.
"""
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction

from bounded_risk_floor import bounded_risk_floor
from hold_budget import _binary64_cap, _round_toward_upper, gradient_integral
from outward_decimal import rational
from risk_projection import project_box_halfspace


class EventHoldBudget:
    """Sequential research ledger; one pending hold and a finite root budget."""

    def __init__(self, problem, caps, epsilon, root_start, root_delta,
                 *, max_segments=256, precision=100):
        if type(max_segments) is not int or not 1 <= max_segments <= 4096:
            raise ValueError('one to 4096 segments required')
        if type(caps) is not list:
            raise ValueError('a list of exact executable caps is required')
        limits = tuple(_binary64_cap(x) for x in caps)
        eps, start, delta = map(rational, (epsilon, root_start, root_delta))
        if not 0 <= eps <= 1 or delta < 0:
            raise ValueError('original epsilon and nonnegative root delta required')
        physical = deepcopy(problem)
        floor = bounded_risk_floor(physical, list(limits), precision=precision)
        duration = rational(physical['duration'])
        floor_hi = rational(Decimal(floor['risk_minimum'][1]))
        if floor_hi > eps:
            raise ValueError('minimum-risk upper bound exceeds original epsilon')
        self._physical, self._caps = physical, limits
        self._precision, self._max_segments = precision, max_segments
        self._start, self._end, self._cursor = start, start + duration, start
        self._initial_balance = eps - floor_hi
        self._balance, self._issued, self._closed = self._initial_balance, 0, 0
        self._pending = None
        self._contract = dict(
            cells=[dict(kind=c['kind'], **{k: str(rational(c[k])) for k in
                   ('beta', 'diffusion', 'reset', 'refractory', 'coordinate')})
                   for c in physical['cells']],
            duration_exact=str(duration), root_start_exact=str(start),
            deadline_exact=str(self._end), caps_exact=[str(x) for x in limits],
            resource_weights=physical['resource_weights'].copy(),
            resource_initial=physical['resource_initial'],
            resource_budget=physical['resource_budget'], epsilon_exact=str(eps),
            root_delta_exact=str(delta), precision=precision,
            max_segments=max_segments, minimum_risk_interval=floor['risk_minimum'].copy())

    def snapshot(self):
        return dict(root_contract=deepcopy(self._contract),
                    cursor_exact=str(self._cursor), balance_exact=str(self._balance),
                    initial_balance_exact=str(self._initial_balance),
                    prepaid_spent_exact=str(self._initial_balance - self._balance),
                    issued_segments=self._issued, closed_segments=self._closed,
                    pending=deepcopy(self._pending), completed=self._cursor == self._end,
                    physical_execution_observed=False, owner_writes=0)

    def prepare(self, absolute_start, latest_stop, nominal, allowance):
        """Project, round and debit the full promised maximum interval atomically."""
        now, end, limit = map(rational, (absolute_start, latest_stop, allowance))
        if self._pending is not None:
            raise ValueError('the previous hold must be closed first')
        if self._cursor == self._end or self._issued >= self._max_segments:
            raise ValueError('root deadline or finite segment budget reached')
        if now < self._cursor or not now < end <= self._end:
            raise ValueError('start cannot precede the cursor and maximum end must advance')
        if not 0 <= limit <= self._balance:
            raise ValueError('allowance exceeds the non-replenishing balance')
        if type(nominal) is not list or len(nominal) != len(self._caps):
            raise ValueError('one finite nominal action per cell required')
        wanted = [rational(x) for x in nominal]
        rows = [gradient_integral(
            c['beta'], c['diffusion'], c['reset'], c['refractory'], u,
            self._end - self._start, self._end - now, self._end - end,
            resource_weight=w, precision=self._precision)
            for c, u, w in zip(self._physical['cells'], self._caps,
                               self._physical['resource_weights'])]
        coefficients = [rational(Decimal(r['interval'][1])) for r in rows]
        bound = limit - sum((c*u for c, u in zip(coefficients, self._caps)), Fraction(0))
        metric = [1/(2*rational(c['diffusion'])) for c in self._physical['cells']]
        projection = project_box_halfspace(wanted, [-u for u in self._caps],
            list(self._caps), metric, [-c for c in coefficients], bound)
        if projection['status'] != 'optimal':
            raise ArithmeticError('zero-charge upper action was lost')
        stored = [_round_toward_upper(Fraction(a), u)
                  for a, u in zip(projection['action'], self._caps)]
        exact = [x[1] for x in stored]
        charge = sum((c*(u-a) for c, u, a in zip(coefficients, self._caps, exact)), Fraction(0))
        if not 0 <= charge <= limit <= self._balance:
            raise ArithmeticError('stored action violates the exact prepaid budget')
        row = dict(segment=self._issued, start_exact=str(now), latest_stop_exact=str(end),
                   action=[x[0] for x in stored], action_exact=[str(x) for x in exact],
                   nominal_exact=[str(x) for x in wanted], allowance_exact=str(limit),
                   coefficient_upper_exact=[str(c) for c in coefficients],
                   charge_exact=str(charge), balance_before_exact=str(self._balance),
                   balance_after_exact=str(self._balance-charge), projection=projection,
                   execution_semantics='constant while active until close; gate off refractory; +U outside',
                   early_close_refund_exact='0', physical_execution_observed=False, owner_writes=0)
        self._balance -= charge
        self._issued += 1
        self._cursor = now
        self._pending = deepcopy(row)
        return deepcopy(row)

    def close(self, segment, absolute_stop):
        """Close within the prepaid interval, including no-actuation close; no refund."""
        stop = rational(absolute_stop)
        if self._pending is None:
            raise ValueError('no pending hold')
        row = self._pending
        if type(segment) is not int or segment != row['segment']:
            raise ValueError('stale or mismatched segment identity')
        if not Fraction(row['start_exact']) <= stop <= Fraction(row['latest_stop_exact']):
            raise ValueError('stop must lie within the prepaid maximum interval')
        result = dict(segment=segment, start_exact=row['start_exact'], stop_exact=str(stop),
                      latest_stop_exact=row['latest_stop_exact'], charge_exact=row['charge_exact'],
                      refund_exact='0', balance_exact=str(self._balance),
                      early_stop=stop < Fraction(row['latest_stop_exact']),
                      physical_execution_observed=False, owner_writes=0)
        self._cursor, self._pending = stop, None
        self._closed += 1
        return result
