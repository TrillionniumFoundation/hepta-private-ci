"""Independent 80-digit fixed-financial global-phase oracle.

All financial inputs are reconstructed as exact binary64 values through the
original full-HX closed resolvent. Candidate pricing/root code is not imported.
"""
import mpmath as mp

from hx_cost_boundary.oracle import CostOracle


STATE_NAMES = ("boundary", "boundary_squared", "value_excess", "risk", "risk_cubed")


class PhaseOracle:
    def __init__(self, parameters, *, reset_gap, delay):
        self.hx = CostOracle(parameters, reset_gap=reset_gap, delay=delay, span=.01)
        h = self.hx
        self.b, self.r, self.a, self.tau = h.b, h.r, h.a, h.tau
        self.sigma, self.mu = h.sigma, h.mu
        self.gamma, self.eta = h.gamma, h.eta
        self.s, self.a_minus, self.b_minus = h.s, h.negative, h.positive
        self.f_constant = h.f_minus/h.r
        self.f_a = h.reset_equity-self.a_minus*mp.exp(-self.gamma*self.a)
        self.kmax = self.s*self.f_a-self.f_constant
        self.k0 = self.s*h.reset_equity

    def _delta(self, c):
        # F(c)-f_minus/r, and F'(c), written without cancellation of constants.
        y = mp.exp(c)
        f_gap = self.b*y+self.b_minus*y**self.eta
        f_prime = self.b*y+self.eta*self.b_minus*y**self.eta
        discounted_reset = self.s*mp.exp(-self.gamma*(self.a-c))
        return f_gap+(1-discounted_reset)*f_prime/self.gamma

    def solve(self, ell):
        ell = mp.mpf(ell)
        if ell >= 0:
            return None
        cost = self.kmax*mp.exp(ell)
        if cost < self.k0:
            root = mp.findroot(lambda c: self.hx.cost(c, "stationary")-cost,
                               (mp.mpf(0), self.a), solver="secant",
                               tol=mp.mpf("1e-65"), maxsteps=80)
            residual = (self.hx.cost(root, "stationary")-cost)/(1+cost)
            if not (root > 0 and root < self.a and abs(residual) < mp.mpf("1e-55")):
                raise ArithmeticError("Positive full-HX oracle inverse failed")
            return root
        target = -self.kmax*mp.expm1(ell)
        log_target = mp.log(target)
        leading = self.b*(self.gamma+1)/self.gamma
        start = min(mp.mpf(-1), log_target-mp.log(leading)-1)
        root = mp.findroot(lambda c: mp.log(self._delta(c))-log_target,
                           (start, mp.mpf(0)), solver="secant",
                           tol=mp.mpf("1e-65"), maxsteps=80)
        if root > 0 or abs(mp.log(self._delta(root))-log_target) > mp.mpf("1e-55"):
            raise ArithmeticError("Log-distance oracle inverse failed")
        return root

    def evaluate(self, ell, *, x, times):
        ell, x = mp.mpf(ell), mp.mpf(x)
        times = list(map(mp.mpf, times))
        c = self.solve(ell)
        if c is None:
            return {"threshold": None,
                    "values": {name: mp.mpf(0) for name in STATE_NAMES},
                    "density": [mp.mpf(0) for _ in times]}
        y = mp.exp(c)
        rho = 1-self.s*mp.exp(-self.gamma*(self.a-c))
        if c <= 0:
            # Algebraically F'(c)*H(x-c)/gamma; the exploding A mode is absent.
            f_prime = self.b*y+self.eta*self.b_minus*y**self.eta
            excess = f_prime*mp.exp(-self.gamma*(x-c))/self.gamma
        else:
            excess = (self.a_minus+self.hx.derivative(c)*mp.exp(self.gamma*c)/self.gamma)*mp.exp(-self.gamma*x)
        boundary = self.b*y
        risk = mp.exp(-self.gamma*(x-c))/rho
        values = {"boundary": boundary, "boundary_squared": boundary**2,
                  "value_excess": excess, "risk": risk, "risk_cubed": risk**3}
        density = []
        for time in times:
            total = mp.mpf(0)
            for n in range(int(mp.floor(time/self.tau))+1):
                elapsed = time-n*self.tau
                if elapsed <= 0:
                    continue
                gap = x+n*self.a-(n+1)*c
                total += gap/(self.sigma*mp.sqrt(2*mp.pi)*elapsed**mp.mpf("1.5"))*mp.exp(
                    -(gap+self.mu*elapsed)**2/(2*self.sigma**2*elapsed))
            density.append(total)
        return {"threshold": c, "values": values, "density": density}

    def derivatives(self, ell, *, x, times):
        ell = mp.mpf(ell)
        if ell > 0:
            return {"step": None, "values": {name: mp.mpf(0) for name in STATE_NAMES},
                    "density": [mp.mpf(0) for _ in times],
                    "plus": None, "minus": None}
        if ell == 0:
            values = {name: mp.mpf(0) for name in STATE_NAMES}
            values["boundary"] = None
            if self.gamma <= 1:
                values["risk"] = None
            return {"step": None, "values": values,
                    "density": [mp.mpf(0) for _ in times],
                    "plus": None, "minus": None}
        step = mp.mpf("1e-20")*min(mp.mpf(1), abs(ell))
        plus = self.evaluate(ell+step, x=x, times=times)
        minus = self.evaluate(ell-step, x=x, times=times)
        return {
            "step": step,
            "values": {name: (plus["values"][name]-minus["values"][name])/(2*step)
                       for name in STATE_NAMES},
            "density": [(a-b)/(2*step) for a, b in zip(plus["density"], minus["density"])],
            "plus": plus, "minus": minus,
        }

    def phase_traces(self, x):
        x = mp.mpf(x)
        boundary = -self.kmax*self.gamma/(self.gamma+1)
        if self.gamma < 1:
            risk = "-infinity"
        elif self.gamma == 1:
            risk = -self.kmax/(2*self.b*mp.exp(x))
        else:
            risk = mp.mpf(0)
        return {"boundary": boundary, "risk": risk}

    def constants(self):
        return {
            "boundary": self.b, "gamma": self.gamma, "eta": self.eta,
            "k0": self.k0, "kmax": self.kmax,
            "a_minus": self.a_minus, "b_minus": self.b_minus,
        }

