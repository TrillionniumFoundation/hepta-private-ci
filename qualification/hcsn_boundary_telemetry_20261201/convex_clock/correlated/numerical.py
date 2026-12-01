"""Continuous correlated first-exit kernels and independent numerical checks.

Fixed positive-definite covariance. Spectral/quadrature approximations are
reported separately from explicit radial tail bounds. No path-grid simulation.
"""
import hashlib
import importlib.util
import json
import platform
from functools import lru_cache
from pathlib import Path
from time import perf_counter

import numpy as np
import scipy
from scipy.special import ive, ndtr
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
COARSE = (112, 72, 72)
FINE = (160, 104, 104)
CASES = (([.55, .85], [-.2, .15], .8),
         ([1.1, .45], [.25, -.3], 1.0),
         ([.8, .7], [.1, .2], .65))


@lru_cache(maxsize=8)
def unit_rule(order):
    z, w = np.polynomial.legendre.leggauss(order)
    return (z+1)/2, w/2


def white(x, mu, rho):
    root = np.sqrt(1-rho*rho)
    transform = np.array([[1/root, -rho/root], [0., 1.]])
    start, velocity = transform @ x, transform @ mu
    angle = np.arccos(-rho)
    return transform, start, velocity, angle


def kernel_white(start, points, time, angle, terms):
    """Zero-drift density per unit white-space area."""
    rad0 = np.linalg.norm(start)
    theta0 = np.arctan2(start[1], start[0])
    radii = np.linalg.norm(points, axis=-1)
    theta = np.arctan2(points[..., 1], points[..., 0])
    nu = np.arange(1, terms+1)*np.pi/angle
    special = ive(nu.reshape((-1,)+(1,)*radii.ndim), rad0*radii[None]/time)
    weight = np.sin(nu*theta0).reshape((-1,)+(1,)*radii.ndim)
    total = np.sum(special*weight*np.sin(nu.reshape((-1,)+(1,)*radii.ndim)*theta), axis=0)
    return 2/(angle*time)*np.exp(-.5*(radii-rad0)**2/time)*total


def flux_white(start, radii, time, angle, terms, face):
    """Density per unit time and white-space boundary length, before drift."""
    rad0 = np.linalg.norm(start)
    theta0 = np.arctan2(start[1], start[0])
    n = np.arange(1, terms+1)
    nu = n*np.pi/angle
    signed = np.ones_like(n) if face == 2 else (-1.)**(n+1)
    total = (nu*np.sin(nu*theta0)*signed) @ ive(nu[:, None], rad0*radii[None]/time)
    return np.exp(-.5*(radii-rad0)**2/time)*total/(angle*time*radii)


def moments(x, mu, time, rho, kind, settings=COARSE):
    x, mu = np.asarray(x, float), np.asarray(mu, float)
    transform, start, velocity, angle = white(x, mu, rho)
    radial_order, angle_order, terms = settings
    cutoff = np.linalg.norm(start+velocity*time)+10*np.sqrt(time)
    r, rw = unit_rule(radial_order)
    # Generic wedge flux has a fractional power at the vertex. Smooth this
    # endpoint before Gaussian quadrature instead of relaxing the quality gate.
    r, rw = cutoff*r**4, 4*cutoff*r**3*rw
    if kind == "survive":
        theta, tw = unit_rule(angle_order)
        theta, tw = angle*theta, angle*tw
        points = r[:, None, None]*np.stack((np.cos(theta), np.sin(theta)), axis=-1)[None]
        # Separate radial/angle factors to avoid evaluating Bessel on a repeated grid.
        rad0, theta0 = np.linalg.norm(start), np.arctan2(start[1], start[0])
        nu = np.arange(1, terms+1)*np.pi/angle
        special = ive(nu[:, None], rad0*r[None]/time)
        total = (special*np.sin(nu*theta0)[:, None]).T @ np.sin(nu[:, None]*theta[None])
        base = 2/(angle*time)*np.exp(-.5*(r-rad0)**2/time)[:, None]*total
        quadrature = rw[:, None]*tw[None]*r[:, None]
        tail = np.exp(-50.)
    else:
        face = int(kind[-1])
        theta = 0. if face == 2 else angle
        points = r[:, None]*np.array([np.cos(theta), np.sin(theta)])
        base = flux_white(start, r, time, angle, terms, face)
        quadrature = rw
        i = face-1
        first = x[i]/np.sqrt(2*np.pi*time**3)*np.exp(-(x[i]+mu[i]*time)**2/(2*time))
        tail = first*ndtr(-10.)
    difference = points-start-velocity*time
    gauge = np.exp((points-start) @ velocity-.5*time*np.dot(velocity, velocity))
    measure = (base*gauge*quadrature).reshape(-1)
    score = (difference @ transform).reshape(-1, 2)
    mass = float(measure.sum())
    if not np.isfinite(mass) or mass <= 0:
        raise ArithmeticError(f"nonpositive kernel integral {rho}, {kind}: {mass}")
    mean = measure @ score/mass
    second = np.einsum("n,ni,nj->ij", measure, score, score)/mass
    hessian = time*(transform.T @ transform)-(second-np.outer(mean, mean))
    return dict(value=mass, nll=float(-np.log(mass)), gradient=-mean,
                hessian=hessian, min_base=float(base.min()), tail_bound=float(tail),
                cutoff=float(cutoff))


