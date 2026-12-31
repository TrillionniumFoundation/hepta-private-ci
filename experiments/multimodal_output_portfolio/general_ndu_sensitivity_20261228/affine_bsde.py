"""Analytic scalar NDU with a Z-dependent Lipschitz driver.

This is a continuous fixed-policy sensitivity qualification, not a trained
BSDE solver or a natural-media generator. All derivatives use one fixed
Brownian reference measure and raw-input law.
"""
from dataclasses import dataclass
import math

import numpy as np
from numpy.polynomial.hermite import hermgauss
from numpy.polynomial.legendre import leggauss


PARAMETERS = ('initial_encoder', 'drift', 'diffusion', 'driver_u',
              'driver_z', 'running_reward', 'terminal_scale')


def integrated_exponential(alpha, duration):
    """F=integral exp(alpha*t)dt and its alpha derivative, including alpha=0."""
    t = np.asarray(duration, dtype=np.float64)
    if (not math.isfinite(alpha) or abs(alpha) > 1 or not np.isfinite(t).all()
            or np.any(t < 0) or np.any(t > 2)):
        raise ValueError('finite alpha in [-1,1] and duration in [0,2] required')
    z = alpha*t
    small = np.abs(z) <= .25
    value, derivative = np.empty_like(z), np.empty_like(z)
    zs, ts = z[small], t[small]
    term, total = np.ones_like(zs), np.ones_like(zs)
    base, derivative_sum = np.full_like(zs, .5), np.full_like(zs, .5)
    for k in range(1, 18):
        term *= zs/(k+1)
        total += term
        base *= zs/(k+2)
        derivative_sum += (k+1)*base
    value[small], derivative[small] = ts*total, ts*ts*derivative_sum
    if np.any(~small):
        zl = z[~small]
        value[~small] = np.expm1(zl)/alpha
        derivative[~small] = (zl*np.exp(zl)-np.expm1(zl))/(alpha*alpha)
    return value, derivative


@dataclass(frozen=True)
class AffineDriverNdu:
    """dS=b dt+sigma dW; f=r+alpha U+beta Z; G=g*cos(S_T).

    theta=(w,b,sigma,alpha,beta,r,g), S_0=w*x, fixed raw input x.
    The finite reference numeric domain keeps coefficients moderate; it does
    not replace the continuous-model integrability and differentiation proof.
    """
    theta: tuple
    horizon: float = 1.

    def __post_init__(self):
        theta = tuple(float(value) for value in self.theta)
        if len(theta) != 7 or not all(math.isfinite(value) for value in theta):
            raise ValueError('seven finite parameters required')
        w, b, sigma, alpha, beta, r, g = theta
        if (abs(w) > 2 or abs(b) > 1 or not 0 < sigma <= 2 or abs(alpha) > 1
                or abs(beta) > 1 or abs(r) > 1 or abs(g) > 2
                or not math.isfinite(self.horizon) or not 0 < self.horizon <= 2):
            raise ValueError('outside the declared moderate F64 reference domain')
        object.__setattr__(self, 'theta', theta)

    def state(self, time, brownian, raw_input):
        w, b, sigma, *_ = self.theta
        return w*raw_input+b*time+sigma*brownian

    def value_and_z(self, time, state):
        _, b, sigma, alpha, beta, r, g = self.theta
        tau = self.horizon-np.asarray(time, dtype=np.float64)
        state = np.asarray(state, dtype=np.float64)
        if (not np.isfinite(tau).all() or not np.isfinite(state).all()
                or np.any(tau < 0) or np.any(tau > self.horizon)):
            raise ValueError('time outside the fixed horizon')
        phase = state+(b+sigma*beta)*tau
        decay = np.exp((alpha-.5*sigma*sigma)*tau)
        integrated, _ = integrated_exponential(alpha, tau)
        return g*decay*np.cos(phase)+r*integrated, -g*sigma*decay*np.sin(phase)

    def root_value(self, raw_input):
        if not math.isfinite(raw_input) or abs(raw_input) > 2:
            raise ValueError('finite raw input in [-2,2] required')
        return float(self.value_and_z(0., self.theta[0]*raw_input)[0])

    def closed_gradient(self, raw_input):
        self.root_value(raw_input)
        w, b, sigma, alpha, beta, r, g = self.theta
        t = self.horizon
        phase = w*raw_input+(b+sigma*beta)*t
        decay = math.exp((alpha-.5*sigma*sigma)*t)
        cosine, sine = math.cos(phase), math.sin(phase)
        integral, integral_derivative = integrated_exponential(alpha, t)
        return np.array([
            -g*decay*sine*raw_input,
            -g*decay*sine*t,
            -g*decay*t*(sigma*cosine+beta*sine),
            g*decay*t*cosine+r*float(integral_derivative),
            -g*sigma*decay*sine*t,
            float(integral),
            decay*cosine,
        ])

    def adjoint_gradient(self, raw_input, *, normal_order=48, time_order=32,
                         include_driver_z=True):
        """Quadrature of the adjoint identity over Brownian marginals.

        The negative ablation omits the stochastic driver-Z adjoint factor;
        it is deliberately an incorrect sensitivity for beta != 0.
        This integrates analytic U,Z, not a discretized backward solver.
        """
        self.root_value(raw_input)
        if (isinstance(normal_order, bool) or isinstance(time_order, bool)
                or not isinstance(normal_order, int) or not isinstance(time_order, int)
                or not 8 <= normal_order <= 96 or not 8 <= time_order <= 96):
            raise ValueError('quadrature orders must be integers in [8,96]')
        _, _, _, alpha, beta, _, g = self.theta
        effective_beta = beta if include_driver_z else 0.
        nodes, weights = hermgauss(normal_order)
        nodes, weights = math.sqrt(2)*nodes, weights/math.sqrt(math.pi)
        t = self.horizon
        brownian = math.sqrt(t)*nodes
        terminal_state = self.state(t, brownian, raw_input)
        terminal_state_derivative = np.stack((np.full_like(nodes, raw_input),
            np.full_like(nodes, t), brownian, np.zeros_like(nodes),
            np.zeros_like(nodes), np.zeros_like(nodes), np.zeros_like(nodes)), axis=-1)
        terminal_tangent = -g*np.sin(terminal_state)[:, None]*terminal_state_derivative
        terminal_tangent[:, 6] += np.cos(terminal_state)
        multiplier = np.exp((alpha-.5*effective_beta*effective_beta)*t+effective_beta*brownian)
        gradient = np.sum((weights*multiplier)[:, None]*terminal_tangent, axis=0)
        times, time_weights = leggauss(time_order)
        times, time_weights = (times+1)*t/2, time_weights*t/2
        brownian = np.sqrt(times[:, None])*nodes[None, :]
        states = self.state(times[:, None], brownian, raw_input)
        utility, z = self.value_and_z(times[:, None], states)
        multiplier = np.exp((alpha-.5*effective_beta*effective_beta)*times[:, None]
                            +effective_beta*brownian)
        joint_weights = time_weights[:, None]*weights[None, :]*multiplier
        gradient[3] += np.sum(joint_weights*utility)
        gradient[4] += np.sum(joint_weights*z)
        gradient[5] += np.sum(joint_weights)
        if not np.isfinite(gradient).all():
            raise ArithmeticError('nonfinite quadrature gradient')
        return gradient
