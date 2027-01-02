"""Prepaid root-mixture risk bound to complete shared-drift observations.

This research consumer verifies mathematical records, not physical origin.
It reuses the two-environment filter and original physical risk primitives.
"""
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction

from bounded_risk_floor import bounded_risk_floor
from hold_budget import _binary64_cap, _round_toward_upper
from outward_decimal import Outward, encode, rational
from risk_projection import project_box_halfspace
from static_drift_filter import ObservedStaticDrift


class PosteriorHoldBudget:
    """One pending hold; complete observations; no replenishment or refund."""

    def __init__(self, model, resource_weights, resource_initial,
                 resource_budget, epsilon, root_delta, *, max_segments=256,
                 precision=100):
        if type(max_segments) is not int or not 1 <= max_segments <= 4096:
            raise ValueError('one to 4096 finite segments required')
        physical = deepcopy(model)
        observer = ObservedStaticDrift(physical, precision=precision)
        caps = tuple(_binary64_cap(x) for x in physical['caps'])
        n = len(caps)
        if (type(resource_weights) is not list or len(resource_weights) != n
                or any(type(w) is not int or not 0 <= w <= 1_000_000
                       for w in resource_weights)):
            raise ValueError('one bounded nonnegative integer resource weight per cell required')
        weights = resource_weights.copy()
        eps, delta = map(rational, (epsilon, root_delta))
        if not 0 <= eps <= 1 or delta < 0:
            raise ValueError('original epsilon and nonnegative root delta required')
        start = rational(physical['absolute_start'])
        end = rational(physical['absolute_deadline'])
        floors = []
        for theta in (0, 1):
            cells = []
            for i, state in enumerate(physical['initial_states']):
                kind = state['phase']
                cells.append(dict(
                    beta=physical['beta_by_environment'][theta][i],
                    diffusion=physical['diffusion'][i], reset=physical['reset'][i],
                    refractory=physical['refractory'][i], kind=kind,
                    coordinate=state['distance'] if kind == 'active' else state['age']))
            problem = dict(cells=cells, duration=end-start,
                           resource_weights=weights.copy(),
                           resource_initial=resource_initial,
                           resource_budget=resource_budget)
            floors.append(bounded_risk_floor(problem, list(caps), precision=precision))
        arithmetic = Outward(precision)
        prior = rational(physical['prior_one'])
        conditional = [tuple(Decimal(x) for x in row['risk_minimum']) for row in floors]
        mixed = arithmetic.probability(arithmetic.add(
            arithmetic.mul(arithmetic.point(1-prior), conditional[0]),
            arithmetic.mul(arithmetic.point(prior), conditional[1])))
        floor_hi = rational(mixed[1])
        if floor_hi > eps:
            raise ValueError('original mixed minimum-risk upper bound exceeds epsilon')
        self._observer, self._caps = observer, caps
        self._weights, self._initial, self._budget = weights, resource_initial, resource_budget
        self._start, self._deadline = start, end
        self._epsilon, self._delta = eps, delta
        self._initial_balance = eps-floor_hi
        self._balance = self._initial_balance
        self._issued, self._closed = 0, 0
        self._max_segments, self._pending = max_segments, None
        self._metric = tuple(1/(2*rational(d)) for d in physical['diffusion'])
        self._contract = dict(
            resource_weights=weights.copy(), resource_initial=resource_initial,
            resource_budget=resource_budget, epsilon_exact=str(eps),
            root_delta_exact=str(delta), minimum_risk_interval=encode(mixed),
            environment_minimum_risk_intervals=[row['risk_minimum'].copy() for row in floors],
            absolute_start_exact=str(start), absolute_deadline_exact=str(end),
            max_segments=max_segments, precision=precision,
            risk_semantics='original_root_mixture_probability',
            charge_semantics='conditional_expected_drift_prepayment')

    def snapshot(self):
        observation = self._observer.snapshot()
        observed_resource = self._initial+sum(
            w*s['future_count'] for w, s in zip(self._weights, observation['states']))
        return dict(
            root_contract=deepcopy(self._contract), observation=observation,
            balance_exact=str(self._balance), initial_balance_exact=str(self._initial_balance),
            prepaid_spent_exact=str(self._initial_balance-self._balance),
            issued_segments=self._issued, closed_segments=self._closed,
            pending=deepcopy(self._pending), observed_resource=observed_resource,
            observed_resource_exceeds_budget=observed_resource > self._budget,
            completed=observation['completed'] and self._pending is None,
            physical_observations_proved=False, physical_execution_observed=False,
            owner_writes=0)

    def prepare(self, latest_stop, nominal, allowance):
        """Use the current complete posterior, then prepay the maximum interval."""
        if self._pending is not None:
            raise ValueError('the pending hold must be closed with its observations first')
        if self._issued >= self._max_segments:
            raise ValueError('finite segment budget exhausted')
        end, limit = map(rational, (latest_stop, allowance))
        if not 0 <= limit <= self._balance:
            raise ValueError('allowance exceeds the non-replenishing balance')
        if type(nominal) is not list or len(nominal) != len(self._caps):
            raise ValueError('one finite nominal action per cell required')
        wanted = [rational(x) for x in nominal]
        planned = self._observer.planned_coefficients(end, self._weights)
        coefficients = [Fraction(x) for x in planned['coefficient_upper_exact']]
        bound = limit-sum((c*u for c, u in zip(coefficients, self._caps)), Fraction(0))
        projection = project_box_halfspace(
            wanted, [-u for u in self._caps], list(self._caps), list(self._metric),
            [-c for c in coefficients], bound)
        if projection['status'] != 'optimal':
            raise ArithmeticError('the zero-charge upper action was lost')
        stored = [_round_toward_upper(Fraction(a), u)
                  for a, u in zip(projection['action'], self._caps)]
        exact = [x[1] for x in stored]
        charge = sum((c*(u-v) for c, u, v in zip(coefficients, self._caps, exact)), Fraction(0))
        if not 0 <= charge <= limit <= self._balance:
            raise ArithmeticError('stored action violates the exact prepaid budget')
        row = dict(
            segment=self._issued, start_exact=planned['absolute_start_exact'],
            latest_stop_exact=str(end), action=[x[0] for x in stored],
            action_exact=[str(x) for x in exact], nominal_exact=[str(x) for x in wanted],
            allowance_exact=str(limit), charge_exact=str(charge),
            balance_before_exact=str(self._balance), balance_after_exact=str(self._balance-charge),
            planned_coefficients=planned, projection=projection,
            early_close_refund_exact='0',
            execution_semantics='constant while active; refractory gated; +U in observed gaps',
            physical_execution_observed=False, owner_writes=0)
        pending = deepcopy(row)
        self._balance -= charge
        self._issued += 1
        self._pending = pending
        return row

    def close(self, segment, absolute_stop, records_by_cell):
        """Consume complete observations using the stored action; never refund."""
        stop = rational(absolute_stop)
        if self._pending is None:
            raise ValueError('no pending hold')
        pending = self._pending
        if type(segment) is not int or segment != pending['segment']:
            raise ValueError('stale or mismatched segment identity')
        start, latest = Fraction(pending['start_exact']), Fraction(pending['latest_stop_exact'])
        if not start <= stop <= latest:
            raise ValueError('stop must lie within the prepaid maximum interval')
        observer = deepcopy(self._observer)
        if stop == start:
            if (type(records_by_cell) is not list or len(records_by_cell) != len(self._caps)
                    or any(type(rows) is not list or rows for rows in records_by_cell)):
                raise ValueError('a zero-time close requires one empty record list per cell')
            observation = None
        else:
            observation = observer.observe_held_window(
                stop, [Fraction(x) for x in pending['action_exact']], records_by_cell)
        result = dict(
            segment=segment, start_exact=str(start), stop_exact=str(stop),
            latest_stop_exact=str(latest), action_exact=pending['action_exact'].copy(),
            charge_exact=pending['charge_exact'], refund_exact='0',
            balance_exact=str(self._balance), early_stop=stop < latest,
            observation=observation, posterior=observer.snapshot()['posterior'],
            physical_observations_proved=False, physical_execution_observed=False,
            owner_writes=0)
        self._observer, self._pending = observer, None
        self._closed += 1
        return result

    def observe_upper_window(self, absolute_end, records_by_cell):
        """Advance a complete gap at +U; observation never replenishes balance."""
        if self._pending is not None:
            raise ValueError('a pending hold cannot be reclassified as an upper-action gap')
        end = rational(absolute_end)
        observer = deepcopy(self._observer)
        observation = observer.observe_held_window(end, list(self._caps), records_by_cell)
        result = dict(
            action_exact=[str(x) for x in self._caps], observation=observation,
            charge_exact='0', refund_exact='0', balance_exact=str(self._balance),
            physical_observations_proved=False, physical_execution_observed=False,
            owner_writes=0)
        self._observer = observer
        return result
