"""The same closed-loop learner with independent Q20 and native Q20 arithmetic."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'plasticity'))
from model import Learner

from kernels import Q, W, step_reference, td_reference


def quantize(value):
    # Conversion is a named host operation. IEEE round-to-nearest, ties to even.
    return np.rint(np.asarray(value, dtype=np.float64) * Q).astype(np.int64)


def divide_toward_zero(values, denominator):
    return (np.abs(values) // denominator) * np.sign(values)


class FixedLearner(Learner):
    def __init__(self, snapshot, native=None):
        super().__init__(snapshot)
        if self.w.shape != (self.actions, 577) or not np.all(np.isfinite(self.w)) or np.any(
                (self.w < -1000) | (self.w > 1000)):
            raise ValueError('finite bounded snapshot weights required')
        self.wq = np.ascontiguousarray(quantize(self.w))
        self.eq = np.zeros_like(self.wq)
        if np.any(np.abs(self.wq) > W):
            raise ValueError('snapshot outside weight bounds')
        self.w = self.wq.astype(np.float64) / Q
        self.native = native
        self.native_calls = 0
        self.coordinate_updates = 0

    def values(self, phi):
        phi_q = quantize(phi)
        # Absolute accumulator bound is 577 * 1000 * 2**40 < 2**63.
        value_q = divide_toward_zero(self.wq @ phi_q, Q)
        self.counters['value_madds'] += self.actions * len(phi)
        return value_q.astype(np.float64) / Q

    def td_error(self, reward, gamma, target, current, terminal):
        args = tuple(int(quantize(v)) for v in (current, target, reward, gamma)) + (int(terminal),)
        if self.native is None:
            error = td_reference(*args) - 5 * Q
        else:
            error = self.native.td(*args)
            self.native_calls += 1
        return error / Q

    def export(self):
        # values() and update() read wq directly. The floating representation
        # is needed only at the immutable snapshot boundary.
        self.w = self.wq.astype(np.float64) / Q
        return super().export()

    def update(self, phi, action, delta):
        if self.role == 'no_learning':
            return
        phi_q = np.ascontiguousarray(quantize(phi))
        error = int(quantize(delta))
        norm = int(phi_q @ phi_q) // Q
        alpha = int(quantize(self.p['alpha']))
        gamma = .99 if self.task == 'CartPole-v1' else 1.
        trace = 0. if self.role == 'no_memory' else self.p['trace']
        decay = int(quantize(gamma * trace))
        if self.native is None:
            step = step_reference(alpha, error, norm) - 5 * Q
            self.eq = (self.eq * decay) // Q
            self.eq[action] = np.maximum(self.eq[action], phi_q)
            addition = divide_toward_zero(self.eq * step, Q)
            self.wq = np.clip(self.wq + addition, -W, W)
        else:
            step = self.native.step(alpha, error, norm)
            self.native.update(self.wq, self.eq, phi_q, action, decay, step)
            self.native_calls += 1 + self.wq.size
        self.coordinate_updates += self.wq.size
        self.counters['trace_coordinates'] += (self.actions + 1) * len(phi)
        self.counters['weight_coordinates'] += self.actions * len(phi)
