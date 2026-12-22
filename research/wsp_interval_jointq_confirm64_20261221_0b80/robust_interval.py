"""Allowed-input interval certificate; no Actor, DP, RNG or evaluation law."""
from fractions import Fraction as F
from functools import lru_cache
import math
import numpy as np

DYADIC = 1 << 128
U = F(1, 1 << 53)
ERROR_UPPER = F(25962099484088433367995814956404908353,
                170141183460469231731687303715884105728)

def down(x):
    return F((x.numerator*DYADIC)//x.denominator, DYADIC)

def up(x):
    return F(-((-x.numerator*DYADIC)//x.denominator), DYADIC)

def float_down(x):
    y = float(x)
    while F(y) > x:
        y = math.nextafter(y, -math.inf)
    return y

def float_up(x):
    y = float(x)
    while F(y) < x:
        y = math.nextafter(y, math.inf)
    return y

DOT_UP = float_up((1+U)**66)
DOT_DOWN = float_down((1-U)**66)

def outward_positive(raw, lower):
    # No artificial subnormal padding at a provably exact structural zero.
    if not np.isfinite(raw).all() or np.any(raw < 0):
        raise ArithmeticError('nonnegative finite endpoint')
    moved = np.zeros_like(raw)
    positive = raw > 0.
    moved[positive] = np.nextafter(raw[positive], -np.inf if lower else np.inf)
    return moved

def dot_bound(vector, matrix, lower):
    raw = np.sum(vector[:, None]*matrix, axis=0, dtype=np.float64)
    return outward_positive(raw/(DOT_UP if lower else DOT_DOWN), lower)

def sum_bound(vector, lower):
    raw = float(np.sum(vector, dtype=np.float64))
    if raw == 0.:
        return F(0)
    quotient = raw/(DOT_UP if lower else DOT_DOWN)
    return F(math.nextafter(quotient, -math.inf if lower else math.inf))

@lru_cache(maxsize=64)
def legacy_rounding_envelope(ticks):
    """bank word / exact raw-table pipeline under the documented RNE contract."""
    assert len(ticks) <= 3 and len(set(ticks)) == len(ticks)
    assert all(1 <= t <= 6 for t in ticks)
    dot_lo, dot_hi = down((1-U)**66), up((1+U)**66)
    obs_lo, obs_hi = down((1-U)**5), up((1+U)**5)
    sum_lo, sum_hi = down((1-U)**33), up((1+U)**33)
    lo = hi = F(1)
    for tick in range(1, 7):
        lo, hi = down(lo*dot_lo), up(hi*dot_hi)
        if tick in ticks:
            lo, hi = down(lo*obs_lo), up(hi*obs_hi)
            lo, hi = down(lo*(1-U)/(hi*sum_hi)), up(hi*(1+U)/(lo*sum_lo))
    return down(lo*sum_lo), up(hi*sum_hi)


class IntervalBoundModel:
    """Finite checkpoint-law certificate; no unknown-transition coverage."""
    def __init__(self, artifact):
        if (artifact['family'] != 'renewal' or artifact['n_grid'] != 31
                or artifact['public_dimensions'] != 43):
            raise ValueError('frozen renewal shape')
        self.coordinates = np.asarray(artifact['coordinates'], dtype=np.float64)
        if self.coordinates.shape != (33,) or not np.isfinite(self.coordinates).all():
            raise ValueError('finite coordinates')
        self.positive = self.coordinates > 0
        self.tables = {}
        raw_positive, normalized_positive, row_totals = [], [], []
        for row in artifact['core']['tables']:
            key = (float(row['dt']), int(row['drive']))
            if key in self.tables:
                raise ValueError('duplicate table key')
            raw = np.asarray(row['matrix'], dtype=np.float64)
            if raw.shape != (33, 33) or not np.isfinite(raw).all() or np.any(raw < 0):
                raise ValueError('nonnegative finite transition')
            low, high = np.empty_like(raw), np.empty_like(raw)
            for i, values in enumerate(raw):
                exact = [F(float(x)) for x in values]
                total = sum(exact, F(0))
                if not F(1, 2) <= total <= 2:
                    raise ValueError('raw row mass bound')
                row_totals.append(total)
                for j, x in enumerate(exact):
                    q = x/total
                    low[i, j], high[i, j] = float_down(q), float_up(q)
                    if x > 0:
                        raw_positive.append(x)
                        normalized_positive.append(F(float(low[i, j])))
            self.tables[key] = (low, high)
        self.tau = min(normalized_positive)
        confusion = [[F(float(x)) for x in row] for row in artifact['confusion']]
        if len(confusion) != 2 or any(len(row) != 2 for row in confusion):
            raise ValueError('binary decoder')
        if any(x <= 0 or x >= 1 for row in confusion for x in row):
            raise ValueError('strictly positive nominal decoder')
        if confusion[0][1] > ERROR_UPPER or confusion[1][0] > ERROR_UPPER:
            raise ValueError('nominal decoder outside fixed calibration interval')
        # The same loose bound covers six raw transitions, three emissions and
        # at most three normalizations. It is checked before any bound is used.
        self.legacy_floor = min(raw_positive)**6 * min(x for row in confusion for x in row)**3 / (1 << 128)
        if (self.legacy_floor <= F(1, 1 << 1022)
                or not 0 < min(raw_positive) <= 1 or not 0 < self.tau <= 1):
            raise ArithmeticError('nominal normal-or-zero contract not certified')
        self.numeric_bounds = dict(raw_min_positive=str(min(raw_positive)),
            normalized_low_min_positive=str(self.tau), raw_row_min=str(min(row_totals)),
            raw_row_max=str(max(row_totals)),
            nominal_confusion_min=str(min(x for row in confusion for x in row)),
            nominal_positive_intermediate_lower=str(self.legacy_floor),
            dot_rounding_count=66, raw_sum_rounding_count=33,
            observation_emission_and_multiply_rounding_count=5,
            path_local_rounding_and_outward_step_upper=4096,
            local_step_factor_lower=str(1-4*U),
            combined_factor_lower_by_bernoulli=str(1-4096*4*U),
            normalizations_max=3, normalization_denominator_upper=256,
            upper_magnitude_bound=1 << 32, coarse_downward_factor=1 << 128)
        self.interval_calls = self.cache_hits = self.dot_calls = 0

    def emission_bounds(self, reliability, observation):
        r = F(float(reliability))
        if not F(1, 2) <= r <= 1 or observation not in (0, 1):
            raise ValueError('public binary emission')
        bounds = []
        for hidden in (0, 1):
            noise = (r, 1-r) if hidden == 0 else (1-r, r)
            corners = []
            for e0 in (F(0), ERROR_UPPER):
                for e1 in (F(0), ERROR_UPPER):
                    c0, c1 = ((1-e0, e1) if observation == 0 else (e0, 1-e1))
                    corners.append(noise[0]*c0 + noise[1]*c1)
            bounds.append((float_down(min(corners)), float_up(max(corners))))
        return (np.asarray([bounds[int(s)][0] for s in self.positive]),
                np.asarray([bounds[int(s)][1] for s in self.positive]))

    def start_world(self, public):
        if (public.get('deadline') != 6 or public.get('target_tick') != 6
                or public.get('initial_budget') != 3
                or public['prior_distance'] not in (.125, .375, .75)
                or any(len(public[k]) != 6 for k in ('duration', 'drive', 'reliability'))):
            raise ValueError('frozen six-step public contract')
        self.public = public
        self.sequence = [self.tables[(float(dt), int(drive))]
                         for dt, drive in zip(public['duration'], public['drive'])]
        self.emissions = {(tick, y): self.emission_bounds(r, y)
                          for tick, r in enumerate(public['reliability'], 1)
                          for y in (0, 1)}
        likelihoods = [F(float(x)) for pair in self.emissions.values()
                       for vector in pair for x in vector if x > 0]
        self.physical_floor = self.tau**6 * min(likelihoods)**3 / (1 << 128)
        if self.physical_floor <= F(1, 1 << 1022) or not 0 < min(likelihoods) <= 1:
            raise ArithmeticError('physical normal-or-zero contract not certified')
        self.world_numeric_bounds = dict(likelihood_endpoint_min_positive=str(min(likelihoods)),
            physical_positive_intermediate_lower=str(self.physical_floor))
        self.initial = np.zeros(33, dtype=np.float64)
        distance = float(public['prior_distance'])
        active = self.coordinates[:31]
        for sign in (-1, 1):
            index = int(np.argmin(np.abs(active-sign*distance)))
            if active[index] != sign*distance:
                raise ValueError('exact supported prior atom')
            self.initial[index] += .5
        self.cache = {}

    def interval(self, state, bank_word):
        self.interval_calls += 1
        bank_word = float(bank_word)
        if not math.isfinite(bank_word) or not 0 <= bank_word <= 1:
            raise ValueError('finite bank probability')
        history = state['history']
        if not 0 <= state['tick'] <= 6 or len(history) > 3:
            raise ValueError('finite history bound')
        observations = {}
        for record in history:
            tick, y = record['observation_tick'], record['observation']
            if (not 1 <= tick <= state['tick'] or tick in observations
                    or y not in (0, 1)
                    or record['reliability'] != self.public['reliability'][tick-1]):
                raise ValueError('completed causal observation only')
            observations[tick] = y
        key = (tuple(sorted(observations.items())), bank_word.hex())
        if key in self.cache:
            self.cache_hits += 1
            return self.cache[key]
        low, high = self.initial.copy(), self.initial.copy()
        for tick, (t_low, t_high) in enumerate(self.sequence, 1):
            low, high = dot_bound(low, t_low, True), dot_bound(high, t_high, False)
            self.dot_calls += 2
            if tick in observations:
                e_low, e_high = self.emissions[(tick, observations[tick])]
                low = outward_positive(low*e_low, True)
                high = outward_positive(high*e_high, False)
        n_low, n_high = sum_bound(low[self.positive], True), sum_bound(high[self.positive], False)
        m_low, m_high = sum_bound(low[~self.positive], True), sum_bound(high[~self.positive], False)
        physical_low = n_low/(n_low+m_high) if n_low+m_high else F(0)
        physical_high = n_high/(n_high+m_low) if n_high+m_low else F(1)
        rounding_low, rounding_high = legacy_rounding_envelope(tuple(sorted(observations)))
        point = F(bank_word)
        legacy_low = max(F(0), down(point*rounding_low/rounding_high))
        legacy_high = min(F(1), up(point*rounding_high/rounding_low))
        result = dict(lower=min(physical_low, legacy_low), upper=max(physical_high, legacy_high),
                      physical_lower=physical_low, physical_upper=physical_high,
                      legacy_lower=legacy_low, legacy_upper=legacy_high,
                      observation_count=len(observations))
        if not 0 <= result['lower'] <= result['upper'] <= 1:
            raise ArithmeticError('posterior interval invariant')
        self.cache[key] = result
        return result

    def action(self, state, mask, parent_action, bank_word):
        if parent_action not in (4, 5):
            return parent_action, None
        if not mask[4] or not mask[5]:
            raise ValueError('both terminal actions must be legal')
        certificate = self.interval(state, bank_word)
        if parent_action == 4 and certificate['lower'] > F(1, 2):
            return 5, certificate
        if parent_action == 5 and certificate['upper'] < F(1, 2):
            return 4, certificate
        return parent_action, certificate
