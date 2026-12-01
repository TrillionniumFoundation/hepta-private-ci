"""Explicit radial tail envelopes for fixed-covariance Brownian drift scores.

The formulas are mathematical bounds on exact positive endpoint measures.
This FP64 implementation is not outward-rounded and does not include kernel
spectral, quadrature, or floating-point error. Positive underflow raises.
"""

import numpy as np
from scipy.special import gammaincc, gammaln, ndtr


def chi_tail_moment(dimension, power, radius):
    """E[chi_dimension**power ; chi_dimension > radius], power >= 0."""
    if int(dimension) != dimension or dimension < 1 or power < 0 or radius < 0:
        raise ValueError("Require integer dimension >= 1, power >= 0, radius >= 0.")
    shape = (dimension+power)/2
    value = np.exp(power*np.log(2)/2+gammaln(shape)-gammaln(dimension/2))
    value *= gammaincc(shape, radius*radius/2)
    if not np.isfinite(value) or value <= 0:
        raise FloatingPointError("Positive chi tail is not represented in FP64; use log/arbitrary precision.")
    return float(value)


def whiten(initial, drift, time, covariance, extra_radius):
    initial, drift = np.asarray(initial, float), np.asarray(drift, float)
    covariance = np.asarray(covariance, float)
    dimension = len(initial)
    if (drift.shape != initial.shape or covariance.shape != (dimension, dimension)
            or not np.all(np.isfinite(initial)) or not np.all(np.isfinite(drift))
            or not np.all(np.isfinite(covariance)) or np.any(initial <= 0)
            or time <= 0 or extra_radius <= 0
            or not np.allclose(covariance, covariance.T, rtol=1e-13, atol=0.)):
        raise ValueError("Require positive initial margins, fixed SPD covariance, t > 0, a > 0.")
    transform = np.linalg.solve(np.linalg.cholesky(covariance), np.eye(dimension))
    mean = transform @ (initial+time*drift)
    cutoff = np.linalg.norm(mean)+extra_radius*np.sqrt(time)
    return initial, drift, covariance, transform, mean, float(cutoff)


def package(mass, second, cutoff, **extra):
    second = (np.asarray(second)+np.asarray(second).T)/2
    eigenvalues = np.linalg.eigvalsh(second)
    second_norm = float(eigenvalues[-1])
    if (not np.isfinite(mass) or mass <= 0 or not np.all(np.isfinite(second))
            or second_norm <= 0 or eigenvalues[0] < -1e-12*second_norm):
        raise FloatingPointError("Tail envelope is not a finite positive FP64 representation.")
    first_norm = float(np.sqrt(mass)*np.sqrt(second_norm))
    if first_norm == 0:
        raise FloatingPointError("Positive first-moment envelope underflowed.")
    return dict(mass=float(mass), first_norm=first_norm, second_norm=second_norm,
                second_psd=second, cutoff=cutoff, **extra)


def survival(initial, drift, time, covariance, extra_radius=10.):
    _, _, _, transform, _, cutoff = whiten(initial, drift, time, covariance, extra_radius)
    dimension = len(initial)
    mass = chi_tail_moment(dimension, 0, extra_radius)
    radial_second = chi_tail_moment(dimension, 2, extra_radius)
    second = time*radial_second/dimension*(transform.T @ transform)
    return package(mass, second, cutoff, domination="free Gaussian radial superset")


def halfspace_geometry(initial, drift, time, covariance, face, extra_radius):
    initial, drift, covariance, transform, mean, cutoff = whiten(
        initial, drift, time, covariance, extra_radius)
    dimension = len(initial)
    if not 0 <= face < dimension:
        raise ValueError("face is a zero-based coordinate index.")
    sigma = np.sqrt(covariance[face, face])
    normal = np.linalg.solve(transform.T, np.eye(dimension)[:, face])/sigma
    distance, normal_drift = initial[face]/sigma, drift[face]/sigma
    normal_mean = distance+normal_drift*time
    hit_density = distance/np.sqrt(2*np.pi*time**3)*np.exp(-normal_mean**2/(2*time))
    if not np.isfinite(hit_density) or hit_density <= 0:
        raise FloatingPointError("Positive halfspace first-hit density underflowed.")
    return transform, mean, cutoff, normal, normal_mean, hit_density


