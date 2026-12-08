"""Independent finite-volume frequency response and zero-frequency identities."""
import hashlib
import json
from pathlib import Path
import time

import mpmath as mp
import numpy as np
from scipy.linalg import solve_banded
from scipy.optimize import brentq

from stationary import Contract, stationary_derivative
from susceptibility import response, characteristic


def finite_volume_response(s, b, spacing, length=3., c=Contract()):
    """Reflecting far wall, B3 starts, exact deterministic delay in Laplace space.

    This independent linear-response oracle is a truncation of the half-line
    stationary model; it is deliberately NOT the absorbing deployment model.
    """
    n = round(length/spacing)
    h = length/n
    y = (np.arange(n)+.5)*h
    D, v = .5*c.sigma**2, -c.drift
    plus, minus, kill = D/h**2-v/(2*h), D/h**2+v/(2*h), 2*D/h**2
    if min(plus, minus) < 0:
        raise ValueError("Finite-volume positivity violated")
    diagonal = np.full(n, -plus-minus)
    diagonal[0], diagonal[-1] = -plus-kill, -minus

    def solve(z, force):
        band = np.zeros((3,n), dtype=np.complex128)
        band[0,1:], band[2,:-1] = -minus, -plus
        band[1] = z-diagonal
        return solve_banded((1,1), band, force)

    def drift_derivative(rho):
        out = np.zeros_like(rho)
        out[1:] += rho[:-1]/(2*h)
        out[:-1] -= rho[1:]/(2*h)
        out[0] -= rho[0]/(2*h)
        out[-1] += rho[-1]/(2*h)
        return out

    gap = c.reset-b
    t, z = (gap-y)/h, abs((gap-y)/h)
    weights = np.where(z < 1, 2/3-z*z+.5*z**3, np.where(z < 2, (2-z)**3/6, 0))
    derivative = np.where(z < 1, np.sign(t)*(-2*z+1.5*z*z),
                          np.where(z < 2, -.5*np.sign(t)*(2-z)**2, 0))/h
    total = weights.sum()
    derivative = derivative/total-weights*derivative.sum()/total**2
    weights /= total
    occupation = solve(0, weights).real
    j = 1/(c.delay+occupation.sum())
    rho = j*occupation
    source = solve(s, -s*drift_derivative(rho)-j*derivative)
    restarted = solve(s, weights)
    delay = np.exp(-s*c.delay)
    J = kill*source[0]/(1-delay*kill*restarted[0])
    eta = source+delay*J*restarted
    k, r, q = c.kappa, c.discount, c.reward
    delta, missing = np.exp(-r*c.delay), -np.expm1(-r*c.delay)
    H = np.exp(-k*gap)
    psi, psi_b = 2*H-H*H, 2*k*H*(1-H)
    amp = missing/(1-delta*psi)
    amp_b = missing*delta*psi_b/(1-delta*psi)**2
    C = q/(r*k*c.call_scale)*(k*y+np.expm1(-k*y))
    basis = 2*np.exp(-k*y)-np.exp(-2*k*y)
    R = amp*basis
    I = q/r*(b+D*k/r)
    Cg = q/(r*k)*(k*gap+np.expm1(-k*gap))
    Ua, Ua_b = I+Cg, q*H/r
    Ra, Ra_b = amp*psi, amp_b*psi+amp*psi_b
    Ed = c.delay*np.exp(-r*c.delay) if abs(s-r)<1e-12 else (np.exp(-r*c.delay)-np.exp(-s*c.delay))/(s-r)
    E = -np.expm1(-s*c.delay)/s
    MC = eta@C+(j*(Ua_b*missing/r-q/r*c.delay)+J*(Ua*Ed-I*E))/c.call_scale
    MR = eta@R+amp_b*(rho@basis)+j*Ra_b*missing/r+J*Ra*Ed
    return np.array([J,MC,MR]), dict(rate=j, mass=float(rho.sum()+j*c.delay))


def main():
    began = time.perf_counter()
    mp.mp.dps = 50
    boundaries = [-.3486002743570088,-.17514071373941706,-.07621994253402635]
    zero, cases = [], []
    for b in boundaries:
        calc = np.array([complex(v) for v in response(0,b)])
        analytic = np.r_[1/(.1+(.2-b)/.5)**2/.5, stationary_derivative(b)]
        zero.append(dict(boundary=b, response=calc.real.tolist(), reference=analytic.tolist(),
                         maximum_error=float(np.max(abs(calc-analytic)))))
        for s in [.1,.5,1.,.2+2j,2j,20j]:
            exact = np.array([complex(v) for v in response(s,b)])
            for h in [.05,.025,.0125,.00625,.003125,.0015625]:
                actual, diagnostics = finite_volume_response(s,b,h)
                cases.append(dict(boundary=b,s=[float(np.real(s)),float(np.imag(s))],spacing=h,
                                  exact=[[v.real,v.imag] for v in exact],
                                  independent=[[v.real,v.imag] for v in actual],
                                  maximum_error=float(np.max(abs(actual-exact))), **diagnostics))
    b = boundaries[1]
    root = brentq(lambda s: float(mp.re(characteristic(s,b,.7,14.5))), .1, .5,xtol=1e-13)
    summary = {str(h):max(x['maximum_error'] for x in cases if x['spacing']==h)
               for h in [.05,.025,.0125,.00625,.003125,.0015625]}
    assert max(x['maximum_error'] for x in zero)<1e-10
    assert summary['0.00625'] < summary['0.0125'] < summary['0.025'] < summary['0.05']
    assert summary['0.0015625']<.02
    result = dict(scope="Half-line stationary continuum; independent reflecting far-wall FV only used as response oracle; positive eigenvalue proves middle branch instability; no exterior-branch stability assertion",
                  zero_frequency=zero, cases=cases, maximum_error_by_spacing=summary,
                  refinement_record="Initial maximum-error<0.02 check at h=0.00625 failed (0.1642228168, high-frequency event flux at 20i). Added h=0.003125 and 0.0015625; retained every coarse result and the unchanged 0.02 target. No controller/model parameters changed.",
                  middle_branch_positive_eigenvalue=root,
                  characteristic_at_root=[float(mp.re(characteristic(root,b,.7,14.5))),float(mp.im(characteristic(root,b,.7,14.5)))],
                  middle_characteristic_bracket={str(s):float(mp.re(characteristic(s,b,.7,14.5))) for s in [.1,.5]},
                  elapsed_seconds=time.perf_counter()-began)
    precision_cases=[]
    for s in [0.,1e-20,1e-10,.5,.5+1e-12,2j]:
        with mp.workdps(15):
            low=np.array([complex(v) for v in response(s,b)])
        with mp.workdps(100):
            high=np.array([complex(v) for v in response(s,b)])
        error=float(np.max(abs(low-high)))
        assert error<1e-12
        precision_cases.append(dict(s=[float(np.real(s)),float(np.imag(s))],max_error=error))
    result['public_default_precision_checks']=precision_cases
    result['numerical_revision']='Independent review found default-mpmath precision loss near zero/resonance in the initial API. Replaced the exponential resolvent quotient with an exact divided difference, used zero-frequency stable forms, and added internal precision guards. The original qualification at 50 digits was unaffected.'
    folder = Path(__file__).resolve().parent
    result['source_sha256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [folder/'stationary.py',folder/'susceptibility.py',Path(__file__)]}
    (folder/'SUSCEPTIBILITY_RESULTS.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({key:val for key,val in result.items() if key not in ['cases','source_sha256']},indent=2))


if __name__ == '__main__':
    main()