def independent(x, mu, time, kind):
    x, mu = np.asarray(x), np.asarray(mu)
    root = np.sqrt(time)
    survival = ndtr((x+mu*time)/root)-np.exp(-2*x*mu)*ndtr((-x+mu*time)/root)
    first = x/np.sqrt(2*np.pi*time**3)*np.exp(-(x+mu*time)**2/(2*time))
    return float(np.prod(survival) if kind == "survive"
                 else first[int(kind[-1])-1]*survival[2-int(kind[-1])])


def image_white(start, points, time, angle, face=None):
    """Independent finite Gaussian reflection group for angle pi/3."""
    total = np.zeros(points.shape[:-1])
    for j in range(3):
        theta = 2*j*angle
        rotation = np.array([[np.cos(theta), -np.sin(theta)], [np.sin(theta), np.cos(theta)]])
        for sign in (1., -1.):
            image = rotation @ (start*np.array([1., sign]))
            difference = points-image
            gaussian = np.exp(-np.sum(difference*difference, axis=-1)/(2*time))/(2*np.pi*time)
            if face is None:
                total += sign*gaussian
            else:
                normal = np.array([0., 1.]) if face == 2 else np.array([np.sin(angle), -np.cos(angle)])
                total += sign*.5*(image @ normal)/time*gaussian
    return total


def numerical_checks():
    records = []
    kinds = ("survive", "face1", "face2")
    for rho in (-.5, 0., .6, .35):
        for x, mu, time in CASES:
            x, mu = np.asarray(x), np.asarray(mu)
            row = dict(rho=rho, x=x.tolist(), mu=mu.tolist(), time=time, laws={})
            for kind in kinds:
                value = moments(x, mu, time, rho, kind)
                refined = moments(x, mu, time, rho, kind, FINE)
                step = 2e-5
                forward = [moments(x, mu+d, time, rho, kind) for d in np.eye(2)*step]
                backward = [moments(x, mu-d, time, rho, kind) for d in np.eye(2)*step]
                gradient_fd = np.array([(a["nll"]-b["nll"])/(2*step) for a, b in zip(forward, backward)])
                hessian_fd = np.column_stack([(a["gradient"]-b["gradient"])/(2*step) for a, b in zip(forward, backward)])
                value.update(quadrature_refinement_abs=abs(value["value"]-refined["value"]),
                             score_fd_max=float(np.max(abs(value["gradient"]-gradient_fd))),
                             hessian_fd_max=float(np.max(abs(value["hessian"]-hessian_fd))),
                             minimum_hessian_eigenvalue=float(np.linalg.eigvalsh(value["hessian"])[0]))
                if rho == 0.:
                    value["independent_abs_error"] = abs(value["value"]-independent(x, mu, time, kind))
                row["laws"][kind] = value
            dt = 2e-5
            derivative = (moments(x, mu, time+dt, rho, "survive")["value"]
                          - moments(x, mu, time-dt, rho, "survive")["value"])/(2*dt)
            row["flux_conservation_error"] = abs(derivative+row["laws"]["face1"]["value"]+row["laws"]["face2"]["value"])
            records.append(row)
            print(json.dumps(dict(rho=rho, x=x.tolist(),
                                  probabilities=[row["laws"][k]["value"] for k in kinds],
                                  maximum_refinement=max(row["laws"][k]["quadrature_refinement_abs"] for k in kinds),
                                  flux_error=row["flux_conservation_error"])), flush=True)
    return records


