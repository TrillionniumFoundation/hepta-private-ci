"""Validate an indexed rollover cell in the original price units, independently of ratio pricing."""
import json
import math
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.special import ndtr

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hcsn_stopped_voltage_20261201/deep-native-direct"))
from native_contract import Parameters, RolloverCell

BASE = Parameters()
S_DRIFT = 0.025
S_VOL = 0.16
N = 350_000


def reduction(rho):
    cross = rho * BASE.volatility * S_VOL
    var = BASE.volatility**2 + S_VOL**2 - 2 * cross
    ratio_vol = math.sqrt(var)
    raw_log_drift = BASE.rate - BASE.dividend - BASE.volatility**2/2 - S_DRIFT + S_VOL**2/2
    loading = (cross - S_VOL**2) / ratio_vol
    p = replace(BASE, rate=BASE.rate-S_DRIFT, volatility=ratio_vol)
    return RolloverCell(p), raw_log_drift, ratio_vol, loading


def estimate_equation(cell, rho, x):
    scale = 1.24
    v = scale * cell.boundary * math.exp(x)
    def equity(v, s):
        return s * cell.equity(math.log(v / (s * cell.boundary)))
    def loss(v,s):
        return s * ((cell.amortized + cell.terminal) - cell.bond(math.log(v / (s*cell.boundary))))
    e = equity(v, scale)
    def residual(h):
        hv, hs = v*h, scale*h
        ep, em = equity(v+hv, scale), equity(v-hv, scale)
        fp, fm = equity(v, scale+hs), equity(v, scale-hs)
        ev, es = (ep-em)/(2*hv), (fp-fm)/(2*hs)
        evv, ess = (ep+em-2*e)/hv**2, (fp+fm-2*e)/hs**2
        evs = (equity(v+hv, scale+hs)-equity(v+hv,scale-hs)-equity(v-hv,scale+hs)+equity(v-hv,scale-hs))/(4*hv*hs)
        generator = ((BASE.rate-BASE.dividend)*v*ev + S_DRIFT*scale*es + .5*BASE.volatility**2*v**2*evv
                     + .5*S_VOL**2*scale**2*ess + rho*BASE.volatility*S_VOL*v*scale*evs)
        cash = BASE.dividend*v + scale*(cell.bond(x)-cell.overhead)
        return generator - BASE.rate*e + cash
    h = 1e-5
    scale_gradient = lambda f: (f(v, scale*math.exp(h))-f(v,scale*math.exp(-h)))/(2*h)
    gap = cell.amortized+cell.terminal-cell.bond(x)
    dl = -(cell.bond(x+h)-cell.bond(x-h))/(2*h)
    return {"pde_residuals": [residual(hh) for hh in (1e-3,3e-4,1e-4)],
            "equity_log_scale_derivative":scale*(cell.equity(x)-cell.equity_gradient(x)),
            "equity_derivative_finite_difference":scale_gradient(equity),
            "loss_log_scale_derivative":scale*(gap-dl),
            "loss_derivative_finite_difference":scale_gradient(loss),
            "common_scale_normalized_price_error":abs(equity(3.1*v,3.1*scale)/(3.1*scale)-e/scale)}


def original_units(rng, cell, x, raw, vol, orthogonal_loading):
    residual_vol = math.sqrt(max(0,S_VOL**2-orthogonal_loading**2))
    def surviving_payment(time):
        z, z_perp = rng.normal(size=(2,N))
        root = np.sqrt(time)
        y = x + raw*time + vol*root*z
        surv = -np.expm1(-2*x*np.maximum(y,0)/(vol**2*time))
        index = np.exp((S_DRIFT-S_VOL**2/2)*time + root*(orthogonal_loading*z + residual_vol*z_perp))
        return np.exp(-(BASE.rate+BASE.premium)*time) * index * surv, surv
    coupon, _ = surviving_payment(rng.uniform(0,BASE.maturity,N))
    principal, survive = surviving_payment(BASE.maturity)
    # The sign of the conditional hitting drift is always toward the barrier.
    if abs(raw)<1e-12:
        times=(x/vol/rng.normal(size=N))**2
    else:
        times=rng.wald(x/abs(raw),x*x/(vol*vol),size=N)
    active = times<=BASE.maturity
    if raw>0:
        active &= rng.uniform(size=N)<math.exp(-2*x*raw/vol**2)
    t = times[active]
    w_hit = (-x-raw*t)/vol
    s_hit = np.exp((S_DRIFT-S_VOL**2/2)*t+orthogonal_loading*w_hit+residual_vol*np.sqrt(t)*rng.normal(size=len(t)))
    recovered = np.zeros(N)
    recovered[active]=cell.recovery_value*np.exp(-(BASE.rate+BASE.premium)*t)*s_hit
    flows=cell.coupon*BASE.maturity*coupon + cell.face*principal + recovered
    def measure(values, exact):
        se=float(values.std(ddof=1)/np.sqrt(N))
        return {"estimate":float(values.mean()),"standard_error":se,"exact":exact,"z":float((values.mean()-exact)/se)}
    u=x/vol
    w=raw/vol
    raw_prob=ndtr(-u-w)+math.exp(-2*u*w)*ndtr(-u+w) # M=1
    return {"indexed_bond":measure(flows,cell.bond(x)),
            "raw_hit_probability":measure(1-survive,raw_prob),
            "price_tilt_hit_probability":cell.passage(x,BASE.maturity)}


def main():
    rng=np.random.default_rng(20261201)
    out=[]
    for rho in (-.55,0.,.65):
        cell, raw, vol, load = reduction(rho)
        for x in (.08,.23,.46):
            out.append({"rho":rho,"x":x,"relative_volatility":vol,"original_log_drift":raw,
                        "pricing_log_drift":cell.drift,"relative_boundary":cell.boundary,
                        **original_units(rng,cell,x,raw,vol,load),**estimate_equation(cell,rho,x)})
    print(json.dumps({"paths_per_row":N,"rows":out},indent=2))

if __name__=="__main__":
    main()
