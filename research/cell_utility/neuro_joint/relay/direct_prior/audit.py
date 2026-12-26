"""Diagnostics on original local rows. Keep these separate from the root estimator."""
import numpy as np
from scipy.linalg import eigvalsh

from ..direct_shards.wire import N
from ..model import check
from .metric import K,PRIMARY,aggregate,blocks


FIELDS = ("off_error","off_truth","off_relative","condition","lambda_low","lambda_high")


def schema(rows):
    chains,exclusive = blocks(PRIMARY)
    for a,_ in rows:
        h = a[:,:K]
        check((h[:,0]==1).all() and ((h==0)|(h==1)).all(),"binary")
        check(all((np.diff(h[:,chain],axis=1)<=0).all() for chain in chains),"thresholds")
        check((h[:,exclusive].sum(axis=1)<=1).all(),"exclusive")


def diagnostics(rows,packets,name,metric):
    schema(rows)
    actual = sum(a[:,:K].T@a[:,:K] for a,y in rows[1:])
    approximation = aggregate(packets,name)[0]
    actual.flat[::K+1] = 0.
    approximation.flat[::K+1] = 0.
    truth = float(np.linalg.norm(actual))
    error = float(np.linalg.norm(approximation-actual))
    h = sum(a.T@a for a,y in rows)+4.*np.eye(N)
    spectrum = eigvalsh(h,metric)
    low,high = float(spectrum[0]),float(spectrum[-1])
    check(0<low<=high and truth>0,"positive spectrum and nontrivial block")
    return [error,truth,error/truth,high/low,low,high]
