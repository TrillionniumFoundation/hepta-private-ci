"""49-dimensional sparse separation with one feature dot per state."""
import math
import numpy as np


class IntervalOracle:
    def __init__(self, features, states, signs, bounds):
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
        self.work = dict(queries=0, state_dots=0, compared_rows=0, fetched_rows=0)

    def worst(self, point):
        point = np.asarray(point, dtype=np.float64)
        if point.shape != (49,) or not np.isfinite(point).all():
            raise ValueError('finite49 proposal')
        self.work['queries'] += 1
        if not self.count:
            return None, -math.inf
        responses = self.features @ point
        violations = self.bounds-self.signs*responses[self.states]
        self.work['state_dots'] += len(self.features)
        self.work['compared_rows'] += self.count
        index = int(np.argmax(violations))
        return index, float(violations[index])

    def row(self, index):
        if type(index) is not int or not 0 <= index < self.count:
            raise ValueError('original ordered row index')
        self.work['fetched_rows'] += 1
        return self.signs[index]*self.features[self.states[index]].copy(), float(self.bounds[index])
