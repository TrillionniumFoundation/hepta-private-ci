"""High-precision, finite-grid checks of drift-score moment tail envelopes."""

import hashlib
import json
from pathlib import Path
import platform
from time import perf_counter

import mpmath as mp
import numpy as np
import scipy

import bounds

HERE = Path(__file__).resolve().parent
CASES = (([".55", ".85"], ["-.2", ".15"], ".8"),
         (["1.1", ".45"], [".25", "-.3"], "1.0"))


def norm(vector):
    return mp.sqrt(sum(x*x for x in vector))


def eigenvalues(matrix):
    center = (matrix[0, 0]+matrix[1, 1])/2
    radius = mp.sqrt(((matrix[0, 0]-matrix[1, 1])/2)**2+matrix[0, 1]**2)
    return center-radius, center+radius


def opnorm(matrix):
    return max(abs(x) for x in eigenvalues(matrix))


def relative(actual, expected):
    return float(abs(mp.mpf(float(actual))-expected)/abs(expected))


def geometry(case, rho, face, extra):
    xs, mus, ts = case
    x, mu, t, rho = mp.matrix(xs), mp.matrix(mus), mp.mpf(ts), mp.mpf(str(rho))
    root = mp.sqrt(1-rho*rho)
    transform = mp.matrix([[1/root, -rho/root], [0, 1]])
    start, velocity = transform*x, transform*mu
    mean = start+t*velocity
    tangent = mp.matrix([-rho, root]) if face == 0 else mp.matrix([1, 0])
    normal = mp.matrix([root, rho]) if face == 0 else mp.matrix([0, 1])
    cutoff = norm(mean)+mp.mpf(extra)*mp.sqrt(t)
    radial = (cutoff-(tangent.T*mean)[0])/mp.sqrt(t)
    normal_mean = (normal.T*mean)[0]
    hit = x[face]/mp.sqrt(2*mp.pi*t**3)*mp.exp(-(x[face]+mu[face]*t)**2/(2*t))
    return dict(x=x, mu=mu, t=t, transform=transform, start=start, velocity=velocity,
                mean=mean, tangent=tangent, normal=normal, normal_mean=normal_mean,
                cutoff=cutoff, radial=radial, hit=hit)


def mp_ray_bound(g):
    b, t, e, n, mn, f = (g[k] for k in ("radial", "t", "tangent", "normal", "normal_mean", "hit"))
    p = mp.erfc(b/mp.sqrt(2))/2
    phi = mp.exp(-b*b/2)/mp.sqrt(2*mp.pi)
    white = t*(p+b*phi)*(e*e.T)-mn*mp.sqrt(t)*phi*(e*n.T+n*e.T)+mn*mn*p*(n*n.T)
    second = f*(g["transform"].T*white*g["transform"])
    mass = f*p
    return mass, mp.sqrt(mass*eigenvalues(second)[1]), second


def gaussian_checks():
    result = []
    for dimension in (2, 3, 5):
        for radius in (1, 2, 5, 10):
            for power in (0, 1, 2):
                normalizer = 2**(mp.mpf(dimension)/2-1)*mp.gamma(mp.mpf(dimension)/2)
                integral = mp.quad(lambda r: r**(dimension-1+power)*mp.exp(-r*r/2)/normalizer,
                                   [radius, radius+1, radius+3, mp.inf])
                actual = bounds.chi_tail_moment(dimension, power, radius)
                result.append(dict(dimension=dimension, radius=radius, power=power,
                                   fp64_formula=actual, integral=str(integral),
                                   relative_error=relative(actual, integral)))
    return result


def halfspace_checks():
    rows = []
    for rho in (-.5, 0., .6):
        for face in (0, 1):
            for extra in (2, 5, 10):
                g = geometry(CASES[0], rho, face, extra)
                b, t, e, n, mn = (g[k] for k in ("radial", "t", "tangent", "normal", "normal_mean"))
                integrals = [mp.quad(lambda r: r**power*mp.exp(-r*r/2)/mp.sqrt(2*mp.pi),
                                    [b, b+1, b+3, mp.inf]) for power in (0, 1, 2)]
                j0, j1, j2 = integrals
                white = t*j2*(e*e.T)-mn*mp.sqrt(t)*j1*(e*n.T+n*e.T)+mn*mn*j0*(n*n.T)
                second = g["hit"]*(g["transform"].T*white*g["transform"])
                first = g["hit"]*g["transform"].T*(mp.sqrt(t)*j1*e-mn*j0*n)
                actual = bounds.marked_ray_2d([.55, .85], [-.2, .15], .8, [[1, rho], [rho, 1]],
                                              face, extra)
                scale = max(abs(x) for x in second)
                matrix_error = max(abs(mp.mpf(float(actual["second_psd"][i, j]))-second[i, j])
                                   for i in range(2) for j in range(2))/scale
                rows.append(dict(rho=rho, face=face+1, extra_radius=extra,
                                 mass_relative_error=relative(actual["mass"], g["hit"]*j0),
                                 second_matrix_relative_error=float(matrix_error),
                                 first_cauchy_ratio=float(norm(first)/mp.sqrt(
                                     g["hit"]*j0*eigenvalues(second)[1]))))
    return rows


