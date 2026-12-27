"""Decode boundary samples on a declared monotone chart without teacher states."""
import numpy as np
from scipy.signal import savgol_filter


def chart_bounds(profile, chart):
    """Conservative bounds; the companion exact-rational checker proves signs."""
    xlo, xhi = chart["margin"]
    zlo, zhi = chart["adaptation"]
    if not profile.low < xlo < xhi < profile.high or not zlo < zhi:
        raise ValueError("invalid inversion chart")
    degree = np.arange(len(profile.bpoly), dtype=float)
    residual = np.sum(abs(profile.bpoly[2:])*degree[2:]**2)
    beta_min = (profile.bpoly[1]-residual)/profile.static["half"]
    beta_max = (abs(profile.bpoly[1])+residual)/profile.static["half"]
    zmax = max(abs(zlo), abs(zhi))
    bz_min = beta_min*profile.amplitude*(1-zmax*zmax)
    d_min = min(profile.fold(x,z) for x in (xlo,xhi) for z in (zlo,zhi))
    if zmax >= 1 or beta_min <= 0 or d_min <= 0 or np.any(bz_min <= 0):
        raise ValueError("chart does not prove a unique monotone inverse")
    return {"beta_min": float(beta_min), "beta_max": float(beta_max),
            "bz_min": bz_min.tolist(), "D_min": float(d_min)}


def invert_jet(profile, values, slopes, chart):
    """First boundary jet gives x,z; W, gain and recovery are never arguments."""
    bounds = chart_bounds(profile, chart)
    values, slopes = np.asarray(values), np.asarray(slopes)
    if values.shape != slopes.shape or values.ndim != 2 or values.shape[1] != profile.n:
        raise ValueError("boundary and slope shape mismatch")
    if not np.isfinite(values).all() or not np.isfinite(slopes).all():
        raise ValueError("nonfinite observed jet")
    xlo,xhi = chart["margin"]; zlo,zhi = chart["adaptation"]
    x, z = np.empty_like(values), np.empty_like(values)
    for node in range(profile.n):
        blo = profile.boundary_one(zlo,node)[0]
        bhi = profile.boundary_one(zhi,node)[0]
        value,slope = values[:,node],slopes[:,node]
        if np.any(value < blo) or np.any(value > bhi):
            raise ValueError("observed boundary leaves declared chart")
        lower,upper = np.full_like(value,zlo),np.full_like(value,zhi)
        for _ in range(56):
            middle = (lower+upper)/2
            smaller = profile.boundary_one(middle,node)[0] < value
            lower,upper = np.where(smaller,middle,lower),np.where(smaller,upper,middle)
        zz = (lower+upper)/2
        bz = profile.boundary_one(zz,node)[1]
        velocity = slope/bz
        def residual(xx):
            return profile.eta[node]*profile.q(xx)*(2*xx-zz)-velocity
        if np.any(residual(xlo)>0) or np.any(residual(xhi)<0):
            raise ValueError("observed slope leaves declared inverse branch")
        lower,upper = np.full_like(value,xlo),np.full_like(value,xhi)
        for _ in range(56):
            middle = (lower+upper)/2
            smaller = residual(middle)<0
            lower,upper = np.where(smaller,middle,lower),np.where(smaller,upper,middle)
        x[:,node],z[:,node] = (lower+upper)/2,zz
    return x,z,bounds


def decode_samples(profile, times, boundaries, chart, filter_settings):
    times,boundaries = np.asarray(times),np.asarray(boundaries)
    dt = times[1]-times[0]
    if len(times)<3 or not np.allclose(np.diff(times),dt,atol=1e-12,rtol=0):
        raise ValueError("uniform observation grid required")
    half = int(round(filter_settings["half_window_time"]/dt))
    window = 2*half+1
    degree = filter_settings["polynomial_degree"]
    if window <= degree or window > len(times):
        raise ValueError("fixed smoothing window incompatible with samples")
    smoothed = savgol_filter(boundaries,window,degree,axis=0,mode="interp")
    derivative = savgol_filter(boundaries,window,degree,deriv=1,delta=dt,axis=0,mode="interp")
    indices = np.arange(half,len(times)-half)
    x,z,bounds = invert_jet(profile,smoothed[indices],derivative[indices],chart)
    c = profile.features(x,z)
    return {"times": times[indices], "x": x, "z": z,
            "boundary": smoothed[indices], "slope": derivative[indices],
            "indices": indices, "bounds": bounds,
            "minimum_observed_D": float(np.min(profile.fold(x,z))),
            "minimum_observed_bz": float(np.min(c["bz"])),
            "window_points": window}
