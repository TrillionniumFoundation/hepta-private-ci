"""Fixed public numerical objectives; no natural-media task is represented."""
import numpy as np

from .solver import Driver, Problem


def nonlinear_control():
    return Problem(
        terminal=lambda x: np.sin(x)+0.3*np.cos(2*x),
        drift=lambda x, a: 0.35*a+0.10*np.sin(x),
        reward=lambda t, x, a: 0.15*np.cos(x)+0.08*a*np.sin(2*x)-0.06*a*a,
        driver=Driver(alpha=-0.2, kappa=0.35, beta=0.45),
    )


def linear_reference(*, beta=0.4, alpha=-0.15):
    return Problem(
        terminal=lambda x: np.cos(x)+0.2*np.sin(2*x),
        drift=lambda x, a: 0.23,
        reward=lambda t, x, a: 0.07,
        driver=Driver(alpha=alpha, kappa=0.0, beta=beta, z_link="linear"),
        actions=(0.0,), horizon=0.7, sigma=0.8,
    )


def linear_exact(problem, x, time=0.0):
    """Qualification oracle only; solver.py never imports this function."""
    tau = problem.horizon-time
    alpha, beta, sigma = problem.driver.alpha, problem.driver.beta, problem.sigma
    phase = x+(0.23+beta*sigma)*tau
    forcing = tau if alpha == 0 else np.expm1(alpha*tau)/alpha
    value = (np.exp((alpha-sigma*sigma/2)*tau)*np.cos(phase)
             +0.2*np.exp((alpha-2*sigma*sigma)*tau)*np.sin(2*phase)+0.07*forcing)
    z = sigma*(-np.exp((alpha-sigma*sigma/2)*tau)*np.sin(phase)
               +0.4*np.exp((alpha-2*sigma*sigma)*tau)*np.cos(2*phase))
    return value, z
