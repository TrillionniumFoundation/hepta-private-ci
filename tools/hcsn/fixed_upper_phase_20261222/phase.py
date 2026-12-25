"""A new deterministic two-state phase model using fixed-H Call/Risk fields.

This is not the finance model's dynamics or the probability renewal law.
The fixed boundary defines smooth bounded channels; v is an added recovery
state. No reset, refractory queue, or discrete backward pass is implied.
"""
from dataclasses import dataclass, field
import math
from pathlib import Path
import sys
import numpy as np
from scipy.integrate import solve_ivp

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE/'fixed_upper_cost_20261222'))
from fixed_upper import FixedUpperModel


@dataclass(frozen=True)
class PhaseCell:
    model: FixedUpperModel = field(default_factory=FixedUpperModel)
    boundary: float = -.5
    restoring: float = 1.
    damping: float = .1
    epsilon: float = .1
    gamma: float = 1.
    profile = 'hepta.hcsn.fixed-H.two-state-call-risk-phase.research.v1'

    def __post_init__(self):
        values = (self.boundary, self.restoring, self.damping, self.epsilon, self.gamma)
        if not all(math.isfinite(v) for v in values) or self.restoring < 0:
            raise ValueError('finite parameters and nonnegative Call weight required')
        if min(self.damping, self.epsilon, self.gamma) <= 0:
            raise ValueError('positive damping and recovery parameters required')
        scalar = self.model.fields(self.boundary)
        if scalar.cost <= 0:
            raise ValueError('the borrowed stationary fields require positive compatible cost here')
        normalizer = scalar.call(self.model.upper)
        gap = scalar._one_minus_hitting(self.model.reset)
        amplitude = self.model.missing/(self.model.missing+self.model.survival*gap*gap)
        object.__setattr__(self, 'scalar', scalar)
        object.__setattr__(self, 'normalizer', normalizer)
        object.__setattr__(self, 'risk_amplitude', amplitude)
        object.__setattr__(self, 'risk_upper', scalar.risk(self.model.upper))

    def configuration(self):
        return dict(profile=self.profile, physics=vars(self.model), boundary=self.boundary,
            restoring=self.restoring, damping=self.damping, epsilon=self.epsilon, gamma=self.gamma,
            extension='endpoint constants; globally C1, generally not C2')

    def channels(self, x):
        """Return c, p, c', p'; constants outside [b,H] give a C1 extension."""
        if not math.isfinite(x):
            raise ValueError('finite phase state required')
        if x <= self.boundary:
            return 0., self.risk_amplitude, 0., 0.
        if x >= self.model.upper:
            return 1., self.risk_upper, 0., 0.
        f = self.scalar
        h, gap = f.hitting(x), f._one_minus_hitting(x)
        return (f.call(x)/self.normalizer, self.risk_amplitude*h*(2-h),
                f.call_slope(x)/self.normalizer, 2*self.risk_amplitude*gap*f.hitting_slope(x))

    def jet(self, x):
        """Interior analytic channel derivatives through order three."""
        if not self.boundary < x < self.model.upper:
            raise ValueError('higher channel jets require an interior point')
        f = self.scalar
        y, rp, rn = x-self.boundary, f.p, f.n
        denominator = rp-rn*f.z
        hn = rp*math.exp(rn*y)/denominator
        hp = -rn*math.exp(rn*f.length-rp*(self.model.upper-x))/denominator
        h1 = f.hitting_slope(x)
        h2, h3 = rn**2*hn+rp**2*hp, rn**3*hn+rp**3*hp
        gap = f._one_minus_hitting(x)
        ap, bn = f._terms(y, self.model.upper-x)
        c, p, c1, p1 = self.channels(x)
        c2 = f.call_curvature(x)/self.normalizer
        c3 = -self.model.reward/self.model.discount*(rp*rp*ap+rn*rn*bn)/self.normalizer
        p2 = 2*self.risk_amplitude*(gap*h2-h1*h1)
        p3 = 2*self.risk_amplitude*(gap*h3-3*h1*h2)
        return np.array([[c, p], [c1, p1], [c2, p2], [c3, p3]])

    def equilibrium_drive(self, xi, risk_weight):
        c, p, _, _ = self.channels(xi)
        return (self.damping+1/self.gamma)*xi+self.restoring*c+risk_weight*p

    def hopf(self, xi):
        jet = self.jet(xi)
        a = self.epsilon*self.gamma
        omega2 = self.epsilon-a*a
        if omega2 <= 0 or not jet[1, 1] < 0:
            raise ValueError('nondegenerate interior Hopf prerequisites are unresolved')
        critical = (a+self.damping+self.restoring*jet[1, 0])/(-jet[1, 1])
        f2 = -self.restoring*jet[2, 0]-critical*jet[2, 1]
        f3 = -self.restoring*jet[3, 0]-critical*jet[3, 1]
        coefficient = (f3+a/omega2*f2*f2)/16
        slope_bound = self.risk_amplitude*(-self.scalar.n)/2
        return dict(xi=xi, critical_risk_weight=float(critical), a=a, omega=math.sqrt(omega2),
            omega_squared=omega2, f_second=float(f2), f_third=float(f3),
            radial_cubic=float(coefficient), transversality_fixed_equilibrium=float(-jet[1, 1]/2),
            transversality_fixed_input=float((-jet[1, 1]+f2*jet[0, 1]/(a-1/self.gamma))/2),
            transversality_input_at_fixed_weight=float(f2/(2*(1/self.gamma-a))),
            critical_input=float(self.equilibrium_drive(xi, critical)),
            risk_slope_upper_bound=slope_bound,
            unique_equilibrium_margin=float(self.damping+1/self.gamma-critical*slope_bound))

    def rhs(self, time, state, *, risk_weight, drive):
        x, v = state
        c, p, _, _ = self.channels(float(x))
        return np.array([drive-self.damping*x-self.restoring*c-risk_weight*p-v,
                         self.epsilon*(x-self.gamma*v)])

    def poincare(self, xi, risk_weight, radius, *, rtol=3e-12, atol=1e-13):
        """One positive-Y section return in canonical coordinates at this center.

        The drive is chosen so xi remains an equilibrium. The coordinate
        transform uses a=epsilon*gamma and omega=sqrt(epsilon-a*a), even
        away from the critical risk weight. The third integrated variable is
        the divergence integral, not an extra physical neuron state.
        """
        if not math.isfinite(radius) or radius <= 0 or risk_weight < 0:
            raise ValueError('positive finite section radius and nonnegative risk weight required')
        info = self.hopf(xi)
        a, omega = info['a'], info['omega']
        period0 = 2*math.pi/omega
        c0, p0, _, _ = self.channels(xi)
        def rhs(time, state):
            x, y, integral = state
            c, p, c1, p1 = self.channels(xi+float(x))
            nonlinear = -(self.damping+a)*x-self.restoring*(c-c0)-risk_weight*(p-p0)
            divergence = -self.damping-self.restoring*c1-risk_weight*p1-a
            return [-omega*y+nonlinear, omega*x-a/omega*nonlinear, divergence]
        def section(time, state):
            return state[1]
        section.direction = 1
        solution = solve_ivp(rhs, (0, 2*period0), [radius, 0., 0.], method='DOP853',
            events=section, dense_output=True, max_step=period0/100, rtol=rtol, atol=atol)
        if not solution.success:
            raise ArithmeticError(solution.message)
        eligible = np.flatnonzero(solution.t_events[0] > .1*period0)
        if not len(eligible):
            raise ArithmeticError('no full positive section return resolved')
        index = int(eligible[0])
        period = float(solution.t_events[0][index])
        returned = solution.y_events[0][index]
        if returned[0] <= 0:
            raise ArithmeticError('section orientation differs from the positive-radius contract')
        sample_times = np.linspace(0, period, 513)
        canonical = solution.sol(sample_times)
        physical = np.column_stack((xi+canonical[0],
            xi/self.gamma+a*canonical[0]+omega*canonical[1]))
        return dict(radius=radius, returned_radius=float(returned[0]),
            displacement=float(returned[0]-radius), period=period,
            divergence_integral=float(returned[2]), function_evaluations=solution.nfev,
            minimum_sampled_x=float(physical[:, 0].min()), maximum_sampled_x=float(physical[:, 0].max()),
            rtol=rtol, atol=atol), sample_times, physical
