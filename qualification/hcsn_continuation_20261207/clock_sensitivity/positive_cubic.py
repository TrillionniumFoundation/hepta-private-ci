"""Separately named cubic full propagation; the coupled method is order two."""
from positive_taylor import forward as propagate


def forward(model, params, x):
    return propagate(model, params, x, full_order=3)
