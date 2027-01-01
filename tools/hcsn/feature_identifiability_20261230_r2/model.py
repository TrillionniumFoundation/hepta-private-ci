"""Exact-expression reference for a conditional HX identifiability theorem.

This does not replace R11, extend its parameter box, or implement a production
inverse from rounded observations. The ordinary quotients below are used only
on the explicitly checked nonresonant neighborhood. Near-boundary R11 Taylor
and C2 blends are different evaluation objects and are not used for equity jets.
"""

import math

import mpmath as mp


CENTER = (".08", ".02", ".23", ".6", ".27", ".01", "61.68")
HALF_WIDTHS = (".000012", ".000008", ".00005", ".00008", ".00008", ".000004", ".004")
MATURITY, COUPON = "1", "6.39"
ASSETS = ("80", "110")


def interval_cdf(value):
    """Outward inclusion using an integrated Gaussian series and explicit tail.

    For |v| <= 6, terms from n=160 onward are alternating and decreasing.
    The first omitted term, maximized over |v| <= 6, bounds the remainder.
    Interval arithmetic contains every retained polynomial term independently.
    """
    if not abs(value).b < 6:
        raise ValueError("Declared normal-CDF series domain is |argument| < 6")
    terms, total, term = 160, mp.iv.mpf(0), value
    for index in range(terms):
        total += term / (2 * index + 1)
        term *= -value * value / (2 * (index + 1))
    normalizer = mp.iv.sqrt(2 * mp.iv.pi)
    tail = mp.iv.mpf(6) ** (2 * terms + 1)
    tail /= mp.iv.mpf(2) ** terms * math.factorial(terms) * (2 * terms + 1) * normalizer
    return mp.iv.mpf(".5") + total / normalizer + mp.iv.mpf([-1, 1]) * tail


def physical_theta(coordinates, maturity=MATURITY, coupon=COUPON, context=mp):
    """Seven fixed-chart coordinates to nine physical parameters."""
    eta = [context.mpf(value) for value in coordinates]
    maturity, coupon = context.mpf(maturity), context.mpf(coupon)
    return (eta[0] / maturity, eta[1] / maturity, eta[2] / context.sqrt(maturity),
            eta[3], eta[4], eta[5] / maturity, maturity, coupon, eta[6])


