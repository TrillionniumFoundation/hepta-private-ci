"""A fixed internal-clock contract, distinct from numerical mesh convergence."""
import numpy as np

from operators import PhysicalNetwork


class CanonicalClockNetwork:
    def __init__(self, arm, internal_dt=.00625):
        if not np.isfinite(internal_dt) or internal_dt <= 0:
            raise ValueError('positive finite internal step required')
        self.internal_dt = float(internal_dt)
        self.model = PhysicalNetwork(arm, dt=self.internal_dt)

    def canonicalize(self, x, external_dt):
        if x.dtype != np.float32 or x.ndim != 3 or x.shape[-1] != 5:
            raise TypeError('batch by intervals by five FP32 channels required')
        if not np.isfinite(external_dt) or external_dt <= 0 or not np.isfinite(x).all():
            raise ValueError('finite input and positive external step required')
        ratio = external_dt/self.internal_dt
        count = int(round(ratio))
        if count < 1 or abs(ratio-count) > 1e-12:
            raise ValueError('external intervals must be positive integer multiples of the internal step')
        return np.repeat(x, count, axis=1)

    def forward(self, params, x, external_dt):
        internal = self.canonicalize(x, external_dt)
        return self.model.forward(params, internal)