def independent_checks():
    legacy_path = HERE.parents[1]/"clocks"/"random-wall"/"random_wall.py"
    spec = importlib.util.spec_from_file_location("legacy_wedge", legacy_path)
    legacy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(legacy)
    zero = []
    for rho in (-.6, -.5, 0., .6, .35):
        for x, _, time in CASES:
            value = moments(x, [0., 0.], time, rho, "survive")["value"]
            other = float(legacy.wedge(np.asarray(x[0]/np.sqrt(time)), np.asarray(x[1]/np.sqrt(time)), rho, 100))
            zero.append(dict(rho=rho, x=x, time=time, spectral_integral=value,
                             legacy_independent_radial_series=other, absolute_error=abs(value-other)))
    x, mu, time, rho = np.array([.7, .9]), np.array([.2, -.1]), .8, -.5
    transform, start, velocity, angle = white(x, mu, rho)
    rng = np.random.default_rng(64003)
    y = rng.uniform(.1, 2., size=(48, 2))
    points = y @ transform.T
    spectral = kernel_white(start, points, time, angle, 100)
    exact = image_white(start, points, time, angle)
    density_error = float(np.max(abs(spectral-exact)))
    gauge = np.exp((points-start) @ velocity-.5*time*np.dot(velocity, velocity))
    drift_error = float(np.max(abs((spectral-exact)*gauge/np.sqrt(1-rho*rho))))
    flux = []
    radii = np.linspace(.03, 6., 65)
    for face in (1, 2):
        theta = angle if face == 1 else 0.
        points = radii[:, None]*np.array([np.cos(theta), np.sin(theta)])
        spectral = flux_white(start, radii, time, angle, 100, face)
        exact = image_white(start, points, time, angle, face)
        flux.append(dict(face=face, maximum_abs_error=float(np.max(abs(spectral-exact))),
                         min_spectral=float(spectral.min()), min_images=float(exact.min())))
    return dict(zero_drift=zero, finite_images=dict(rho=rho, angle=angle,
                kernel_max_abs=density_error, drifted_physical_density_max_abs=drift_error, flux=flux))


def jensen_checks():
    rng = np.random.default_rng(64001)
    rows = []
    for rho in (-.5, 0., .6, .35):
        for _ in range(8):
            x = rng.uniform(.3, 1.4, size=(2, 2))
            mu = rng.uniform(-.4, .4, size=(2, 2))
            values = {}
            for kind in ("survive", "face1", "face2"):
                ends = [moments(x[i], mu[i], .8, rho, kind)["nll"] for i in (0, 1)]
                center = moments(x.mean(0), mu.mean(0), .8, rho, kind)["nll"]
                values[kind] = dict(endpoint_nll=ends, midpoint_nll=center, gap=float(np.mean(ends)-center))
            rows.append(dict(rho=rho, initial=x.tolist(), drift=mu.tolist(), values=values))
    return rows


def serial(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(type(value).__name__)


if __name__ == "__main__":
    start = perf_counter()
    with threadpool_limits(limits=1):
        checks = numerical_checks()
        independent_result = independent_checks()
        jensen = jensen_checks()
    laws = [value for row in checks for value in row["laws"].values()]
    gates = dict(refinement=max(x["quadrature_refinement_abs"] for x in laws) < 2e-8,
                 independent=max(x.get("independent_abs_error", 0.) for x in laws) < 2e-8,
                 score=max(x["score_fd_max"] for x in laws) < 2e-6,
                 hessian=max(x["hessian_fd_max"] for x in laws) < 2e-5,
                 curvature=min(x["minimum_hessian_eigenvalue"] for x in laws) >= -2e-8,
                 flux=max(x["flux_conservation_error"] for x in checks) < 2e-8,
                 zero_drift=max(x["absolute_error"] for x in independent_result["zero_drift"]) < 2e-8,
                 finite_image_density=independent_result["finite_images"]["kernel_max_abs"] < 2e-8,
                 finite_image_flux=max(x["maximum_abs_error"] for x in independent_result["finite_images"]["flux"]) < 2e-8,
                 jensen=min(x["gap"] for row in jensen for x in row["values"].values()) >= -2e-8)
    paths = [Path(__file__), HERE/"PROTOCOL.zh.md", HERE/"NUMERICAL_FOLLOWUP.zh.md",
             HERE.parents[1]/"clocks"/"random-wall"/"random_wall.py"]
    result = dict(protocol="Fixed correlated Brownian continuous survival and marked-face flux.",
                  settings={"main":COARSE, "refined":FINE, "Jensen_seed":64001},
                  numerical_limit="FP64 spectral truncation and Gaussian quadrature; radial bounds do not certify other error.",
                  environment={"python":platform.python_version(), "numpy":np.__version__, "scipy":scipy.__version__},
                  sources={str(p.relative_to(HERE.parents[3])):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
                  checks=checks, independent=independent_result, jensen=jensen, gates=gates,
                  passed=all(gates.values()), elapsed_seconds=perf_counter()-start)
    (HERE/"numerical_results.json").write_text(json.dumps(result, indent=2, default=serial, allow_nan=False)+"\n")
    print(json.dumps({"gates":gates, "elapsed_seconds":result["elapsed_seconds"]}), flush=True)
    if not result["passed"]:
        raise SystemExit("A frozen numerical quality gate failed; retain the result.")
