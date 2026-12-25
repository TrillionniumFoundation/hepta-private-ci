"""Proposal-only separation oracle for three repeated 49-coordinate blocks."""
import math
import numpy as np


class SparseOracle:
    def __init__(self, features49, state_indices, positive_blocks,
                 negative_blocks, bounds):
        self.features = np.asarray(features49, dtype=np.float64)
        self.states = np.asarray(state_indices, dtype=np.int32)
        self.positive = np.asarray(positive_blocks, dtype=np.int8)
        self.negative = np.asarray(negative_blocks, dtype=np.int8)
        self.bounds = np.asarray(bounds, dtype=np.float64)
        self.dimension, self.count = 147, len(self.bounds)
        if self.features.ndim != 2 or self.features.shape[1] != 49:
            raise ValueError('N by 49 feature axis')
        if not 0 < len(self.features) <= 76984 or not 0 <= self.count <= 384920:
            raise ValueError('frozen full-state/constraint limits')
        if any(x.shape != (self.count,) for x in (self.states, self.positive, self.negative)):
            raise ValueError('sparse constraint axis')
        if not np.isfinite(self.features).all() or not np.isfinite(self.bounds).all():
            raise ValueError('finite proposal inputs')
        if not np.all(self.features[:, 48] == 1) or not np.all(np.abs(self.features[:, :48]) <= 1):
            raise ValueError('cached tanh features and exact bias')
        if np.any(self.bounds > 0):
            raise ValueError('parent origin must be feasible')
        if self.count and (np.min(self.states) < 0 or np.max(self.states) >= len(self.features)):
            raise ValueError('state index range')
        if any(np.any((b < 0) | (b > 3)) for b in (self.positive, self.negative)):
            raise ValueError('block 3 denotes a fixed action')
        self.work = dict(separation_calls=0, state_block_dots=0, scalar_rows=0, row_fetches=0)

    def worst(self, point):
        point = np.asarray(point, dtype=np.float64)
        if point.shape != (147,) or not np.isfinite(point).all():
            raise ValueError('finite proposal point')
        self.work['separation_calls'] += 1
        if not self.count:
            return None, -math.inf
        response = np.zeros((len(self.features), 4), dtype=np.float64)
        response[:, :3] = self.features @ point.reshape(3, 49).T
        violation = self.bounds-response[self.states, self.positive]+response[self.states, self.negative]
        self.work['state_block_dots'] += len(self.features)*3
        self.work['scalar_rows'] += self.count
        index = int(np.argmax(violation))
        return index, float(violation[index])

    def row(self, index):
        if type(index) is not int or not 0 <= index < self.count:
            raise ValueError('constraint index')
        row = np.zeros(147, dtype=np.float64)
        feature = self.features[self.states[index]]
        p, m = int(self.positive[index]), int(self.negative[index])
        if p < 3:
            row[49*p:49*(p+1)] += feature
        if m < 3:
            row[49*m:49*(m+1)] -= feature
        self.work['row_fetches'] += 1
        return row, float(self.bounds[index])
