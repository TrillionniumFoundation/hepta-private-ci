#!/usr/bin/env python3
"""A new HX margin family with a three-coordinate analytic Jacobian.

Coordinates: positive C, positive zeta, finite z_alpha. The financial shape
and epsilon are fixed. This module does not implement their derivatives.
The float64 contract rejects a value if its strict final domain or complete
finite Jacobian cannot be represented. Chi and beta define the mathematical
family; no post-evaluation floor or clipping is added.
"""
from dataclasses import asdict, dataclass
from functools import lru_cache
import hashlib
import importlib.util
import math
from pathlib import Path
import sys


REFERENCE_SHA256 = "076a03c558e1667c4ac68c3f2675b4d14bb056ac01610316018195963664ae18"
INPUT_NAMES = ("C", "zeta", "z_alpha")
OUTPUT_NAMES = ("P", "alpha", "b", "R")
BETA = 1023.0 / 1024.0


def _load_reference():
    path = Path(__file__).resolve().parent.parent / "hx_exact_reference.py"
    if hashlib.sha256(path.read_bytes()).hexdigest() != REFERENCE_SHA256:
        raise RuntimeError("the pinned sibling HX reference has changed")
    name = "_hcsn_hx_admissible_map_v2_pinned_reference"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_hx = _load_reference()


class NumericalAdmissionError(ArithmeticError):
    """The exact family may be valid, but float64 cannot retain this call's domain."""


@dataclass(frozen=True)
class PhysicalShape:
    r: float = 0.05
    delta: float = 0.02
    sigma: float = 0.25
    maturity: float = 2.0
    tax: float = 0.25
    liquidity: float = 0.02

    def reference_parameters(self):
        # Coupon, principal, and recovery do not enter the fixed moments.
        par = _hx.Parameters(**asdict(self), coupon=1.0, principal=1.0, recovery=0.5)
        par.validate()
        return par


@dataclass(frozen=True)
class FixedShape:
    m: float
    q: float
    eta: float
    gamma: float
    I_F: float
    I_G: float
    J: float
    A0: float
    n_C: float
    epsilon: float
    chi: float
    u: float
    v: float


@dataclass(frozen=True)
class MapResult:
    values: tuple[float, float, float, float]
    jacobian: tuple[tuple[float, float, float], ...]
    diagnostics: dict

    def as_dict(self):
        return {
            "input_names": list(INPUT_NAMES),
            "output_names": list(OUTPUT_NAMES),
            "values": dict(zip(OUTPUT_NAMES, self.values)),
            "jacobian": [list(row) for row in self.jacobian],
            "diagnostics": self.diagnostics,
        }

    def jvp(self, direction):
        if len(direction) != 3 or not all(math.isfinite(float(x)) for x in direction):
            raise ValueError("JVP direction must contain three finite coordinates")
        result = tuple(math.fsum(a * float(v) for a, v in zip(row, direction))
                       for row in self.jacobian)
        if not all(math.isfinite(x) for x in result):
            raise NumericalAdmissionError("JVP is not representable as finite float64")
        return result


def _positive_finite(values, label):
    if not all(math.isfinite(v) and v > 0 for v in values):
        raise NumericalAdmissionError(label)


def _harmonic_lower(a, b):
    _positive_finite((a, b), "harmonic inputs must be finite and positive")
    small, large = (a, b) if a <= b else (b, a)
    return small / (1.0 + small / large)


@lru_cache(maxsize=64)
def fixed_shape(shape: PhysicalShape, epsilon: float) -> FixedShape:
    """Reuse only the frozen reference's finite-maturity first-passage moments."""
    epsilon = float(epsilon)
    if not math.isfinite(epsilon) or epsilon <= 0:
        raise ValueError("epsilon must be finite and positive")
    par = shape.reference_parameters()
    fi, gi = map(float, _hx.boundary_moments(par))
    q, m = par.q, par.maturity
    j = math.fsum((-math.expm1(-q * m) / par.eta,
                   math.exp(-q * m) * fi))
    a0 = 0.5 * par.sigma**2 * (par.gamma + 1.0)
    nc = math.fsum(((1.0 - par.tax) / par.eta, (gi - j) / (m * q)))
    chi = math.hypot(1.0, nc) / 1024.0
    t = math.hypot(nc, epsilon)
    if nc >= 0:
        large = t + nc
        small = epsilon * (epsilon / large)
        u, v = 0.5 * small, 0.5 * large
    else:
        large = t - nc
        small = epsilon * (epsilon / large)
        u, v = 0.5 * large, 0.5 * small
    _positive_finite((fi, gi, j, a0, chi, u, v), "fixed moments or positive transform are not representable")
    if not all(math.isfinite(x) for x in (par.eta, par.gamma, nc)):
        raise NumericalAdmissionError("nonfinite fixed-shape constant")
    return FixedShape(m, q, par.eta, par.gamma, fi, gi, j, a0, nc, epsilon, chi, u, v)