class ClosedHX:
    """Real exact HX expressions for already admitted nonresonant tuples.

    The interval instance is used only for parameter algebra, b and tail K.
    The scalar instance supplies independent high-precision observations.
    """

    def __init__(self, theta, context=mp, cdf=None):
        self.ctx = context
        self.Phi = cdf or (lambda value: context.erfc(-value / context.sqrt(2)) / 2)
        self.theta = tuple(context.mpf(value) for value in theta)
        self.r, self.delta, self.sigma, self.alpha, self.tax, self.liquidity, self.m, self.C, self.P = self.theta
        self.s2, self.R = self.sigma ** 2, self.r + self.liquidity
        self.mu = self.r - self.delta - self.s2 / 2
        self.a = self.mu / self.s2
        self.z = context.sqrt(self.a ** 2 + 2 * self.r / self.s2)
        self.zt = context.sqrt(self.a ** 2 + 2 * self.R / self.s2)
        self.eta, self.gamma = self.z - self.a, self.z + self.a
        self.s = self.sigma * context.sqrt(self.m)
        self.q = (self.P - self.C / self.R) / self.m
        self.discount = context.exp(-self.R * self.m)
        self.cost = (1 - self.tax) * self.C + (1 - self.discount) * self.q
        self.IF, self.IG = self.B(-self.a) + self.B(self.a), self.B(-self.zt) + self.B(self.zt)
        self.boundary_denominator = self.s2 * (self.gamma + 1) / 2 + self.alpha / self.m * self.IG
        self.b = (self.cost / self.eta + self.discount * self.q * self.IF
                  + self.C / (self.m * self.R) * self.IG) / self.boundary_denominator
        self.H = (self.alpha * self.b - self.C / self.R) / self.m

    def B(self, y):
        return (self.Phi(y * self.s)
                - self.ctx.exp((self.z ** 2 - y ** 2) * self.s ** 2 / 2)
                * self.Phi(-self.z * self.s)) / (self.z + y)

    def first_hit(self, x):
        F = self.Phi(-x / self.s - self.a * self.s)
        F += self.ctx.exp(-2 * self.a * x) * self.Phi(-x / self.s + self.a * self.s)
        G = self.ctx.exp((-self.a + self.zt) * x) * self.Phi(-x / self.s - self.zt * self.s)
        G += self.ctx.exp((-self.a - self.zt) * x) * self.Phi(-x / self.s + self.zt * self.s)
        return F, G

    def A(self, x, y):
        value = self.ctx.mpf(0)
        for u in (y, -y):
            exponent = (self.z ** 2 - u ** 2) * self.s ** 2 / 2
            numerator = self.ctx.exp(-self.gamma * x) * self.Phi(u * self.s)
            numerator -= self.ctx.exp(exponent - self.gamma * x) * (
                self.Phi(self.z * self.s) - self.Phi(self.z * self.s - x / self.s))
            numerator += self.ctx.exp(exponent + self.eta * x) * self.Phi(-x / self.s - self.z * self.s)
            numerator -= self.ctx.exp(-(self.a + u) * x) * self.Phi(-x / self.s + u * self.s)
            numerator -= self.ctx.exp(-(self.a - u) * x) * self.Phi(-x / self.s - u * self.s)
            value += numerator / (self.z - u)
        return value

    def equity(self, x):
        exponential = self.ctx.exp(-self.gamma * x)
        value = self.b * self.ctx.exp(x)
        value -= self.delta * self.b * exponential / (self.z * self.s2 * (self.gamma + 1))
        value -= self.cost / (self.z * self.s2) * (1 / self.eta - (exponential - 1) / self.gamma)
        value += (self.discount * self.q * self.A(x, self.a) - self.H * self.A(x, self.zt)) / (self.z * self.s2)
        return value

    def observe(self, asset):
        """Only Call/F/G at a physical asset; b and parameters are not returned."""
        asset = self.ctx.mpf(asset)
        if asset <= 0:
            raise ValueError("Positive physical asset required")
        if asset <= self.b:
            return self.ctx.mpf(0), self.ctx.mpf(1), self.ctx.mpf(1)
        x = self.ctx.log(asset / self.b)
        equity, (F, G) = self.equity(x), self.first_hit(x)
        return equity / (equity + self.b), F, G

    def J(self, y):
        return sum((self.Phi(u * self.s)
                    - self.ctx.exp((self.z ** 2 - u ** 2) * self.s ** 2 / 2)
                    * self.Phi(self.z * self.s)) / (self.z - u) for u in (y, -y))

    def tail_coefficient(self):
        """K in E(b exp x)-b exp x = -cost/r + K exp(-gamma x) + Gaussian tail."""
        return (-self.delta * self.b / (self.gamma + 1) + self.cost / self.gamma
                + self.discount * self.q * self.J(self.a) - self.H * self.J(self.zt)) / (self.z * self.s2)

    def margins(self):
        """Quantities whose strict positivity specifies this theorem's domain."""
        values = dict(boundary=self.b, boundary_denominator=self.boundary_denominator,
                      principal_stopping=self.P - self.alpha * self.b,
                      coupon_stopping=self.C - self.R * self.alpha * self.b,
                      local_stopping=-(self.delta * self.b - (1 - self.tax) * self.C
                                       + (self.alpha * self.b - self.P) / self.m),
                      fixed_asset_raw_region=self.ctx.log(self.ctx.mpf(ASSETS[0]) / self.b) - self.ctx.mpf(".002"))
        for name, y in (("a", self.a), ("minus_a", -self.a), ("zt", self.zt), ("minus_zt", -self.zt)):
            values["B_quotient_" + name] = abs(self.z + y) - self.ctx.mpf(".001") * (1 + self.z)
            values["A_quotient_" + name] = abs(self.z - y) - self.ctx.mpf(".01") * (1 + self.z)
        return values


def reconstruct_from_statistics(statistics, jets, maturity=MATURITY, coupon=COUPON):
    """Algebraic inverse of exact full-family statistics and two physical jets.

    statistics=(b,s,a,R,Y_infinity,gamma) are the limits in THEOREM_ZH.md.
    Each jet=(V,E,E_V,E_VV,F,G). Finite-tail approximations are diagnostic
    inputs, not certified measurements of those limits.
    """
    b, s, a, R, y_infinity, gamma = map(mp.mpf, statistics)
    maturity, coupon = mp.mpf(maturity), mp.mpf(coupon)
    if min(b, s, R, gamma, maturity, coupon) <= 0 or len(jets) != 2:
        raise ValueError("Positive reconstruction quantities and two jets required")
    sigma = s / mp.sqrt(maturity)
    s2, mu = sigma ** 2, a * sigma ** 2
    r = s2 * gamma ** 2 / 2 - mu * gamma
    delta, liquidity = r - mu - s2 / 2, R - r
    cost, discount = -r * y_infinity, mp.exp(-R * maturity)
    rows = []
    for asset, equity, e_v, e_vv, F, G in jets:
        y, y_x = equity - asset, asset * (e_v - 1)
        y_xx = asset ** 2 * e_vv + y_x
        residual = s2 * y_xx / 2 + mu * y_x - r * y - cost
        rows.append((discount * F, G, residual))
    A1, G1, residual1 = rows[0]
    A2, G2, residual2 = rows[1]
    determinant = A2 * G1 - A1 * G2
    if determinant <= 0:
        raise ValueError("Increasing distinct continuation assets require positive determinant")
    q = (G1 * residual2 - G2 * residual1) / determinant
    H = (A1 * residual2 - A2 * residual1) / determinant
    principal = maturity * q + coupon / R
    alpha = (maturity * H + coupon / R) / b
    tax = 1 - (cost - (1 - discount) * q) / coupon
    theta = (r, delta, sigma, alpha, tax, liquidity, maturity, coupon, principal)
    coordinates = (r * maturity, delta * maturity, s, alpha, tax, liquidity * maturity, principal)
    return dict(theta=theta, coordinates=coordinates, determinant=determinant, q=q, H=H)
