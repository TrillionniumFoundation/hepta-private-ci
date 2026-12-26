"""Deterministic-window propagation with all exits by finite Poisson uniformization."""

import torch, math
import torch.nn.functional as F

OMEGA = 256.0
LIMIT = 576
MAX_T = 1.5


def tail(a=384.0, k=LIMIT):
    log = -a + k * math.log(a) - math.lgamma(k + 1)
    pk = math.exp(log)
    return [pk * a / (k + 1) / (1 - a / (k + 2)), a * pk / (1 - a / (k + 1))]


def step_terms(theta, b, gamma, w):
    m, s = theta.unbind(-1)
    dx = (2 / 32) * b
    v = (s / dx).square()
    a = m / dx
    r = (v + a) / 2
    l = (v - a) / 2
    if not (
        bool((r > 0).all() and (l > 0).all() and (gamma >= 0).all())
        and float(v.detach().max()) <= w + 1e-11
        and float(gamma.detach().max()) <= w
    ):
        raise ArithmeticError("invalid uniformization rate")
    return r[..., None], l[..., None], v[..., None]


def uniform(state, theta, b, gamma, R, duration):
    if not (
        state.shape[-1] == 33
        and state.dtype == torch.float64
        and ((duration >= 0) & (duration <= MAX_T)).all()
    ):
        raise ValueError("bounded double walk with 31 interior sites required")
    r, l, v = step_terms(theta, b, gamma, OMEGA)
    pr = r / OMEGA
    pl = l / OMEGA
    hold = 1 - v / OMEGA
    g = gamma / OMEGA
    rho = 1 - g
    reinject = g[..., None] * R
    a = duration[..., None] * OMEGA
    prob = (-a).exp()
    x = state[..., :31]
    y = state[..., 31:]
    init = torch.zeros_like(y)
    e = init
    U = x * prob
    V = y * prob
    Q = init
    for j in range(1, LIMIT + 1):
        inc = torch.cat([x[..., 30:] * pr, x[..., :1] * pl], -1)
        x = (
            hold * x
            + F.pad(x[..., :-1], (1, 0)) * pr
            + F.pad(x[..., 1:], (0, 1)) * pl
            + (y[..., None] * reinject).sum(-2)
        )
        y = rho * y + inc
        e = e + inc
        prob = prob * (a / j)
        U = U + x * prob
        V = V + y * prob
        Q = Q + e * prob
    return torch.cat([U, V], -1), Q


def augmented(state, theta, b, gamma, R, duration):
    """Separate derivation via exponentiation of the reward-augmented generator."""
    I = torch.eye(33, device=state.device, dtype=state.dtype)
    up = torch.cat([I[1:31], I[31:32]]) - I[:31]
    down = torch.cat([I[-1:], I[:30]]) - I[:31]
    mu, s = theta.unbind(-1)
    h = b / 16
    cr = (s.square() / (2 * h * h) + mu / (2 * h))[..., None, None]
    cl = (s.square() / (2 * h * h) - mu / (2 * h))[..., None, None]
    active = cr * up + cl * down
    recovery = gamma[..., None] * (F.pad(R, (0, 2)) - I[31:])
    Q = torch.cat(
        [active + 0 * recovery[..., :1, :], recovery + 0 * active[..., :1, :]], -2
    )
    extra = F.pad(active[..., 31:], (0, 0, 0, 2))
    aug = F.pad(torch.cat([Q, extra], -1), (0, 0, 0, 2))
    P = torch.matrix_exp(duration[..., None, None] * aug)
    y = (state.unsqueeze(-2) @ P[..., :33, :]).squeeze(-2)
    return y[..., :33], y[..., 33:]
