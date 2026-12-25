"""Unique-root implicit Euler for fixed-field two-state phase cells."""
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import sys
from types import MappingProxyType
import numpy as np
from scipy.optimize import brentq

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE/'fixed_upper_phase_20261222'))
from phase import PhaseCell


def frozen(value):
    a = np.asarray(value, dtype=np.float64, order='C')
    return np.frombuffer(a.tobytes(), dtype=np.float64).reshape(a.shape)


def checked(value, shape, name):
    a = np.asarray(value, dtype=np.float64)
    if a.shape != tuple(shape) or not np.all(np.isfinite(a)):
        raise ValueError(f'{name} requires finite shape {tuple(shape)}')
    return frozen(a)


@dataclass(frozen=True)
class Step:
    signature: str
    before: np.ndarray
    drive: np.ndarray
    after: np.ndarray
    root_slope: np.ndarray
    root_residual: np.ndarray
    dynamic_residual: np.ndarray
    root_brackets: np.ndarray
    energy_before: np.ndarray
    energy_after: np.ndarray
    energy_upper: np.ndarray
    function_evaluations: int


@dataclass(frozen=True)
class ImplicitLayer:
    cells: tuple = field(default_factory=lambda: tuple(PhaseCell() for _ in range(3)))
    risk_weights: tuple = (6.2594850859985565,)*3
    h: float = .1
    profile = 'hepta.hcsn.fixed-H.phase.implicit-euler.unique-root.v1'

    def __post_init__(self):
        cells, weights = tuple(self.cells), tuple(float(v) for v in self.risk_weights)
        if not cells or len(cells) != len(weights) or not all(isinstance(c, PhaseCell) for c in cells):
            raise ValueError('one PhaseCell and risk weight per coordinate required')
        if isinstance(self.h, bool) or not math.isfinite(self.h) or self.h <= 0:
            raise ValueError('finite positive timestep required')
        if not all(math.isfinite(v) and v >= 0 for v in weights):
            raise ValueError('finite nonnegative risk weights required')
        den = np.array([1+self.h*c.epsilon*c.gamma for c in cells])
        d = np.array([1+self.h*c.damping+self.h**2*c.epsilon/v for c, v in zip(cells, den)])
        sp = np.array([c.risk_amplitude*(-c.scalar.n)/2 for c in cells])
        margin = d-self.h*np.asarray(weights)*sp
        if not np.all(np.isfinite([den, d, sp, margin])) or np.any(margin <= 0):
            raise ValueError('finite strictly positive global root monotonicity margin required')
        object.__setattr__(self, 'cells', cells)
        object.__setattr__(self, 'risk_weights', weights)
        object.__setattr__(self, 'h', float(self.h))
        for name, value in (('denominator', den), ('d', d), ('slope_bound', sp), ('margin', margin)):
            object.__setattr__(self, name, frozen(value))

    @property
    def width(self):
        return len(self.cells)

    def configuration(self):
        return dict(profile=self.profile, h=self.h, risk_weights=self.risk_weights,
                    cells=[c.configuration() for c in self.cells])

    def signature(self):
        return json.dumps(self.configuration(), sort_keys=True, separators=(',', ':'), allow_nan=False)

    def step(self, before, drive):
        before = checked(before, (self.width, 2), 'old state')
        drive = checked(drive, (self.width,), 'held drive')
        after, dynamics = np.empty_like(before), np.empty_like(before)
        slopes, residuals = np.empty(self.width), np.empty(self.width)
        brackets = np.empty_like(before)
        old_energy, new_energy, upper_energy = [np.empty(self.width) for _ in range(3)]
        evaluations = 0
        for j, (cell, weight) in enumerate(zip(self.cells, self.risk_weights)):
            x, v = before[j]
            h, den, d = self.h, self.denominator[j], self.d[j]
            rhs = x+h*drive[j]-h*v/den
            low, high = (rhs-h*(cell.restoring+weight*cell.risk_amplitude))/d, rhs/d
            if not all(math.isfinite(t) for t in (rhs, low, high)):
                raise ArithmeticError('root bracket exceeds floating-point range')
            def equation(z):
                nonlocal evaluations
                evaluations += 1
                c, p, _, _ = cell.channels(float(z))
                return float(d*z+h*cell.restoring*c+h*weight*p-rhs)
            fl, fu = equation(low), equation(high)
            for _ in range(16):
                if fl <= 0 <= fu:
                    break
                if fl > 0:
                    low = math.nextafter(low, -math.inf)
                    fl = equation(low)
                if fu < 0:
                    high = math.nextafter(high, math.inf)
                    fu = equation(high)
            if not fl <= 0 <= fu:
                raise ArithmeticError('rounded root bracket is unresolved')
            if fl == 0:
                z = low
            elif fu == 0:
                z = high
            else:
                z = brentq(equation, low, high, xtol=5e-324, rtol=4*math.ulp(1.), maxiter=200)
            candidates = (z, math.nextafter(z, -math.inf), math.nextafter(z, math.inf))
            z = min(candidates, key=lambda value: abs(equation(value)))
            c, p, c1, p1 = cell.channels(float(z))
            gp = d+h*cell.restoring*c1+h*weight*p1
            if not math.isfinite(gp) or gp <= 0:
                raise ArithmeticError('positive implicit derivative is unresolved')
            vn = (v+h*cell.epsilon*z)/den
            after[j] = z, vn
            slopes[j], residuals[j], brackets[j] = gp, equation(z), (low, high)
            field = cell.rhs(0., after[j], risk_weight=weight, drive=drive[j])
            dynamics[j] = after[j]-before[j]-h*field
            old_energy[j] = (cell.epsilon*x*x+v*v)/2
            new_energy[j] = (cell.epsilon*z*z+vn*vn)/2
            force = abs(drive[j])+cell.restoring+weight*cell.risk_amplitude
            constant = cell.epsilon*force**2/(2*cell.damping)
            decay = min(cell.damping, 2*cell.epsilon*cell.gamma)
            correction = cell.epsilon*abs(z*dynamics[j, 0])+abs(vn*dynamics[j, 1])
            upper_energy[j] = (old_energy[j]+h*constant+correction)/(1+h*decay)
        if not all(np.all(np.isfinite(a)) for a in (after, slopes, residuals, dynamics, upper_energy)):
            raise ArithmeticError('implicit state or evidence exceeds floating-point range')
        return Step(self.signature(), before, drive, frozen(after), frozen(slopes),
                    frozen(residuals), frozen(dynamics), frozen(brackets),
                    frozen(old_energy), frozen(new_energy), frozen(upper_energy), evaluations)

    def pullback(self, step, terminal):
        if not isinstance(step, Step) or step.signature != self.signature():
            raise ValueError('step belongs to a different implicit configuration')
        terminal = checked(terminal, (self.width, 2), 'terminal cotangent')
        old, drive = np.empty_like(terminal), np.empty(self.width)
        for j, cell in enumerate(self.cells):
            gx, gv = terminal[j]
            den, gp = self.denominator[j], step.root_slope[j]
            r = gx+self.h*cell.epsilon*gv/den
            old[j] = r/gp, gv/den-self.h*r/(den*gp)
            drive[j] = self.h*r/gp
        return MappingProxyType(dict(state=frozen(old), drive=frozen(drive)))