def d3_flux(g, face):
    """Six reflected Gaussian sources; no Bessel truncation or discrete paths."""
    angle, t = mp.pi/3, g["t"]
    tangent, normal, start, velocity = (g[k] for k in ("tangent", "normal", "start", "velocity"))
    terms = []
    for j in range(3):
        theta = 2*j*angle
        rotation = mp.matrix([[mp.cos(theta), -mp.sin(theta)], [mp.sin(theta), mp.cos(theta)]])
        for sign in (1, -1):
            source = rotation*mp.matrix([start[0], sign*start[1]])
            shifted = source+t*velocity
            center = (tangent.T*shifted)[0]
            normal_shift = (normal.T*shifted)[0]
            coefficient = sign*(normal.T*source)[0]/(4*mp.pi*t*t)
            coefficient *= mp.exp((velocity.T*(source-start))[0]-normal_shift**2/(2*t))
            terms.append((coefficient, center))

    def flux(radius):
        return mp.fsum(coefficient*mp.exp(-(radius-center)**2/(2*t)) for coefficient, center in terms)
    return flux


def raw_integrals(g, face, lower):
    flux = d3_flux(g, face)
    width = mp.sqrt(g["t"])
    points = [lower, lower+width, lower+3*width, lower+8*width, mp.inf]
    raw = [mp.quad(lambda r: r**power*flux(r), points) for power in (0, 1, 2)]
    return raw


def score_moments(g, raw):
    mass, first_r, second_r = raw
    tangent = g["transform"].T*g["tangent"]
    offset = -g["transform"].T*g["mean"]
    first = first_r*tangent+mass*offset
    second = second_r*(tangent*tangent.T)+first_r*(tangent*offset.T+offset*tangent.T)+mass*(offset*offset.T)
    return mass, first, second


def conditional(g, moments):
    mass, first, second = moments
    mean = first/mass
    raw_second = second/mass
    hessian = g["t"]*(g["transform"].T*g["transform"])-raw_second+mean*mean.T
    return mean, raw_second, hessian


def actual_case(case, face, extra, full_raw=None):
    g = geometry(case, -.5, face, extra)
    full_raw = raw_integrals(g, face, mp.mpf(0)) if full_raw is None else full_raw
    tail_raw = raw_integrals(g, face, g["cutoff"])
    body_raw = [a-b for a, b in zip(full_raw, tail_raw)]
    full, body, tail = (score_moments(g, x) for x in (full_raw, body_raw, tail_raw))
    b0, b1, u2 = mp_ray_bound(g)
    b2 = eigenvalues(u2)[1]
    mean_full, _, hessian_full = conditional(g, full)
    mean_body, second_body, hessian_body = conditional(g, body)
    e1 = (b1+norm(mean_body)*b0)/body[0]
    e2 = (b2+opnorm(second_body)*b0)/body[0]
    e_hessian = e2+(2*norm(mean_body)+e1)*e1
    e_nll = mp.log1p(b0/body[0])
    row = dict(x=case[0], mu=case[1], time=case[2], face=face+1, extra_radius=extra,
               full_mass=float(full[0]), tail_mass=str(tail[0]), tail_mass_bound=str(b0),
               mass_ratio=float(tail[0]/b0), first_vector_ratio=float(norm(tail[1])/b1),
               psd_scaled_min_eigenvalue=float(eigenvalues(u2-tail[2])[0]/b2),
               actual_nll_error=str(mp.log(full[0]/body[0])), nll_error_bound=str(e_nll),
               actual_gradient_error=str(norm(mean_full-mean_body)), gradient_error_bound=str(e1),
               actual_hessian_error=str(opnorm(hessian_full-hessian_body)), hessian_error_bound=str(e_hessian),
               nll_error_ratio=float(mp.log(full[0]/body[0])/e_nll),
               gradient_error_ratio=float(norm(mean_full-mean_body)/e1),
               hessian_error_ratio=float(opnorm(hessian_full-hessian_body)/e_hessian))
    return row, full_raw, tail_raw


def d3_checks():
    rows, selected = [], None
    for index, case in enumerate(CASES):
        for face in (0, 1):
            full_raw = None
            for extra in (2, 5, 10):
                row, full_raw, tail_raw = actual_case(case, face, extra, full_raw)
                rows.append(row)
                if index == 0 and face == 0 and extra == 5:
                    selected = (list(full_raw), list(tail_raw))
            print(json.dumps(dict(stage="d3", case=index, face=face+1, finished=len(rows))), flush=True)
    with mp.workdps(90):
        _, full, tail = actual_case(CASES[0], 0, 5)
        refinement = max(abs(a-b)/abs(b) for a, b in zip(selected[0]+selected[1], full+tail))
    return rows, float(refinement)


