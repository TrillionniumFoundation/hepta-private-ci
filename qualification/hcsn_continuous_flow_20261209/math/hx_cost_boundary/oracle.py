"""Independent 80-digit full-HX reference for the local cost qualification."""
from types import SimpleNamespace

import mpmath as mp

from qualify_hx_price_gradient_v3_exact_binary import ExactBinaryCell


class CostOracle:
    def __init__(self, parameters, *, reset_gap, delay, span):
        mapping = {
            "r": "rate", "delta": "dividend", "sigma": "volatility",
            "coupon": "annual_coupon", "principal": "aggregate_face",
            "maturity": "maturity", "recovery": "recovery", "tax": "tax",
            "liquidity": "premium",
        }
        legacy = SimpleNamespace(**{old: float(getattr(parameters, new))
                                    for new, old in mapping.items()})
        self.cell = ExactBinaryCell(legacy)
        self.b = self.cell.boundary
        self.r = self.cell.p["rate"]
        self.delta = self.cell.p["dividend"]
        self.sigma = self.cell.p["volatility"]
        self.mu = self.cell.mu
        self.eta = self.cell.pos
        self.gamma = -self.cell.neg
        self.a = mp.mpf(float(reset_gap))
        self.tau = mp.mpf(float(delay))
        self.span = mp.mpf(float(span))
        self.s = mp.exp(-self.r*self.tau)
        self.f_minus = self.cell.recovery-self.cell.overhead
        constant = self.f_minus/self.r
        self.negative = ((1-self.eta)*self.b-self.eta*constant)/(self.gamma+self.eta)
        self.positive = (-(1+self.gamma)*self.b-self.gamma*constant)/(self.gamma+self.eta)
        self.reset_equity = self.extension(self.a)

    def extension(self, x):
        x = mp.mpf(x)
        if x > 0:
            return self.cell.equity(x)
        if x == 0:
            return mp.mpf(0)
        return (self.b*mp.exp(x)+self.f_minus/self.r
                +self.negative*mp.exp(-self.gamma*x)
                +self.positive*mp.exp(self.eta*x))

    def derivative(self, x):
        x = mp.mpf(x)
        if x > 0:
            return self.cell.equity(x, True)
        if x == 0:
            return mp.mpf(0)
        return (self.b*mp.exp(x)-self.gamma*self.negative*mp.exp(-self.gamma*x)
                +self.eta*self.positive*mp.exp(self.eta*x))

    def boundary_value(self, c):
        return self.extension(c)+self.derivative(c)/self.gamma

    def rho(self, c):
        return 1-self.s*mp.exp(-self.gamma*(self.a-c))

    def cost(self, c, semantic, next_continuation=None):
        if semantic == "stationary":
            return (self.s*self.reset_equity-self.extension(c)
                    -self.derivative(c)*self.rho(c)/self.gamma)
        return self.s*mp.mpf(next_continuation)-self.boundary_value(c)

    def solve(self, cost, semantic, *, guess, next_continuation=None):
        cost = mp.mpf(cost)
        delta = self.span/10
        root = mp.findroot(
            lambda c: self.cost(c, semantic, next_continuation)-cost,
            (mp.mpf(guess)-delta, mp.mpf(guess)+delta),
            solver="secant", tol=mp.mpf("1e-60"), maxsteps=60,
        )
        if not (-self.span < root < self.span):
            raise ArithmeticError("Independent oracle left the registered local branch")
        if abs(self.cost(root, semantic, next_continuation)-cost) > mp.mpf("1e-55"):
            raise ArithmeticError("Independent oracle inversion residual failed")
        return root

    def value(self, c, x):
        x = mp.mpf(x)
        if x <= c:
            return self.boundary_value(c)
        return (self.extension(x)+self.derivative(c)/self.gamma
                *mp.exp(-self.gamma*(x-c)))

    def risk(self, c, x, semantic):
        x = mp.mpf(x)
        hit = mp.exp(-self.gamma*(x-c)) if x > c else mp.mpf(1)
        return hit/self.rho(c) if semantic == "stationary" else hit

    def raw_candidate_value(self, c, coefficient, x):
        return self.extension(x)+mp.mpf(coefficient)*mp.exp(-self.gamma*mp.mpf(x))

    def flow(self, c, x, t):
        c, x, t = mp.mpf(c), mp.mpf(x), mp.mpf(t)
        if x <= c:
            raise ValueError("Strictly positive initial active gap required")
        density, count = mp.mpf(0), mp.mpf(0)
        terms = int(mp.floor(t/self.tau))+1
        normal = lambda z: mp.erfc(-z/mp.sqrt(2))/2
        for n in range(terms):
            elapsed = t-n*self.tau
            if elapsed <= 0:
                continue
            gap = x+n*self.a-(n+1)*c
            root = self.sigma*mp.sqrt(elapsed)
            z1 = -(gap+self.mu*elapsed)/root
            z2 = (self.mu*elapsed-gap)/root
            density += gap/(self.sigma*mp.sqrt(2*mp.pi)*elapsed**mp.mpf("1.5"))*mp.exp(-z1*z1/2)
            count += normal(z1)+mp.exp(-2*self.mu*gap/self.sigma**2)*normal(z2)
        return density, count

