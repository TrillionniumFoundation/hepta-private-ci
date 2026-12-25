"""Strict Bayes-risk separation by rational inequalities; numerical checks are additional."""

from fractions import Fraction as Q
import math
import numpy as np
from restart_fit import proof as fit
from restart_log_box import proof as price
from curve_box import K
from check_restart_information import constants


def rational():
    constants()
    f = fit()
    assert f["assumed"] == 0.253
    box = price()["integer"]
    assert Q(box["join"][1], K) < -Q(".16")
    assert Q(box["h"][1], K) < Q(".5")
    t = 128
    d = 4
    repeats = 4
    n = t * d * repeats
    c = Q(9, 25)
    rho = Q(".99")
    assert c * c + 16 * 34 * Q(1, 25) ** 2 == 1
    assert (t - 2 + 2 * c) / t == rho
    assert 1 - rho > 0 and n == 2048
    gain = Q(".253")
    m = Q(".983")
    U = Q(2)
    L = Q(".6588")
    amin = Q(".24") * Q(".957") - Q(".25") * Q("1.075") / 8
    loss = Q(".25") * Q("1.075") * 7 * U / 8 - amin * L
    assert 0 < loss < 1 and 1 - loss > L and m * (1 - Q(".68") * loss) > L
    mu = (L + U) / 2
    rad = (U - L) / 2
    # Max over the path mean; g_j(sum g_t - g_j) is increasing through U.
    assert t * L > 2 * U
    beta = (1 - rho) * U / 2
    B = rad**2 + 2 * beta * mu + beta**2 - (1 - rho) * U**2 / t
    sig = Q(".35")
    var = Q(".25")
    risk = lambda b: Q(t - 1, t) / (1 + n * var * b / (sig**2 * (t - 1)))
    deterministic = risk(B)
    # Optional tighter Gaussian-design reference.
    v = (1 - rho) * Q(t - 1, t)
    ab = Q(".038099")
    assert ab**2 > (Q(3, 8) ** 2 * v * (1 - v) * (1 + 5 * v / (2 * (1 - v))) ** 2)
    gaussian = risk(rad**2 + 2 * rad * mu * ab + mu**2 * v)
    assert gaussian > Q(".23088") ** 2
    # Completing a square for the implicit feedback error.
    center = gain**2 / (1 - gain**2)
    radius = gain / (1 - gain**2)
    assert center**2 + center == radius**2
    rem = Q(".7563018")
    assert (rem + radius) ** 2 < 1 + 2 * center * c + center**2
    upper = sig**2 / (repeats * d * var * m**2 * rem**2)
    assert upper < Q(".23540") ** 2 < Q(".24398") ** 2 < deterministic
    # Parallel causal iteration bound, starting from zero.
    rate = gain / (1 - gain)
    assert rate < 1
    finite = Q(".23540") + (1 + Q(".23540")) * rate**5
    assert finite < Q(".241") < Q(".24398")
    return {
        k: float(x)
        for k, x in dict(
            slope=L,
            contrast=B,
            gaussian=math.sqrt(gaussian),
            lower=math.sqrt(deterministic),
            upper=math.sqrt(upper),
            lower_gain=rem,
            center=center,
            radius=radius,
            rate=rate,
            five=finite,
        ).items()
    }


def rotation():
    a = np.array([[1.0, 1.0], [1.0, -1.0]])
    a = np.kron(a, a)
    j = np.array([[0.0, -1.0], [1.0, 0.0]])
    r = 0.36 * np.eye(4) + 4 * np.sqrt(34.0) / 25 * np.kron(np.eye(2), j)
    return a, r


def numerical():
    a, r = rotation()
    n, t, d = 2048, 128, 4
    assert np.max(abs(r.T @ r - np.eye(d))) < 1.0e-14
    x = np.broadcast_to(a, (t, 4, t, d, d)).copy()
    for j in range(t):
        x[j, :, j] = r @ a
    # group by designated frame, then repeat, then Hadamard row
    x = x.transpose(0, 1, 3, 2, 4).reshape(n, t * d)
    h = x.T @ x / n
    target = np.kron(0.99 * np.ones((t, t)) + 0.01 * np.eye(t), np.eye(d))
    delta = float(np.max(abs(target - h)))
    w = np.linalg.eigvalsh(h)
    assert delta < 1.0e-12 and w[0] > 0.009999999 and abs(w[-1] - (1 + 0.99 * (t - 1))) < 1.0e-10
    print("gram", delta, w[0], w[-1])
    # Tightness of the ball bound for arbitrary norm-bounded feedback differences.
    k = 0.253
    b = k * k / (1 - k * k)
    s = k / (1 - k * k)
    u = np.array([1.0, 0.0, 0.0, 0.0])
    z = r @ u + b * u
    e = b * u - s * z / np.linalg.norm(z)
    assert abs(np.linalg.norm(e) - k * np.linalg.norm(u + e)) < 1.0e-14
    print("relaxed gain", np.linalg.norm(r @ u + e))
    assert 0.7563018 < np.linalg.norm(r @ u + e) < 0.756302


if __name__ == "__main__":
    print(rational())
    numerical()
