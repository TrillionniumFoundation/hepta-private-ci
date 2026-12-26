"""Bounded exact reference for finite-law sensitivities; no production consumer.
Fractions only. Wrapper counts exclude Python/Fraction internals and assertions.
"""
from fractions import Fraction as Q


class ExactWork:
    def __init__(self, cap=100000, bit_cap=4096):
        self.cap, self.bit_cap = cap, bit_cap
        self.attempted = self.completed = 0
        self.last = None

    def checked(self, value):
        if type(value) is not Q:
            raise ValueError("an exact Fraction is required")
        if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > self.bit_cap:
            raise ValueError("exact word bit limit")
        return value

    def op(self, kind, a, b):
        self.checked(a)
        self.checked(b)
        self.attempted += 1
        self.last = {"operation": kind, "a": a, "b": b, "returned": None}
        if self.attempted > self.cap:
            raise ValueError("exact wrapper operation limit")
        if kind == "add":
            value = a + b
        elif kind == "sub":
            value = a - b
        elif kind == "mul":
            value = a * b
        elif kind == "div":
            value = a / b
        else:
            raise ValueError("unknown operation")
        self.completed += 1
        self.last["returned"] = value
        return self.checked(value)

    def add(self, a, b):
        return self.op("add", a, b)

    def sub(self, a, b):
        return self.op("sub", a, b)

    def mul(self, a, b):
        return self.op("mul", a, b)

    def div(self, a, b):
        return self.op("div", a, b)

    def total(self, values):
        out = Q(0)
        for value in values:
            out = self.add(out, value)
        return out

    def report(self):
        return {"attempted": self.attempted, "completed": self.completed,
                "operation_cap": self.cap, "fraction_bit_cap": self.bit_cap,
                "count_scope": "named add/sub/mul/div wrappers; not Fraction internal operations"}


def transpose(a):
    return [list(row) for row in zip(*a)]


def matmul(a, b, work):
    if not a or not b or len(a[0]) != len(b):
        raise ValueError("matrix shape")
    return [[work.total(work.mul(x, y) for x, y in zip(row, col))
             for col in transpose(b)] for row in a]


def inv_small(a, work):
    if len(a) == 1 and len(a[0]) == 1:
        return [[work.div(Q(1), a[0][0])]]
    if len(a) != 2 or any(len(row) != 2 for row in a):
        raise ValueError("verification inverse only supports 1 or 2 dimensions")
    det = work.sub(work.mul(a[0][0], a[1][1]), work.mul(a[0][1], a[1][0]))
    if det == 0:
        raise ValueError("singular covariance or transform")
    return [[work.div(a[1][1], det), work.div(work.sub(Q(0), a[0][1]), det)],
            [work.div(work.sub(Q(0), a[1][0]), det), work.div(a[0][0], det)]]


def moments_tangent(weights, x, y, dweights, dx, dy, work):
    n = len(weights)
    if not 2 <= n <= 4 or not all(len(a) == n for a in (x, y, dweights, dx, dy)):
        raise ValueError("fixed verification support requires 2 to 4 atoms")
    d, r = len(x[0]), len(y[0])
    if d not in (1, 2) or r not in (1, 2):
        raise ValueError("fixed verification dimensions")
    if any(len(a) != d for a in (*x, *dx)) or any(len(a) != r for a in (*y, *dy)):
        raise ValueError("sample shape")
    for value in [*weights, *dweights, *(v for rows in (x, y, dx, dy) for row in rows for v in row)]:
        work.checked(value)
    if any(w < 0 for w in weights):
        raise ValueError("negative mass")
    W, dW = work.total(weights), work.total(dweights)
    if W <= 0:
        raise ValueError("zero mass")
    p = [work.div(w, W) for w in weights]
    dp = [work.div(work.sub(dw, work.mul(pi, dW)), W) for dw, pi in zip(dweights, p)]
    mu = [work.total(work.mul(p[i], x[i][j]) for i in range(n)) for j in range(d)]
    nu = [work.total(work.mul(p[i], y[i][j]) for i in range(n)) for j in range(r)]
    dmu = [work.total(work.add(work.mul(dp[i], x[i][j]), work.mul(p[i], dx[i][j]))
                       for i in range(n)) for j in range(d)]
    dnu = [work.total(work.add(work.mul(dp[i], y[i][j]), work.mul(p[i], dy[i][j]))
                       for i in range(n)) for j in range(r)]
    a = [[work.sub(v, mu[j]) for j, v in enumerate(row)] for row in x]
    b = [[work.sub(v, nu[j]) for j, v in enumerate(row)] for row in y]
    C = [[work.total(work.mul(p[i], work.mul(a[i][j], a[i][k]))
                     for i in range(n)) for k in range(d)] for j in range(d)]
    B = [[work.total(work.mul(p[i], work.mul(b[i][j], a[i][k]))
                     for i in range(n)) for k in range(d)] for j in range(r)]
    dC = [[work.total(work.add(
        work.mul(dp[i], work.mul(a[i][j], a[i][k])),
        work.mul(p[i], work.add(work.mul(dx[i][j], a[i][k]),
                               work.mul(a[i][j], dx[i][k]))))
        for i in range(n)) for k in range(d)] for j in range(d)]
    dB = [[work.total(work.add(
        work.mul(dp[i], work.mul(b[i][j], a[i][k])),
        work.mul(p[i], work.add(work.mul(dy[i][j], a[i][k]),
                               work.mul(b[i][j], dx[i][k]))))
        for i in range(n)) for k in range(d)] for j in range(r)]
    return {"W": W, "dW": dW, "p": p, "dp": dp, "mu": mu, "nu": nu,
            "dmu": dmu, "dnu": dnu, "a": a, "b": b, "C": C, "B": B,
            "dC": dC, "dB": dB}


