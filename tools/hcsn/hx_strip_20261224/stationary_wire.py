"""Global equilibrium inverse in a fixed contract and the sensitivity of its two anchors."""

import json
import numpy as np
from equilibrium import Stationary


class Wire(Stationary):
    def __init__(self, steady):
        super().__init__()
        c, p = self.level(0.0, 0.0)[:2] if steady else self.moments(0.0, 0.2)[1:]
        self.anchor = 8 * c + 6 * p

    def source(self, b, d):
        c, p, _, _ = self.level(b, d)
        return 0.135 * np.tanh(8 * c + 6 * p - self.anchor)

    def fixed(self, d):
        b = np.zeros_like(d)
        for n in range(100):
            y = self.source(b, d)
            # The three discounted terms in N lose a few ulps when combined.
            if abs(b - y).max() < 64 * np.finfo(y.dtype).eps:
                return y, n + 1
            b = y
        raise ArithmeticError("fixed point")

    def inverse(self, b):
        b = np.asarray(b)
        if not np.isfinite(b).all() or np.any(abs(b) >= 0.135):
            raise ValueError("boundary capacity")
        x = 0.2 - b
        a, c, p = self.mass(x).T
        H = self.anchor + np.arctanh(b / 0.135)
        H0 = (8 * c + 6 * p) / a
        if not ((H > H0) & (H < 6)).all():
            raise ValueError("infeasible duty cycle")
        v = a * (H - H0) / (0.2 * (6 - H))
        if not ((v > 0.3) & (v < 1.7)).all():
            raise ValueError("infeasible clock")
        return np.arctanh((v - 1) / 0.7) - 4 * b

    def check_inverse(self):
        d = np.linspace(-4.0, 4.0, 1601)
        b, n = self.fixed(d)
        back = self.inverse(b)
        err = float(abs(back - d).max())
        if np.any(np.diff(b) <= 0) or err > 1e-7:
            raise ArithmeticError(err)
        h = 2e-5
        high, _ = self.fixed(d + h)
        low, _ = self.fixed(d - h)
        bpart = (self.source(b + h, d) - self.source(b - h, d)) / (2 * h)
        x = 0.2 - b
        v = 1 + 0.7 * np.tanh(d + 4 * b)
        a, c, p = self.mass(x).T
        H0 = (8 * c + 6 * p) / a
        dpart = (
            0.135
            * (1 - (b / 0.135) ** 2)
            * (6 - H0)
            * (0.2 * a)
            / (a + 0.2 * v) ** 2
            * 0.7
            / np.cosh(d + 4 * b) ** 2
        )
        jac = dpart / (1 - bpart)
        mismatch = float(abs(jac - (high - low) / (2 * h)).max())
        if jac.min() <= 0 or mismatch > 1e-8:
            raise ArithmeticError("implicit derivative")
        tests = []
        for bits in (16, 24, 30):
            levels = (1 << bits) - 1
            quantized = np.rint((b + 0.135) * levels / 0.27) * 0.27 / levels - 0.135
            tests.append(dict(bits=bits, unique=len(np.unique(quantized))))
        return dict(
            residual=float(abs(self.source(b, d) - b).max()),
            n=len(d),
            iterations=n,
            max_inverse=err,
            min_jac=float(jac.min()),
            mid_jac=float(jac[800]),
            max_jac=float(jac.max()),
            max_jac_error=mismatch,
            span=float(b[-1] - b[0]),
            resolution=tests,
        )


if __name__ == "__main__":
    print(
        json.dumps(
            {k: Wire(k == "steady").check_inverse() for k in ["steady", "start"]},
            indent=2,
            allow_nan=False,
        )
    )
