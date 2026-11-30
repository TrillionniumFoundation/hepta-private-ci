"""Endpoint communication for an absorbed population. Probabilities use ordinary measure."""
import json
from pathlib import Path
import sys

import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.special import ndtr, ndtri, log_ndtr


def hit(margin, drift, volatility, horizon):
    scale = volatility * np.sqrt(horizon)
    return ndtr((-margin-drift*horizon)/scale) + np.exp(
        -2*drift*margin/volatility**2 + log_ndtr((drift*horizon-margin)/scale)
    )


def evaluate(rho, order):
    x, sigma, nu, drift, first = .25, .23, .20, .08-.02-.015+(.20**2-.23**2)/2, 1.
    common, own = rho*sigma-nu, sigma*np.sqrt(1-rho**2)
    a = np.hypot(common, own)
    s, k = own*np.sqrt(first), 2*x/(a*a*first)
    nodes, weights = leggauss(order)
    bounds = np.r_[-10., ndtri(np.arange(1,16)/16.), 10.]
    durations = [.25, 1.]
    binned = []
    second_moments = []
    for lo, hi in zip(bounds[:-1], bounds[1:]):
        z = (lo+hi)/2 + (hi-lo)/2*nodes
        zw = weights*(hi-lo)/2*np.exp(-z*z/2)/np.sqrt(2*np.pi)
        m = x+drift*first+common*np.sqrt(first)*z
        current = ndtr(-m/s)+np.exp(-k*m+.5*(k*s)**2+log_ndtr((m-k*s*s)/s))
        # End margin y conditioned on the observed shared endpoint. Given both endpoints,
        # the projected margin bridge retains total quadratic variation a^2.
        upper = np.maximum(0.,m+12*s)
        y = upper[:,None]*(1+nodes)/2
        density = np.exp(-.5*((y-m[:,None])/s)**2)/(s*np.sqrt(2*np.pi))
        survival = -np.expm1(-k*y)
        yw = upper[:,None]*weights/2*density*survival
        future = [np.sum(yw*hit(y,drift,a,dt),axis=1) for dt in durations]
        functions = np.stack([current]+future,axis=1)
        binned.append(zw @ functions)
        second_moments.append(zw @ (functions**2))
    binned = np.array(binned)
    marginal = binned.sum(0)
    law = np.array([hit(x,drift,a,first)]+[
        hit(x,drift,a,first+dt)-hit(x,drift,a,first) for dt in durations
    ])
    continuous = np.maximum(0.,np.sum(second_moments,axis=0)-marginal**2)
    assert np.max(abs(law-marginal))<3.e-11
    rows=[]
    for bits in range(5):
        nbins = 2**bits
        conditional = binned.reshape(nbins,16//nbins,3).sum(1)*nbins
        var = np.mean((conditional-marginal)**2,0)
        if rows:
            assert min(var-np.array(rows[-1]['mse_reduction'])) >= -1.e-12
        assert np.all(var <= continuous+1.e-12)
        if abs(common)<1.e-12:
            assert max(var)<1.e-22 and max(continuous)<1.e-13
        frac=[float(z/v) if v>1.e-12 else None for z,v in zip(var,continuous)]
        rows.append(dict(bits=bits,conditional_means=conditional.tolist(),
                         mse_reduction=var.tolist(),fraction_of_observable_variance=frac))
    return dict(rho=rho,common_loading=common,marginal=law.tolist(),
                marginal_integration_error=float(max(abs(law-marginal))),
                continuous_endpoint_explained_variance=continuous.tolist(),packing=rows)


def compute():
    results=[]
    for rho in [-.5,.25,.8,.20/.23]:
        coarse=evaluate(rho,48); fine=evaluate(rho,96)
        error=max(np.max(np.abs(np.asarray(r1['conditional_means'])-r2['conditional_means']))
                  for r1,r2 in zip(coarse['packing'],fine['packing']))
        assert error<1.e-10
        fine['quadrature_conditional_mean_discrepancy']=float(error)
        results.append(fine)
    return dict(targets=['completed first window','future first hit, next quarter','future first hit, next full window'],
                binning='equal-probability quantiles of observed shared endpoint innovation',
                start_margin=.25,first_window=1.,reset=False,results=results)


if __name__=='__main__':
    payload=compute()
    Path(sys.argv[1]).write_text(json.dumps(payload,indent=2,allow_nan=False)+'\n')
    for result in payload['results']:
        print(result['rho'],result['marginal'],result['continuous_endpoint_explained_variance'],
              result['packing'][1]['conditional_means'],result['packing'][1]['fraction_of_observable_variance'],flush=True)
