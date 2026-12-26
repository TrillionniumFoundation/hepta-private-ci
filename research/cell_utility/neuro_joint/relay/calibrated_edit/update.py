"""Calibration is label-free. Feedback uses only its own counts and right sides."""
from time import perf_counter,process_time

import numpy as np
from scipy.linalg import solve

from ..fit import BATCH
from ..model import check
from ..native_edit.update import elapsed
from ..reduction.edit.adapt import measure


ARMS = ("calibrated","mixed","matched","native_bp","full")


def prepare(native,x,p,hi):
    # Passing a matrix (not the corpus object) precludes indexing any labels here.
    z,_ = native.features(x,p,hi)
    z = z.astype(float)
    covariance = (z.T@z)/len(z)
    spectrum,basis = np.linalg.eigh(covariance)
    check(spectrum.min()>=-1e-10*max(1.,spectrum.max()),"not PSD")
    return np.maximum(spectrum,0.),basis


def estimate(spectrum,n,b):
    values,u = spectrum
    return u@((u.T@b)/(4.+n*values))


def rhs(z,r):
    out = np.zeros(241)
    for start in range(0,len(z),BATCH):
        a = z[start:start+BATCH]
        target = r[start:start+BATCH].astype(np.float32)
        out += a.T@target
    return out


def feedback(native,data,groups,p,hi,spectrum,skip=False):
    start = process_time(),perf_counter()
    cost,states,ledger = {},{},{}
    n,b = 0,np.zeros(241)
    def update(j,z,r):
        nonlocal n
        term = rhs(z,r)
        ledger[j] = len(z),term
        n += len(z)
        b[:] += term
        return estimate(spectrum,n,b)
    for source,take in enumerate(groups):
        if skip and source==3:
            continue
        z,q = measure(cost,"features",native.features,data.x[take],p,hi)
        beta = measure(cost,"update",update,source,z,data.y[take]-q)
        if source==3:
            states["half"] = beta
    states["rebuilt" if skip else "complete"] = beta
    cost["charged"] = elapsed(start)
    if not skip:
        def remove():
            count,term = ledger.pop(3)
            return estimate(spectrum,n-count,b-term)
        states["removed"] = measure(cost,"withdraw",remove)
    return states,cost


def pair(a,b):
    return {field:a[field]+b[field] for field in ("cpu","wall")}


def execute(native,data,cal,groups,p,hi):
    setup = {}
    def acquire():
        return prepare(native,data.x[cal],p,hi)
    spectrum = measure(setup,"acquire",acquire)
    states,cost = feedback(native,data,groups,p,hi,spectrum)
    prior,clean = feedback(native,data,groups,p,hi,spectrum,True)
    states.update(prior)
    # Replicate acquisition without ever seeing feedback outcomes. The
    # new spectrum is checked independently, never substituted in training.
    again = measure(setup,"acquire_check",acquire)
    check(all(np.array_equal(x,y) for x,y in zip(again,spectrum,strict=True)),"cold check")
    cost.update(setup)
    cost.update(rebuild=clean["charged"],combined=pair(cost["charged"],cost["withdraw"]))
    cost.update(cold=pair(cost["acquire"],cost["charged"]),
                cold_combined=pair(cost["acquire"],cost["combined"]),
                cold_rebuild=pair(cost["acquire_check"],cost["rebuild"]))
    return states,cost,spectrum


def drift(spectrum,n,gram,b):
    # Compare exact feedback second moment and surrogate at the identical
    # accumulated right side. Actual float32 Gram discrepancies are separate.
    d,u = spectrum
    h = 4.+n*d
    inv = u/np.sqrt(h)
    g = gram+4.*np.eye(241)
    q = inv.T@g@inv
    ev = np.linalg.eigvalsh(.5*(q+q.T))
    check(ev[0]>0.,"singular spectrum")
    rho = float(np.max(np.abs(ev-1.)))
    tight = float(np.max(np.abs(1.-1./ev)))
    approx = estimate(spectrum,n,b)
    actual = solve(g,b,assume_a="pos")
    def norm(v):
        return np.linalg.norm(np.sqrt(h)*(u.T@v))
    denom = float(norm(approx))
    error = float(norm(approx-actual))
    check(error<=tight*denom+1e-8,"drift bound")
    return approx,actual,dict(rows=n,minimum=float(ev.min()),maximum=float(ev.max()),
                              rho=rho,loose=rho/(1.-rho) if rho<1. else None,
                              tight=tight,relative=error/denom if denom else None)


def audit(native,data,groups,p,hi,spectrum,states):
    total,b,n = np.zeros((241,241)),np.zeros(241),0
    checks,stress = {},{}
    def stage(name):
        approx,actual,cert = drift(spectrum,n,total,b)
        check(np.max(np.abs(approx-states["calibrated"][name]))<1e-7,"changed RHS")
        cert.update(numeric_gap=float(np.linalg.norm(actual-states["mixed"][name])))
        checks[name] = cert
    for j,take in enumerate(groups):
        z,q = native.features(data.x[take],p,hi)
        right = rhs(z,data.y[take]-q)
        x = z.astype(float)
        part = x.T@x
        total += part
        b += right
        n += len(take)
        if j==0:
            v,ref,cert = drift(spectrum,8*n,8*part,8*right)
            checks["repeat"] = cert
            stress.update(calibrated=v,empirical=ref)
        if j==3:
            drop = part,right,len(take)
            stage("half")
    stage("complete")
    total -= drop[0]
    b -= drop[1]
    n -= drop[2]
    stage("removed")
    return checks,stress