def regression_tangent(m, work):
    C, B = m["C"], m["B"]
    if C[0][0] <= 0:
        raise ValueError("covariance not positive definite")
    if len(C) == 2:
        if C[0][1] != C[1][0]:
            raise ValueError("covariance not symmetric")
        det = work.sub(work.mul(C[0][0], C[1][1]), work.mul(C[0][1], C[1][0]))
        if det <= 0:
            raise ValueError("covariance not positive definite")
    inverse = inv_small(C, work)
    Z = matmul(B, inverse, work)
    ZdC = matmul(Z, m["dC"], work)
    residual_direction = [[work.sub(v, ZdC[i][j]) for j, v in enumerate(row)]
                          for i, row in enumerate(m["dB"])]
    dZ = matmul(residual_direction, inverse, work)
    return {"Z": Z, "dZ": dZ}


def reverse(m, z, G, work, mean_increment_bar=None, mean_utility_bar=None):
    p, a, b = m["p"], m["a"], m["b"]
    n, d, r = len(p), len(a[0]), len(b[0])
    h = [Q(0)] * d if mean_increment_bar is None else mean_increment_bar
    k = [Q(0)] * r if mean_utility_bar is None else mean_utility_bar
    if len(G) != r or any(len(row) != d for row in G) or len(h) != d or len(k) != r:
        raise ValueError("cotangent shape")
    D = matmul(G, inv_small(m["C"], work), work)
    M = matmul(transpose(z["Z"]), D, work)
    A = [[work.div(work.sub(Q(0), work.add(M[i][j], M[j][i])), Q(2))
          for j in range(d)] for i in range(d)]
    bp, bx, by = [], [], []
    for i in range(n):
        Aa = [work.total(work.mul(A[j][l], a[i][l]) for l in range(d)) for j in range(d)]
        Da = [work.total(work.mul(D[j][l], a[i][l]) for l in range(d)) for j in range(r)]
        DTb = [work.total(work.mul(D[j][l], b[i][j]) for j in range(r)) for l in range(d)]
        bp.append(work.total([
            work.total(work.mul(a[i][j], Aa[j]) for j in range(d)),
            work.total(work.mul(b[i][j], Da[j]) for j in range(r)),
            work.total(work.mul(h[j], a[i][j]) for j in range(d)),
            work.total(work.mul(k[j], b[i][j]) for j in range(r))]))
        bx.append([work.mul(p[i], work.add(work.add(work.mul(Q(2), Aa[j]), DTb[j]), h[j]))
                   for j in range(d)])
        by.append([work.mul(p[i], work.add(Da[j], k[j])) for j in range(r)])
    bp_mean = work.total(work.mul(pi, bar) for pi, bar in zip(p, bp))
    bw = [work.div(work.sub(bar, bp_mean), m["W"]) for bar in bp]
    return {"bar_B": D, "bar_C": A, "bar_p": bp, "bar_w": bw, "bar_x": bx, "bar_y": by}


def pairing(a, b, work):
    return work.total(work.mul(x, y) for ar, br in zip(a, b) for x, y in zip(ar, br))
