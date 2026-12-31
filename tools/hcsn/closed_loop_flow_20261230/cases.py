"""Predeclared synthetic inputs and directions, with no data or fitting."""
import math

import numpy as np


def initial():
    p = np.array([[.5, .25, .25], [.25, .5, .25]], dtype=np.float64)
    scales = np.array([[1/8, 1/4], [3/16, 1/16]], dtype=np.float64)
    q = scales[:, :, None] / np.array([.25, 1., 4.])
    W = np.array([[[1/32, -1/32], [1/64, -1/64]],
                  [[1/64, -1/64], [1/32, -1/32]]], dtype=np.float64)
    H = np.array([[[1/64, -1/64], [1/128, -1/128]],
                  [[1/128, -1/128], [1/64, -1/64]]], dtype=np.float64)
    return p, q, W, H


def input_function(kind):
    if kind == "constant":
        return lambda t: np.array([.25, -.25], dtype=np.float64)
    if kind == "smooth":
        return lambda t: np.array([.5*math.sin(t), .5*math.cos(t)], dtype=np.float64)
    raise ValueError("undeclared external input function")


def input_table(kind, duration, steps):
    function = input_function(kind)
    return np.stack([function(k*duration/steps) for k in range(steps)])


def specs():
    result = []
    for name, kind, steps, feedback in (("full_smooth_N8", "smooth", 8, True),
                                        ("full_constant_N16", "constant", 16, True),
                                        ("zero_feedback_N8", "constant", 8, False)):
        p, q, W, H = initial()
        if not feedback:
            W.fill(0.)
            H.fill(0.)
        result.append({"name": name, "input_kind": kind, "steps": steps, "duration": 2.,
                       "feedback": feedback, "p": p, "q": q, "W": W, "H": H,
                       "inputs": input_table(kind, 2., steps)})
    return result


def directions():
    def zero():
        return {"dp": np.zeros((2, 3)), "dq": np.zeros((2, 2, 3)),
                "dW": np.zeros((2, 2, 2)), "dH": np.zeros((2, 2, 2))}
    result = {name: zero() for name in ("call_W", "put_W", "memory_H",
                                       "cross_parameter", "initial_p_cell0", "initial_q_cell0")}
    result["call_W"]["dW"][:, :, 0] = np.array([[1., -1.], [.5, 1.]])/64
    result["put_W"]["dW"][:, :, 1] = np.array([[-1., .5], [-.5, 1.]])/64
    result["memory_H"]["dH"][:] = np.array([[[1., -1.], [.5, -.5]],
                                             [[-.5, .5], [1., -1.]]])/128
    cross = result["cross_parameter"]
    cross["dW"][0, 1], cross["dW"][1, 0] = np.array([1., -1.])/64, np.array([1., -1.])/64
    cross["dH"][0, 1], cross["dH"][1, 0] = np.array([1., -1.])/128, np.array([-1., 1.])/128
    result["initial_p_cell0"]["dp"][0] = (-1/16, 1/16, 0.)
    result["initial_q_cell0"]["dq"][0, 0] = np.array([4., 1., .25])/64
    result["initial_q_cell0"]["dq"][0, 1] = -np.array([4., 1., .25])/128
    result["combined"] = {key: sum(row[key] for row in result.values()) for key in zero()}
    return result


def alternate_initial():
    p, q, _, _ = initial()
    p[:] = [[.375, .375, .25], [.375, .375, .25]]
    q += np.array([4., 1., .25])/4
    return p, q


def loss_numpy(p, q, c):
    lambdas = np.array([.25, 1., 4.])
    value = (-np.log(p[0, 1]) - .5*np.log(p[1, 1])
             + np.sum(lambdas*q*q)/64 + np.sum((p@c)[:, 1])/16)
    gp = np.broadcast_to(c[:, 1]/16, (2, 3)).copy()
    gp[0, 1] -= 1/p[0, 1]
    gp[1, 1] -= .5/p[1, 1]
    gq = lambdas*q/32
    return float(value), np.r_[gp.ravel(), gq.ravel()]


def distance(p, q, other_p, other_q):
    probability = np.max(np.sum(np.abs(p-other_p), axis=-1), axis=-1)
    memory = np.max(np.abs(q-other_q)*np.array([.25, 1., 4.]), axis=(-3, -2, -1))
    return np.maximum(probability, memory)
