"""Finite-volume renewal with an exact positive physical dead time.

Re-use the finite-volume rates of generator_control.py, then time-shift each
regeneration. Compare expected counts, refractory mass, and three derivatives
against the constant-drift half-line shifted first-passage identity.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy.sparse import bmat, block_diag, csr_matrix
from scipy.sparse.linalg import expm_multiply
from threadpoolctl import threadpool_limits

from generator_control import (ENDPOINT, SOURCE_GRID, SOURCE_WEIGHTS, fv_generator,
                               source_weights_on_fv)
from grid_clock import SIGMA, hit_and_gradient, phi

T = 1.
RESET = .30
DELAY = .25


def reset_weights(size, reset):
    centers = (np.arange(size) + .5)*ENDPOINT/size
    hi = int(np.searchsorted(centers, reset))
    if not 0 < hi < size or min(abs(centers-reset)) < 1e-12:
        raise ValueError('Use interior reset away from interpolation knots for the reset derivative')
    step = centers[hi] - centers[hi-1]
    a = (reset-centers[hi-1])/step
    w = np.zeros(size)
    w[hi-1:hi+1] = 1-a, a
    dw = np.zeros(size)
    dw[hi-1:hi+1] = -1/step, 1/step
    return w, dw


def exact_jth(mu, reset, delay, index, observation, extra_delay):
    shift = index-1 + extra_delay
    remaining = observation - shift*delay
    if remaining <= 0:
        return np.zeros(4)
    distance = SOURCE_GRID + (index-1)*reset
    f, gm = hit_and_gradient(distance, mu, remaining)
    width = SIGMA*math.sqrt(remaining)
    a = (-distance - mu*remaining)/width
    b = (-distance + mu*remaining)/width
    # exp(-2mu*x/sigma²) * phi(b) == phi(a).
    gx = -2*phi(a)/width + mu*gm/distance
    density = distance/(remaining*width)*phi((distance+mu*remaining)/width)
    return np.array([SOURCE_WEIGHTS @ u for u in (f, gm, (index-1)*gx, -shift*density)])


def transient_chain(k, mu, reset, generation):
    one, one_mu = fv_generator(k, mu)
    q, qm = one[:-1,:-1], one_mu[:-1,:-1]
    absorption, absorption_mu = one[:-1,-1], one_mu[:-1,-1]
    reset_w, reset_derivative = reset_weights(k, reset)
    base = [csr_matrix(q)]*generation+[csr_matrix((1, 1))]
    deriv = [csr_matrix(qm)]*generation+[csr_matrix((1, 1))]
    g = block_diag(base, format='lil')
    gmu = block_diag(deriv, format='lil')
    gr = csr_matrix(g.shape).tolil()
    for j in range(generation):
        row = slice(k*j, k*(j+1))
        if j == generation-1:
            g[row,-1] = absorption[:,None]
            gmu[row,-1] = absorption_mu[:,None]
        else:
            col = slice(k*(j+1), k*(j+2))
            g[row,col] = np.outer(absorption,reset_w)
            gmu[row,col] = np.outer(absorption_mu,reset_w)
            gr[row,col] = np.outer(absorption,reset_derivative)
    return [m.tocsr() for m in (g,gmu,gr)]


def fv_jth(k, mu, reset, delay, index, observation, extra_delay, derivatives):
    shift = index-1 + extra_delay
    duration = observation - shift*delay
    if duration <= 0:
        return np.zeros(4)
    g, gm, gr = transient_chain(k, mu, reset, index)
    size = g.shape[0]
    w = np.zeros(size)
    w[:k] = source_weights_on_fv(k)[:-1]
    if not derivatives:
        return np.array([expm_multiply(duration*g.T,w)[-1],0.,0.,0.])
    op = bmat([[g.T,None,None],[gm.T,g.T,None],[gr.T,None,g.T]], format='csr')
    raw = expm_multiply(duration*op,np.r_[w,np.zeros(2*size)])
    p, pm, pr = raw.reshape(3,-1)
    dpdt = (g.T @ p)[-1]
    return np.array([p[-1], pm[-1], pr[-1], -shift*dpdt])


def observe(mu, reset, delay, *, k=None, derivatives=True):
    # The last possible event at exact equality has zero probability/cost.
    largest = int(math.floor(T/delay))+1
    total, refractory = np.zeros(4), np.zeros(4)
    for j in range(1,largest+1):
        if k is None:
            now, previous = [exact_jth(mu,reset,delay,j,T,v) for v in (0,1)]
        else:
            now, previous = [fv_jth(k,mu,reset,delay,j,T,v,derivatives) for v in (0,1)]
        total += now
        refractory += now - previous
    return np.stack((total,refractory))


def run():
    rows = []
    for mu in (-.1,0.,.1):
        truth = observe(mu,RESET,DELAY)
        for k in (12,24,48,96):
            computed = observe(mu,RESET,DELAY,k=k)
            rows.append({'drift':mu,'atoms':k,'continuum':truth.tolist(),'finite_volume':computed.tolist(),
                         'absolute_error':np.abs(truth-computed).tolist()})
    step = 1e-5
    ex = np.eye(3)*step
    parameter = np.array([.0, RESET, DELAY])
    checks = {}
    for k in (None, 24):
        f = lambda param: observe(*param,k=k,derivatives=False)[:,0]
        fd = np.stack([(f(parameter-2*h)-8*f(parameter-h)+8*f(parameter+h)-f(parameter+2*h))/(12*step) for h in ex],axis=1)
        expected = observe(*parameter,k=k)[:,1:]
        err = float(np.max(abs(expected-fd)))
        checks['continuum_fd_max' if k is None else 'finite_volume_fd_max'] = err
    assert max(checks.values()) < 1e-7
    return {'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'companion_sources':{n:hashlib.sha256(Path(__file__).with_name(n).read_bytes()).hexdigest()
                                 for n in ('grid_clock.py','generator_control.py')},
            'parameters':{'T':T, 'reset':RESET, 'delay':DELAY, 'sigma':SIGMA, 'fv_endpoint':ENDPOINT},
            'rows_represent':['expected_count','refractory_mass'],
            'columns_represent':['value','drift_derivative','reset_distance_derivative','delay_derivative'],
            'rows':rows,'checks':checks}


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',required=True,type=Path)
    with threadpool_limits(limits=1):
        result=run()
    with parser.parse_args().output.open('x') as out:
        json.dump(result,out,indent=2,allow_nan=False)
        out.write('\n')
