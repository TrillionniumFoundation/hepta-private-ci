"""49-dimensional sparse separation with one feature dot per state."""
import math
import numpy as np


class IntervalOracle:
    def __init__(self, features, states, signs, bounds):
        if not isinstance(features, np.ndarray) or features.dtype != np.float64 or features.ndim != 2 or not 1 <= len(features) <= 76984:
            raise ValueError('bounded original binary64 feature matrix')
        if type(states) not in (list, tuple) or type(signs) not in (list, tuple) or type(bounds) not in (list, tuple):
            raise ValueError('explicit original row sequences')
        if not len(states) == len(signs) == len(bounds) <= 153968 or not all(type(x) is int for x in (*states, *signs)):
            raise ValueError('matching integer row axes before conversion')
        if not all(type(x) is float and math.isfinite(x) and x <= 0. for x in bounds):
            raise ValueError('finite parent-feasible binary64 proposal bounds')
        if any(x < 0 or x >= len(features) for x in states) or any(x not in (-1, 1) for x in signs):
            raise ValueError('original state/sign values before narrowing')
        self.features = np.asarray(features, dtype=np.float64)
        self.states = np.asarray(states, dtype=np.int64)
        self.signs = np.asarray(signs, dtype=np.int8)
        self.bounds = np.asarray(bounds, dtype=np.float64)
        if self.features.ndim != 2 or self.features.shape[1] != 49:
            raise ValueError('49 feature coordinates')
        self.dimension, self.count = 49, len(self.bounds)
        if not 0 <= self.count <= 153968 or self.states.shape != (self.count,) or self.signs.shape != (self.count,):
            raise ValueError('bounded matching row axes')
        if not np.isfinite(self.features).all() or not np.isfinite(self.bounds).all() or np.any(self.bounds > 0):
            raise ValueError('finite parent-feasible proposal rows')
        if np.any(self.states < 0) or np.any(self.states >= len(self.features)) or not np.isin(self.signs, [-1, 1]).all():
            raise ValueError('valid feature indices and signs')
        self.work = dict(queries=0, attempted_state_dots=0, completed_state_dots=0,
                         attempted_row_comparisons=0, completed_row_comparisons=0,
                         fetched_rows=0, failure_stage=None)

    def worst(self, point):
        point = np.asarray(point, dtype=np.float64)
        if point.shape != (49,) or not np.isfinite(point).all():
            raise ValueError('finite49 proposal')
        self.work['queries'] += 1
        if not self.count:
            return None, -math.inf
        self.work['attempted_state_dots'] += len(self.features)
        responses = self.features @ point
        if not np.isfinite(responses).all():
            self.work['failure_stage'] = 'NONFINITE_STATE_DOT'
            raise FloatingPointError('NONFINITE_STATE_DOT')
        self.work['completed_state_dots'] += len(self.features)
        self.work['attempted_row_comparisons'] += self.count
        violations = self.bounds-self.signs*responses[self.states]
        if not np.isfinite(violations).all():
            self.work['failure_stage'] = 'NONFINITE_SEPARATION'
            raise FloatingPointError('NONFINITE_SEPARATION')
        self.work['completed_row_comparisons'] += self.count
        index = int(np.argmax(violations))
        return index, float(violations[index])

    def row(self, index):
        if type(index) is not int or not 0 <= index < self.count:
            raise ValueError('original ordered row index')
        self.work['fetched_rows'] += 1
        return self.signs[index]*self.features[self.states[index]].copy(), float(self.bounds[index])
