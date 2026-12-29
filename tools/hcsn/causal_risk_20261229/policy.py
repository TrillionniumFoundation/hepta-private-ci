"""Frozen expert priors and independent per-workflow inference. No training."""
import math
import numpy as np

MODES = np.array([[.55, .002, .45, .01],
                  [.30, .02, .80, .10],
                  [.10, .15, .85, .50],
                  [.05, .65, .998, .99]], dtype=np.float64)
OFFSET = 3/8
SCALE = 1/16


def physical_coefficients():
    from stem import law, Q, word
    equilibrium = OFFSET + SCALE*MODES[:, 3]
    rate = .5/equilibrium
    hit = rate - .5
    drive = .825 - .5*np.log((1-hit)/.375)
    dt = -math.log(.75)/rate
    clock = np.log((dt-.05)/(1-dt))
    db, g, rb, da, ra = law(drive, clock)
    residual = max(abs(da-.75).max(), abs(ra-.25*equilibrium).max())
    if residual > 1e-14:
        raise ValueError("inverse rate error")
    q = (word(db), word(g), word(rb), np.full(4, 3*Q//4, np.int64),
         np.floor(.25*Q*equilibrium+.5).astype(np.int64))
    return q, {"modes": MODES.tolist(), "drive": drive.tolist(), "clock": clock.tolist(),
               "q24": np.stack(q).tolist(), "residual": float(residual)}


def native_filter(observed, op):
    from stem import Q
    n, t = observed.shape
    coeffs, info = physical_coefficients()
    q = tuple(np.broadcast_to(z, (n, 4)) for z in coeffs)
    w, low, high, pi = MODES.T
    weights = np.tile(w, (n, 1))
    b = np.full((n, 4), 3*Q//8, np.int64)
    def encode(prob):
        return np.floor((OFFSET + SCALE*prob)*Q + .5).astype(np.int64)
    a = encode(np.tile(pi, (n, 1)))
    out = np.zeros_like(observed, dtype=np.float64)
    single = np.zeros_like(out)
    for j in range(t):
        y = observed[:, j, None]
        p = np.clip((a/Q-OFFSET)/SCALE, 0, 1)
        mass1 = p*np.where(y, high, 1-high)
        likelihood = mass1+(1-p)*np.where(y, low, 1-low)
        weights *= likelihood
        weights /= weights.sum(axis=1, keepdims=True)
        b, a = op(q, b, encode(mass1/likelihood), 0, j)
        hazard = low + (high-low)*np.clip((a/Q-OFFSET)/SCALE, 0, 1)
        out[:, j] = np.sum(weights*hazard, axis=1)
        single[:, j] = hazard[:, 1]
    return out, single, info


def oracle(observed):
    # Independent 2x2 transition matrices. Filter mode/state mass jointly.
    prior, low, high, pi = MODES.T
    trans = np.stack((1-.25*pi, .25*pi, .25*(1-pi), .75+.25*pi), -1).reshape(4,2,2)
    emission = np.stack((low, high), -1)
    mass = np.tile(prior[:,None]*np.stack((1-pi, pi), -1), (len(observed), 1, 1))
    out = np.empty_like(observed, dtype=float)
    for j, y in enumerate(observed.T):
        mass *= np.where(y[:,None,None], emission, 1-emission)
        mass /= mass.sum(axis=(1,2), keepdims=True)
        mass = np.einsum("nmi,mij->nmj", mass, trans)
        out[:, j] = (mass*emission).sum(axis=(1,2))
    return out


def controls(observed):
    n,t = observed.shape
    memory = np.zeros(n)
    counts = np.zeros((n,2,2))
    kt = np.empty_like(observed, dtype=float)
    ewma = np.empty_like(kt)
    rows = np.arange(n)
    for j in range(t):
        cur = observed[:,j]
        memory = .75*memory + .25*(1-2*cur)
        ewma[:,j] = .5-.45*memory
        if j:
            counts[rows, observed[:,j-1], cur] += 1
        last = counts[rows, cur]
        kt[:,j] = (.5+last[:,1])/(1+last.sum(1))
    return dict(ewma=ewma, shrunk_ewma=.75*ewma+.025, prior=np.full_like(kt,.1),
                persist=observed.copy(), laplace=(observed.cumsum(1)+1)/(np.arange(t)+3),
                jeffreys_transition=kt)
