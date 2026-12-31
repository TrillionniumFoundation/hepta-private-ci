"""Predeclared two-layer, fresh shared-latent finite law. SOURCE_ONLY."""
from fractions import Fraction as Q
from itertools import product
from rational_jet import constant, variable

PARAMETERS = (
    "encoder", "nominal_latent_and_lower_law", "conditional_decoder_and_transition",
    "event_cost", "terminal_path", "root_H_slope", "lower_H_slope",
    "continuation_discount", "outside_risk_reward",
)

def build(work):
    theta = tuple(variable(i, work) for i in range(9))
    z0 = theta[0]
    leaves = {
        "G0": constant(Q(-5, 2), work) + theta[4] / 8,
        "G1": constant(Q(-1, 2), work) - theta[4] / 16,
    }
    nodes, transitions = [], []
    for k in range(2):
        z_child = z0 / 2 + Q(k, 8) + theta[2] / 64
        centered_z = z_child - Q(k, 8)
        p0 = constant(Q(1, 4), work) + (k + 1) * theta[1] / 64 + centered_z / 32
        costs = tuple(constant(Q(1, 4), work) + (2 + i + k) * theta[3] / 128
                      + centered_z / 64 for i in range(2))
        gamma = constant(1, work) + theta[7] / 32
        reward = constant(Q(-11, 16) if k == 0 else Q(-3, 16), work)
        reward = reward + theta[8] / 64 + centered_z / 128
        slope = constant(2, work) + theta[6] / 16 + centered_z / 64
        nodes.append(dict(
            name="U" + str(k), children=("G0", "G1"), p=(p0, 1 - p0),
            cost=costs, gamma=(gamma, gamma), outside_reward=reward,
            h_slope=slope, beta=Q(1, 4), delta=Q(1, 4), declared_psi=Q(2),
            H_profile="lambda=0; rho=(h_slope-1)/delta",
        ))
        transitions.append(z_child)
    w0 = constant(Q(1, 2), work) + theta[1] / 8 + z0 / 16
    weights = (w0, 1 - w0)
    first = (
        constant(Q(1, 4), work) + theta[2] / 16 + z0 / 32,
        constant(Q(3, 4), work) - theta[2] / 8 + z0 / 64,
    )
    second = (
        constant(Q(1, 4), work) - theta[2] / 16 + z0 / 64,
        constant(Q(3, 4), work) + theta[2] / 16 - z0 / 32,
    )
    p, children, costs, labels = [], [], [], []
    for h, b1, b2 in product((0, 1), repeat=3):
        mass = weights[h] * (first[h] if b1 else 1 - first[h])
        mass = mass * (second[h] if b2 else 1 - second[h])
        p.append(mass)
        children.append("U" + str(b1))
        costs.append(constant(Q(1, 4) + Q(b1 + b2, 2) + Q(b1, 4), work)
                     + (1 + h + b1 + 2 * b2) * theta[3] / 128 + z0 / 256)
        labels.append((h, b1, b2))
    gamma = constant(1, work) + theta[7] / 64
    nodes.append(dict(
        name="R", children=tuple(children), p=tuple(p), cost=tuple(costs),
        gamma=(gamma,) * 8,
        outside_reward=constant(Q(-1, 64), work) + theta[8] / 128 + z0 / 128,
        h_slope=constant(2, work) + theta[5] / 8 + z0 / 64,
        beta=Q(1, 4), delta=Q(5, 96), declared_psi=Q(2),
        H_profile="lambda=0; rho=(h_slope-1)/delta",
    ))
    return dict(
        leaves=leaves, nodes=nodes, root="R", parameters=PARAMETERS,
        encoder=z0, transitions=tuple(transitions), labels=tuple(labels),
        latent_weights=weights, conditional_first=first, conditional_second=second,
        full_parameter_point=(Q(0),) * 9,
        no_sampling=True, frozen_policy=True, nonlinear_H_qualified=False,
    )