def marked_face(initial, drift, time, covariance, face, extra_radius=10.):
    """Any-dimensional facet bound using a symmetric tangential Gaussian tail."""
    transform, mean, cutoff, normal, normal_mean, hit = halfspace_geometry(
        initial, drift, time, covariance, face, extra_radius)
    dimension = len(initial)
    if dimension == 1:
        return dict(mass=0., first_norm=0., second_norm=0., second_psd=np.zeros((1, 1)),
                    cutoff=cutoff, domination="point facet lies inside positive radial cutoff")
    projector = np.eye(dimension)-np.outer(normal, normal)
    tangential_mean = projector @ mean
    radius = (cutoff-np.linalg.norm(tangential_mean))/np.sqrt(time)
    mass = chi_tail_moment(dimension-1, 0, radius)
    radial_second = chi_tail_moment(dimension-1, 2, radius)
    white_second = normal_mean**2*mass*np.outer(normal, normal)
    white_second += time*radial_second/(dimension-1)*projector
    return package(hit*mass, hit*(transform.T @ white_second @ transform), cutoff,
                   halfspace_density=float(hit), tangential_radius=float(radius),
                   domination="halfspace, symmetric tangential radial superset")


def marked_ray_2d(initial, drift, time, covariance, face, extra_radius=10.):
    """Sharper 2-D cone-ray bound, including the signed cross term."""
    if len(initial) != 2:
        raise ValueError("Ray-specific formula requires two dimensions.")
    transform, mean, cutoff, normal, normal_mean, hit = halfspace_geometry(
        initial, drift, time, covariance, face, extra_radius)
    tangent = transform[:, 1-face]
    tangent = tangent/np.linalg.norm(tangent)
    radius = (cutoff-float(tangent @ mean))/np.sqrt(time)
    probability = float(ndtr(-radius))
    density = np.exp(-radius*radius/2)/np.sqrt(2*np.pi)
    if probability <= 0 or density <= 0:
        raise FloatingPointError("Positive ray Gaussian tail underflowed; use log/arbitrary precision.")
    first = np.sqrt(time)*density
    second = time*(probability+radius*density)
    white_second = second*np.outer(tangent, tangent)
    white_second -= normal_mean*first*(np.outer(tangent, normal)+np.outer(normal, tangent))
    white_second += normal_mean**2*probability*np.outer(normal, normal)
    return package(hit*probability, hit*(transform.T @ white_second @ transform), cutoff,
                   halfspace_density=float(hit), tangential_radius=float(radius),
                   domination="halfspace, positive cone ray")


def conditional_errors(body_mass, body_mean, body_raw_second, envelope, mass_lower=None):
    """Errors against full law, assuming the supplied body moments are exact.

    With no extra lower bound, the exact positive body mass is itself a lower
    bound on full mass. A numerical body integral is not a certified lower bound.
    """
    body_mean = np.asarray(body_mean, float)
    body_raw_second = np.asarray(body_raw_second, float)
    if not np.isfinite(body_mass) or body_mass <= 0:
        raise ValueError("Exact positive body mass is required.")
    lower = body_mass if mass_lower is None else mass_lower
    if not np.isfinite(lower) or lower <= 0:
        raise ValueError("A positive lower bound on full mass is required.")
    mean_norm = np.linalg.norm(body_mean)
    raw_norm = np.linalg.norm(body_raw_second, 2)
    first = (envelope["first_norm"]+mean_norm*envelope["mass"])/lower
    raw_second = (envelope["second_norm"]+raw_norm*envelope["mass"])/lower
    return dict(nll=float(np.log1p(envelope["mass"]/body_mass)),
                gradient=float(first),
                raw_second=float(raw_second),
                hessian=float(raw_second+(2*mean_norm+first)*first),
                full_mass_lower=float(lower))
