"""Verify a two-coordinate (margin, horizon) channel parameterization on live states."""
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy.optimize import brentq
from scipy.special import ndtr

from boundary_digits import DRIFT, NU, VOL


def values(x, t):
    k = -2*DRIFT/VOL**2
    e = (np.expm1(x) - np.expm1(NU*x)/NU)*np.exp(-x)
    sd = VOL*np.sqrt(t)
    p = ndtr((-x-DRIFT*t)/sd) + np.exp(k*x)*ndtr((-x+DRIFT*t)/sd)
    return np.array([e, p])


def jacobian(x, t):
    k = -2*DRIFT/VOL**2
    sd = VOL*np.sqrt(t)
    a, b = (-x-DRIFT*t)/sd, (-x+DRIFT*t)/sd
    de = (1-1/NU)*(np.exp(-x)-np.exp((NU-1)*x))
    dp = -np.exp(-a*a/2)/(np.sqrt(2*np.pi)*sd)+np.exp(k*x)*(
        k*ndtr(b)-np.exp(-b*b/2)/(np.sqrt(2*np.pi)*sd))
    density = x*np.exp(-(x+DRIFT*t)**2/(2*VOL**2*t))/(VOL*np.sqrt(2*np.pi*t**3))
    return np.array([[de, 0.], [dp, density]])


def main():
    errors, inverses, conds = [], [], []
    cases = []
    for x in np.linspace(0.1, 1.0, 19):
        for t in np.linspace(0.25, 2., 15):
            exact = jacobian(x, t)
            eps = 1e-5
            empirical = np.column_stack([(values(x+eps, t)-values(x-eps, t))/(2*eps),
                                         (values(x, t+eps)-values(x, t-eps))/(2*eps)])
            errors.append(float(np.linalg.norm(exact-empirical)/np.linalg.norm(exact)))
            e,p = values(x, t)
            xx = brentq(lambda xx: values(xx, 1.)[0]-e, 0., 5., xtol=1e-14)
            tt = brentq(lambda tt: values(xx, tt)[1]-p, 0.05, 10., xtol=1e-14)
            inverses.append(max(abs(xx-x),abs(tt-t)))
            conds.append(np.linalg.cond(exact))
    for x in (0.1, 0.01, 0.001, 0.0001):
        j = jacobian(x, 1.)
        cases.append({"x":x, "determinant":float(np.linalg.det(j)),
                      "condition_number":float(np.linalg.cond(j))})
    out = {"source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           "x_range":[0.1,1.0],"horizon_range":[0.25,2.0],"points":len(errors),
           "max_relative_jacobian_error":max(errors),"max_abs_inverse_coordinate_error":max(inverses),
           "median_condition_number":float(np.median(conds)), "max_condition_number":max(conds),
           "near_contact_at_T1":cases}
    Path("horizon_identification_results.json").write_text(json.dumps(out,indent=2)+"\n")


if __name__ == "__main__":
    main()