def evaluate(C: float, zeta: float, z_alpha: float, *,
             shape: PhysicalShape = PhysicalShape(), epsilon: float = 1e-3) -> MapResult:
    """Return (P, alpha, b, R), a 4x3 Jacobian, and strict-domain diagnostics.

    The derivatives hold shape and epsilon fixed. The candidate contains no
    autodiff, numerical differences, root solving, or training step.
    """
    C, zeta, z_alpha = map(float, (C, zeta, z_alpha))
    if not all(math.isfinite(x) for x in (C, zeta, z_alpha)) or C <= 0 or zeta <= 0:
        raise ValueError("C and zeta must be positive finite; z_alpha must be finite")
    try:
        f = fixed_shape(shape, float(epsilon))
        P = (f.m / f.J) * math.fsum((zeta, C * (f.u + f.chi)))
        N = math.fsum((zeta, C * (f.v + f.chi)))
        p, g = P / f.m, C / (f.m * f.q)
        _positive_finite((P, N, p, g), "positive debt or numerator output is not representable")
        mh = _harmonic_lower(p, g)
        H = f.m * f.A0 * mh

        # Homogeneous coordinates remove avoidable large/small common C scales.
        x, k, K = zeta / C, 1.0 / (f.m * f.q), f.m * f.A0
        pbar, n = (x + f.u + f.chi) / f.J, x + f.v + f.chi
        h = _harmonic_lower(pbar, k)
        den = n + K * h
        e = math.exp(-abs(z_alpha))
        lam = 1.0 / (1.0 + e) if z_alpha >= 0 else e / (1.0 + e)
        lam_prime = e / (1.0 + e)**2
        alpha = BETA * lam * ((K * h) / den)
        den_b = f.A0 + alpha * f.I_G / f.m
        b = N / den_b
        R = alpha * b / f.m
        _positive_finite((mh, H, alpha, b, R), "recovery map is not finite and strictly positive")
        if not (alpha < BETA and R < BETA * mh and mh < min(p, g)
                and N >= C * f.chi):
            raise NumericalAdmissionError("strict margin-family inequalities cannot be represented")

        # Exact alpha_x = lambda K (h' n - h)/(n+Kh)^2, with its
        # h' n - h cancellation removed using v-u=n_C.
        inner = math.fsum((k * f.n_C / f.J, -pbar * pbar))
        alpha_x = ((BETA * lam * K * k) * (inner / (pbar + k)**2)) / den**2
        da = (-(x * alpha_x) / C, alpha_x / C, BETA * lam_prime * (K * h) / den)
        dP = (f.m * (f.u + f.chi) / f.J, f.m / f.J, 0.0)
        dN = (f.v + f.chi, 1.0, 0.0)
        db = tuple(math.fsum((ng, -(b * f.I_G / f.m) * ag)) / den_b
                   for ng, ag in zip(dN, da))
        den_r = K + alpha * f.I_G
        n_minus_rig = N * (K / den_r)
        dR = tuple(math.fsum((alpha * ng, n_minus_rig * ag)) / den_r
                   for ng, ag in zip(dN, da))
        jac = (dP, da, db, dR)
        if not all(math.isfinite(a) for row in jac for a in row):
            raise NumericalAdmissionError("complete Jacobian is not representable as finite float64")

        upper1 = alpha * (N / K)
        upper2 = BETA * mh * (n / den)
        chain = (R, upper1, upper2, BETA * mh, BETA * min(p, g), min(p, g))
        diagnostics = {
            "fixed_shape": asdict(f), "N": N, "p": p, "g": g,
            "M_h": mh, "H": H, "sigmoid": lam, "beta": BETA,
            "sigmoid_derivative": lam_prime,
            "strict_final_domain": True,
            "intermediate_chain": list(chain),
            "intermediate_chain_strict": [a < bb for a, bb in zip(chain, chain[1:])],
            "R_over_M_h": R / mh,
            "M_h_over_min_limit": mh / min(p, g),
            "R_over_min_limit": R / min(p, g),
            "alpha_over_beta": alpha / BETA,
            "R_over_beta_M_h": R / (BETA * mh),
            "N_over_C_chi": N / (C * f.chi),
        }
        return MapResult((P, alpha, b, R), jac, diagnostics)
    except NumericalAdmissionError:
        raise
    except (OverflowError, ZeroDivisionError, FloatingPointError) as exc:
        raise NumericalAdmissionError("arithmetic representability failure: " + type(exc).__name__) from exc


def jvp(C, zeta, z_alpha, direction, *, shape=PhysicalShape(), epsilon=1e-3):
    """Evaluate the complete declared map and its directional derivative."""
    result = evaluate(C, zeta, z_alpha, shape=shape, epsilon=epsilon)
    return result.values, result.jvp(direction)
