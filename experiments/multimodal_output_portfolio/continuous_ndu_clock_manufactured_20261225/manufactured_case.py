"""Fixed analytic manufactured formula, evaluated with the host math library."""
import math
from clock_kernel import RHO, KAPPA, A

T = 1.
TERMINAL_BOUND = .5
FORCING_BOUND = 3.


def formula(t, x):
    if not (0. <= t <= T and 0. <= x < 1.):
        raise ValueError("Registered periodic space/time point required")
    angle = 2*math.pi*x
    sine, cosine = math.sin(angle), math.cos(angle)
    value = .3+.1*sine+.02*t
    vx = .2*math.pi*cosine
    vxx = -.4*math.pi*math.pi*sine
    forcing = -.02-.5*vxx+RHO*value+KAPPA*value**3+A*vx*vx
    if not (math.isfinite(value) and math.isfinite(forcing)
            and abs(value) <= TERMINAL_BOUND and abs(forcing) <= FORCING_BOUND):
        raise ArithmeticError("Manufactured formula violated its declared envelope")
    return value, forcing


def retained_formula(t, x, store):
    store.formula_entered += 1
    store.pending = {"kind":"manufactured_formula","t":t,"x":x}
    result = formula(t,x)
    store.formula_returned += 1
    store.pending = None
    return result
