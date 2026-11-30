"""Identify arbitrary directed switching through scaled-generator response measurements."""
import json
from math import factorial

import numpy as np

from chain_response import coupled_grid
from directed_response import directed_cases, gain_function


def moment(f, k, radius):
    phase = np.exp(2j*np.pi*np.arange(48)/48)
    values = np.array([f(radius*z) for z in phase])
    coefficient = np.real((values*phase**(-k)).mean())/radius**k
    return float((-1)**k * factorial(k) * coefficient)


def main():
    gain = gain_function()
    m1 = moment(gain,1,.003)
    m3 = moment(gain,3,.003)
    check = (moment(gain,1,.005),moment(gain,3,.005))
    if not np.allclose([m1,m3],check,rtol=1.e-8):
        raise ValueError("Cauchy moments disagree across contours")
    qs, _, _ = directed_cases(gain)
    scales = (0., .0003125, .000625, .00125, .0025, .005, .01, .02, .04, .08)
    grids = ((300,300),(700,1400))
    result = dict(first_time_moment=m1,third_time_moment=m3,independent_contour=check,cases={})
    for name,(q,_) in qs.items():
        norm = float(np.linalg.norm(q,np.inf))
        panels = []
        for nx,nt in grids:
            measured = {h:coupled_grid(h*q,nx,nt) for h in scales}
            rows = []
            for h in scales[1:-1]:
                d1 = (measured[h]-measured[0])/(h*m1)
                d2 = (4*measured[h]-measured[2*h]-3*measured[0])/(2*h*m1)
                known = (4*measured[h]-measured[2*h]-3*gain(0)*np.eye(len(q)))/(2*h*m1)
                rows.append(dict(h=h,first_order_max_entry_error=float(np.max(abs(d1-q))),
                                 second_order_max_entry_error=float(np.max(abs(d2-q))),
                                 second_order_infnorm_error=float(np.linalg.norm(d2-q,np.inf)),
                                 analytic_baseline_max_entry_error=float(np.max(abs(known-q))),
                                 continuous_noise_free_truncation_bound_infnorm=h*h*m3*norm**3/(3*m1),
                                 worst_case_observation_noise_multiplier_infnorm=4/(h*m1)))
            panels.append(dict(space=nx,time=nt,rows=rows,smallest_h_matrix=d2_for_smallest(measured,m1).tolist()))
        if panels[-1]["rows"][0]["second_order_max_entry_error"] > .008:
            raise ValueError(panels)
        result["cases"][name]=dict(generator=q.tolist(),grids=panels)
    print(json.dumps(result,indent=2))


def d2_for_smallest(seen,m1):
    h=min(k for k in seen if k>0)
    return (4*seen[h]-seen[2*h]-3*seen[0])/(2*h*m1)


if __name__ == "__main__":
    main()
