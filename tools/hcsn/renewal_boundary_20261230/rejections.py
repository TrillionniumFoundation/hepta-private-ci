"""Declared invalid inputs for the numerical execution interface."""

import torch
from . import operator


def controls():
    def base(grad=False):
        return torch.tensor([.5, 0., .75, .25, 2.], dtype=torch.float64, requires_grad=grad)

    def change(index, value):
        answer = base()
        answer[index] = value
        return answer

    bad = [
        ("plain_list", lambda: operator.renewal([.5, 0., .75, .25, 2.])),
        ("float32", lambda: operator.renewal(base().float())),
        ("wrong_shape", lambda: operator.renewal(base()[None, :])),
        ("meta", lambda: operator.renewal(torch.empty(5, dtype=torch.float64, device="meta"))),
        ("sparse", lambda: operator.renewal(base().to_sparse())),
        ("nan", lambda: operator.renewal(change(1, float("nan")))),
        ("infinity", lambda: operator.renewal(change(1, float("inf")))),
    ]
    for name, index, value in (
        ("x_below", 0, .0625), ("x_above", 0, 2.125),
        ("mu_below", 1, -2.125), ("mu_above", 1, 2.125),
        ("sigma_zero", 2, 0.), ("sigma_below", 2, .0625), ("sigma_above", 2, 2.125),
        ("refractory_zero", 3, 0.), ("refractory_below", 3, .0625),
        ("refractory_above", 3, 2.125), ("time_zero", 4, 0.), ("time_above", 4, 8.125),
        ("time_fraction_profile", 4, 2. ** -200), ("mu_fraction_profile", 1, 2. ** -200),
    ):
        bad.append((name, lambda i=index, v=value: operator.renewal(change(i, v))))
    bad.extend((
        ("inverse_requires_grad", lambda: operator.invert_drift(base(True), 1.)),
        ("inverse_nan_target", lambda: operator.invert_drift(base(), float("nan"))),
        ("inverse_integer_target", lambda: operator.invert_drift(base(), 1)),
        ("inverse_negative_target", lambda: operator.invert_drift(base(), -1.)),
        ("inverse_large_target", lambda: operator.invert_drift(base(), 66.)),
        ("inverse_bool_budget", lambda: operator.invert_drift(base(), 1., iterations=True)),
        ("inverse_zero_budget", lambda: operator.invert_drift(base(), 1., iterations=0)),
        ("inverse_large_budget", lambda: operator.invert_drift(base(), 1., iterations=65)),
    ))
    return bad
