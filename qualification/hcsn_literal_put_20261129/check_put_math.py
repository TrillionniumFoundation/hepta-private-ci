"""Independent verification using a byte-pinned copy of the original pricing module."""
import argparse
from dataclasses import replace
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq, minimize_scalar

from put_pricing import common_wall_put, decay_exponent, endpoint_put_table, strike_for_boundary


def original(path):
    raw = path.read_bytes()
    sha = hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()
    if sha != 'c407196927e11ff15553b10728513c19506ff678':
        raise ValueError('Expected immutable #7284 pricing.py')
    spec = importlib.util.spec_from_file_location('original_hcsn_pricing', path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module, sha


def discounted_first_passage(distance, law):
    """Independent integral for the discounted value of a one-dollar hitting claim."""
    mu = law.r - law.payout - .5*law.sigma**2
    def integrand(t):
        exponent = -law.r*t - (distance+mu*t)**2/(2*law.sigma**2*t)
        return distance*math.exp(exponent)/(law.sigma*math.sqrt(2*math.pi)*t**1.5)
    return quad(integrand,0,np.inf,epsabs=1e-13,epsrel=1e-13,limit=250)[0]


def run(path):
    module, sha = original(path)
    base = module.Contract()
    prices = module.Prices(base)
    gamma = decay_exponent(base.r,base.payout,base.sigma)
    root = brentq(lambda b: .5*base.sigma**2*b*(b-1)+(base.r-base.payout)*b-base.r,
                  -100.,-.00000001,xtol=1e-14)
    b = prices.boundary
    k = strike_for_boundary(b, gamma)
    rows = []
    grid = np.linspace(.015,1.30,12)
    table = endpoint_put_table(base,grid,module.Prices)
    endpoints = [module.Prices(replace(base,principal=base.principal*s)).boundary for s in (.72,1.28)]
    endpoint_k = [strike_for_boundary(boundary,gamma) for boundary in endpoints]
    b_errors, k_errors, errors, derivs, quadrature = [],[],[],[],[]
    for f in (0.,.125,.37,.5,.875,1.):
        scale = .72+.56*f
        here = module.Prices(replace(base,principal=scale*base.principal))
        interpolated = (1-f)*table[0]+f*table[1]
        value = common_wall_put(grid,here.boundary,gamma)
        b_errors.append(abs((1-f)*endpoints[0]+f*endpoints[1]-here.boundary))
        k_errors.append(abs((1-f)*endpoint_k[0]+f*endpoint_k[1]-strike_for_boundary(here.boundary,gamma)))
        errors.append(float(np.max(abs(interpolated-value))))
        step = 1e-3
        def issue(offset):
            st = module.Prices(replace(base,principal=scale*base.principal+step*offset))
            return common_wall_put(grid,st.boundary,gamma)
        fd = (issue(-2)-8*issue(-1)+8*issue(1)-issue(2))/(12*step)
        slope = (table[1]-table[0])/(.56*base.principal)
        derivs.append(float(abs(fd-slope).max()))
        for x in (.015,.30,1.3):
            discounted = discounted_first_passage(x,base)
            oracle = (strike_for_boundary(here.boundary,gamma)-here.boundary)*discounted
            direct = float(common_wall_put(x,here.boundary,gamma))
            quadrature.append(abs(oracle-direct))
        rows.append(dict(principal=scale*base.principal,boundary=here.boundary,
                         strike=strike_for_boundary(here.boundary,gamma)))
    eps = b*1e-5
    def asset_value(v):
        return float(common_wall_put(math.log(v/b),b,gamma))
    left = (3*asset_value(b)-4*asset_value(b-eps)+asset_value(b-2*eps))/(2*eps)
    right = (-3*asset_value(b)+4*asset_value(b+eps)-asset_value(b+2*eps))/(2*eps)
    equity_right = (-3*prices.equity(0)+4*prices.equity(math.log1p(eps/b))-prices.equity(math.log1p(2*eps/b)))/(2*eps)
    # Select the best competing threshold independently at V=1.5B, where continuation is optimal.
    spot = 1.5*b
    def alternative(h):
        return (k-h)*discounted_first_passage(math.log(spot/h),base)
    best = minimize_scalar(lambda h:-alternative(h),bounds=(.4*b,min(k,spot)),method='bounded',
                           options={'xatol':2e-9})
    asset_gradient = []
    boundary_gradient = []
    for ratio in (.8,1.09,1.7):
        v = ratio*b
        pspot = lambda dv: float(common_wall_put(math.log((v+dv)/b),b,gamma))
        pwall = lambda db: float(common_wall_put(math.log(v/(b+db)),b+db,gamma))
        derivative = lambda fun: (fun(-2*eps)-8*fun(-eps)+8*fun(eps)-fun(2*eps))/(12*eps)
        asset_reference = -1 if ratio<1 else -ratio**(-gamma-1)
        wall_reference = 1+1/gamma if ratio<1 else (1+1/gamma)*ratio**(-gamma)
        asset_gradient.append(abs(derivative(pspot)-asset_reference))
        boundary_gradient.append(abs(derivative(pwall)-wall_reference))
    assert abs(-root-gamma)<1e-12
    assert max(abs(left+1),abs(right+1),abs(equity_right))<2e-8
    assert max(b_errors+k_errors+errors+quadrature)<1e-10
    assert max(derivs+asset_gradient+boundary_gradient)<1e-7
    assert best.success and abs(best.x-b)<2e-5
    assert abs(k-94.5768265296)<1e-8 and abs(b-67.4415153906)<1e-8
    return dict(pricing_git_blob=sha,pin='896a2432ce7170cdd6ee2c39be4b830d3f83ae61',
                put_source_sha256=hashlib.sha256(Path(__file__).with_name('put_pricing.py').read_bytes()).hexdigest(),
                gamma=gamma,numerical_beta=root,table_I_principal=base.principal,
                table_I_coupon=base.coupon,table_I_boundary=b,table_I_strike=k,
                put_at_contact=asset_value(b),equity_at_contact=prices.equity(0),
                left_put_asset_derivative=left,right_put_asset_derivative=right,
                right_equity_asset_derivative=equity_right,optimized_stopping_threshold=best.x,
                original_credit_loss_at_wall=prices.credit_loss(0.),contracts=rows,
                max_boundary_interpolation_error=max(b_errors),max_strike_interpolation_error=max(k_errors),
                max_put_table_interpolation_error=max(errors),max_principal_gradient_error=max(derivs),
                max_fixed_boundary_asset_gradient_error=max(asset_gradient),
                max_fixed_asset_boundary_gradient_error=max(boundary_gradient),
                max_independent_discounted_first_passage_price_error=max(quadrature))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--pricing',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args()
    with a.output.open('x') as out:
        json.dump(run(a.pricing),out,indent=2,allow_nan=False)
        out.write('\n')
