"""Independent 80-digit fixed-point oracle for individual feedback blocks."""
import mpmath as mp

from hx_cost_boundary.oracle import CostOracle


class FeedbackOracle:
    def __init__(self, block):
        p = block.cell.parameters
        self.hx = CostOracle(p, reset_gap=block.cell.a, delay=block.cell.tau,
                             span=block.cell.span)
        self.x = mp.mpf(block.x)
        self.c_min = mp.mpf(block.c_min)
        self.c_max = mp.mpf(block.c_max)
        # These are explicit binary64 controller constants in this API.
        self.k_low = mp.mpf(block.k_low)
        self.k_high = mp.mpf(block.k_high)
        self.delta_k = self.k_high-self.k_low

    def family(self, c):
        return {
            "threshold": c, "cost": self.hx.cost(c, "stationary"),
            "value": self.hx.value(c, self.x),
            "risk": self.hx.risk(c, self.x, "stationary"),
            "message": mp.expm1(c)/self.hx.span,
        }

    def solve(self, z, g_e, g_n):
        z, g_e, g_n = map(mp.mpf, (z, g_e, g_n))
        def residual(c):
            row = self.family(c)
            argument = z+g_e*row["value"]-g_n*row["risk"]
            mapped = self.k_low+self.delta_k/(1+mp.exp(-argument))
            return row["cost"]-mapped
        c = mp.findroot(residual, (self.c_min/2, self.c_max/2),
                        solver="secant", tol=mp.mpf("1e-60"), maxsteps=60)
        if not (self.c_min < c < self.c_max) or abs(residual(c)) > mp.mpf("1e-55"):
            raise ArithmeticError("Independent block oracle left its domain or failed residual")
        row = self.family(c)
        row["residual"] = residual(c)
        return row

    def derivative(self, z, g_e, g_n, coordinate):
        values = list(map(mp.mpf, (z, g_e, g_n)))
        step = mp.mpf("1e-18")*max(mp.mpf(1), abs(values[coordinate]))
        plus, minus = values.copy(), values.copy()
        plus[coordinate] += step
        minus[coordinate] -= step
        return (self.solve(*plus)["message"]-self.solve(*minus)["message"])/(2*step), step

    def bounds(self, g_e, g_n):
        h = self.hx
        q_min = h.b*(h.gamma+1)*mp.exp(self.c_min)
        rho_min = 1-h.s*mp.exp(-h.gamma*(h.a-self.c_max))
        n_max = mp.exp(-h.gamma*(self.x-self.c_max))/rho_min
        m_n = h.gamma**2*n_max/(rho_min**2*q_min)
        budget = self.delta_k/4*(mp.mpf(g_e)*n_max+mp.mpf(g_n)*m_n)
        return {"q_min": q_min, "rho_min": rho_min, "n_max": n_max,
                "m_n": m_n, "q_bound": budget}

