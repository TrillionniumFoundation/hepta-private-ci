"""Symmetric moment solver and conditional perturbation envelopes."""
import numpy as np

from ..hidden_federated import server, wire as w
from ..hidden_two_pass import moments
from ..hidden_one_pass import hermite


def select(first, seed, preset):
    if preset:
        return moments.hidden(first, "normal", seed)[-1]*.75, [48, .75]
    model, choice = hermite.fit(first, seed, 0, 64)
    return model[0], choice["selected"]


def displacement(full, original, restored):
    # Frobenius norm of the exact preactivation shift needs only the input Gram.
    gram = server.unpack_upper(full[:server.TRI_X], w.D)
    delta = original-restored
    value = float(np.sum(delta*(gram @ delta)))
    if value < -1e-10:
        raise ArithmeticError("input Gram inconsistency")
    return float(np.sqrt(max(0., value))), float(np.linalg.norm(delta))


def solve(stats, d, radius, n, quantized, latent=(0., 0.)):
    tri = d*(d+1)//2
    gram = server.unpack_upper(stats[:tri], d)
    rhs = stats[tri:].reshape(d, w.K)
    eigen, vectors = np.linalg.eigh(gram)
    low, high = float(eigen[0]), float(eigen[-1])
    negative = eigen < 0.
    if quantized and negative.any():
        bad = vectors[:, negative]
        matrix = gram-(bad*eigen[negative]) @ bad.T
        matrix = .5*(matrix+matrix.T)
    else:
        matrix = gram
    result = np.linalg.solve(matrix+np.eye(d), rhs)
    if not np.isfinite(result).all():
        raise ArithmeticError("invalid output")
    # For the original, unquantized fit, bound any change of hidden activations separately.
    shift, direction = latent
    dg, dr = radius
    z_norm = np.sqrt(max(0., high+dg))
    eta_g = float(dg+shift*(2*z_norm+shift))
    eta_r = float(dr+shift*np.sqrt(n))
    lower = max(1., 1.+max(0., low)-eta_g)
    gain = (eta_r+eta_g*np.linalg.norm(result, "fro"))/lower
    raw_condition = float(np.linalg.cond(gram+np.eye(d)))
    return result, dict(raw_min=low, raw_max=high, indefinite=low <= -1.,
                        corrected=bool(quantized and negative.any()),
                        raw_condition=raw_condition if np.isfinite(raw_condition) else None,
                        repaired_condition=float(np.linalg.cond(matrix+np.eye(d))),
                        packet_gram=float(dg), packet_rhs=float(dr), direction=direction,
                        activation=shift, gram_bound=eta_g, rhs_bound=eta_r,
                        lower=lower, readout_bound=float(gain))
