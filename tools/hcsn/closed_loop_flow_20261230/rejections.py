"""Predeclared invalid public inputs; none should enter the propagation loop."""
import numpy as np
import torch

from . import cases, model


def tensor(value, grad=False):
    return torch.tensor(value, dtype=torch.float64, requires_grad=grad)


def reject_cases(readout):
    p, q, W, H = map(tensor, cases.initial())
    c, inputs = tensor(readout), tensor([[.25, -.25]])
    def changed(value, index, replacement):
        result = value.clone()
        result[index] = replacement
        return result
    def call(**changes):
        arguments = dict(p0=p, q0=q, W=W, H=H, c=c, inputs=inputs, duration=1., steps=1)
        arguments.update(changes)
        return model.trajectory(**arguments)
    zeros = [torch.zeros_like(x) for x in (p, q, W, H)]
    def direction(**changes):
        directions = dict(zip(("dp", "dq", "dW", "dH"), zeros))
        directions.update(changes)
        return model.direction_metadata(p, q, W, H, **directions)
    bad = [
        ("p_float32", lambda: call(p0=p.float())),
        ("p_shape", lambda: call(p0=tensor([.5, .25, .25]))),
        ("p_negative", lambda: call(p0=changed(p, (0, slice(None)), tensor([-.25, 1., .25])))),
        ("p_bad_mass", lambda: call(p0=changed(p, (0, 0), .25))),
        ("p_binary64_mass", lambda: call(p0=changed(p, (0, slice(None)), tensor([.1, .9, 0.])))),
        ("p_nan", lambda: call(p0=changed(p, (0, 0), float("nan")))),
        ("p_meta", lambda: call(p0=torch.empty((2, 3), dtype=torch.float64, device="meta"))),
        ("p_sparse", lambda: call(p0=p.to_sparse())),
        ("q_float32", lambda: call(q0=q.float())),
        ("q_shape", lambda: call(q0=tensor(np.zeros((2, 3))))),
        ("q_negative", lambda: call(q0=changed(q, (0, 0, 0), -.25))),
        ("q_above_box", lambda: call(q0=changed(q, (0, 0, 2), .5))),
        ("q_inf", lambda: call(q0=changed(q, (0, 0, 0), float("inf")))),
        ("q_fraction_profile", lambda: call(q0=changed(q, (0, 0, 0), 2.**-129))),
        ("W_shape", lambda: call(W=tensor(np.zeros((2, 2))))),
        ("W_float32", lambda: call(W=W.float())),
        ("W_bound", lambda: call(W=changed(W, (0, 0, 0), .125))),
        ("H_bound", lambda: call(H=changed(H, (0, 0, 0), -.125))),
        ("H_nan", lambda: call(H=changed(H, (0, 0, 0), float("nan")))),
        ("c_shape", lambda: call(c=tensor(np.zeros((2, 2))))),
        ("c_negative", lambda: call(c=changed(c, (0, 0), -.25))),
        ("c_above_one", lambda: call(c=changed(c, (0, 0), 1.25))),
        ("c_recovery", lambda: call(c=changed(c, (2, 1), .5))),
        ("c_grad", lambda: call(c=tensor(readout, True))),
        ("inputs_shape", lambda: call(inputs=tensor(np.zeros((2, 2))))),
        ("inputs_bound", lambda: call(inputs=tensor([[1.25, 0.]]))),
        ("inputs_grad", lambda: call(inputs=tensor([[.25, -.25]], True))),
        ("inputs_meta", lambda: call(inputs=torch.empty((1, 2), dtype=torch.float64, device="meta"))),
        ("steps_bool", lambda: call(steps=True)),
        ("steps_zero", lambda: call(steps=0)),
        ("steps_257", lambda: call(steps=257)),
        ("steps_float", lambda: call(steps=1.)),
        ("duration_tensor", lambda: call(duration=tensor(1.))),
        ("duration_bool", lambda: call(duration=True)),
        ("duration_zero", lambda: call(duration=0.)),
        ("duration_large", lambda: call(duration=9.)),
        ("duration_nan", lambda: call(duration=float("nan"))),
        ("direction_mass", lambda: direction(dp=changed(zeros[0], (0, 0), .125))),
        ("direction_shape", lambda: direction(dq=tensor(np.zeros((2, 3))))),
        ("direction_nonfinite", lambda: direction(dW=changed(zeros[2], (0, 0, 0), float("nan")))),
    ]
    return bad