def existing_cases():
    path = HERE.parent/"numerical_results.json"
    old = json.loads(path.read_text())
    rows = []
    for case in old["checks"]:
        rho, time = case["rho"], case["time"]
        covariance = np.array([[1., rho], [rho, 1.]])
        precision = np.linalg.inv(covariance)
        for name, law in case["laws"].items():
            envelope = (bounds.survival(case["x"], case["mu"], time, covariance)
                        if name == "survive" else bounds.marked_ray_2d(
                            case["x"], case["mu"], time, covariance, int(name[-1])-1))
            mean = -np.asarray(law["gradient"])
            raw_second = time*precision-np.asarray(law["hessian"])+np.outer(mean, mean)
            errors = bounds.conditional_errors(law["value"], mean, raw_second, envelope)
            rows.append(dict(rho=rho, x=case["x"], mu=case["mu"], time=time, law=name,
                             body_mass_fp64=law["value"], mass_tail=envelope["mass"],
                             first_tail=envelope["first_norm"], second_tail=envelope["second_norm"],
                             cutoff_difference=abs(envelope["cutoff"]-law["cutoff"]),
                             tail_only_conditional=errors))
    return rows, hashlib.sha256(path.read_bytes()).hexdigest()


def rare_cases():
    rows = []
    for epsilon in ("1e-2", "1e-6", "1e-12", "1e-30"):
        e = mp.mpf(epsilon)
        survival = mp.erf(e/mp.sqrt(2))
        first_hit = mp.exp(-mp.mpf(".5"))/mp.sqrt(2*mp.pi)
        for extra in (2, 10):
            radius = mp.sqrt(1+e*e)+extra-e
            tail_probability = mp.erfc(radius/mp.sqrt(2))/2
            rows.append(dict(epsilon=epsilon, extra_radius=extra,
                             marked_density=str(first_hit*survival),
                             halfspace_tail_bound=str(first_hit*tail_probability),
                             bound_divided_by_full_mass=str(tail_probability/survival)))
    return rows


def main():
    started = perf_counter()
    mp.mp.dps = 70
    gaussian = gaussian_checks()
    halfspace = halfspace_checks()
    d3, refinement = d3_checks()
    old, old_hash = existing_cases()
    rare = rare_cases()
    # Deliberately require an exception instead of a false zero upper bound.
    underflow_raises = False
    try:
        bounds.chi_tail_moment(2, 0, 100.)
    except FloatingPointError:
        underflow_raises = True
    gates = dict(gaussian=max(r["relative_error"] for r in gaussian)<1e-10,
                 halfspace_mass=max(r["mass_relative_error"] for r in halfspace)<1e-10,
                 halfspace_matrix=max(r["second_matrix_relative_error"] for r in halfspace)<1e-10,
                 halfspace_cauchy=max(r["first_cauchy_ratio"] for r in halfspace)<=1+1e-10,
                 actual_mass=max(r["mass_ratio"] for r in d3)<=1+1e-10,
                 actual_first=max(r["first_vector_ratio"] for r in d3)<=1+1e-10,
                 actual_psd=min(r["psd_scaled_min_eigenvalue"] for r in d3)>=-1e-10,
                 conditional=max(r[k] for r in d3 for k in
                                 ("nll_error_ratio", "gradient_error_ratio", "hessian_error_ratio"))<=1+1e-10,
                 precision_refinement=refinement<1e-10,
                 no_underflow_certificate=underflow_raises)
    paths = [Path(__file__), HERE/"bounds.py", HERE/"PROTOCOL.zh.md"]
    result = dict(protocol="PROTOCOL.zh.md", precision_digits=70, gaussian=gaussian,
                  halfspace=halfspace, actual_d3=d3, refinement_70_to_90=refinement,
                  existing_cases=old, existing_source_sha256=old_hash, rare_observations=rare,
                  gates=gates, all_pass=all(gates.values()), seconds=perf_counter()-started,
                  environment=dict(python=platform.python_version(), numpy=np.__version__,
                                   scipy=scipy.__version__, mpmath=mp.__version__),
                  source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
                  limitation="Tail-only exact-body bounds; no spectral, quadrature or rounding certification.")
    (HERE/"results.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(dict(gates=gates, seconds=result["seconds"],
                         old_max_gradient=max(r["tail_only_conditional"]["gradient"] for r in old),
                         old_max_hessian=max(r["tail_only_conditional"]["hessian"] for r in old)), indent=2))


if __name__ == "__main__":
    main()
