"""Coupled L2 gradient before the existing GRU clipping and Adam operator."""

import numpy as np
from hepta_pred1.models import Model


def squared_norm(values):
    """One dot-product contribution per actual parameter; no sample weighting."""
    return float(sum(np.ravel(value) @ np.ravel(value) for value in values))


class PenalizedModel(Model):
    def __init__(self, *args, l2=0.0, **kwargs):
        if l2 not in (0.0, 0.1) or not np.isfinite(l2):
            raise ValueError("the frozen regularization factor is zero or 0.1")
        super().__init__(*args, **kwargs)
        self.l2 = float(l2)

    def loss_and_grads(self, *args, **kwargs):
        loss, grads = super().loss_and_grads(*args, **kwargs)
        self.last_prediction_loss = loss
        self.last_penalty = 0.0
        if self.l2:
            self.last_penalty = 0.5 * self.l2 * squared_norm(self.params.values())
            grads = {
                name: gradient + self.l2 * self.params[name]
                for name, gradient in grads.items()
            }
            loss += self.last_penalty
        return loss, grads
