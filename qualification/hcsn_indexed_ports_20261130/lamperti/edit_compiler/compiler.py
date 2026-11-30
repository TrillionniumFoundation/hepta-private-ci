"""Evaluate certified local gain edits after materializing the common physical price grid."""
import json
import math
from pathlib import Path
import platform
import sys
import time

import numpy as np
from scipy.interpolate import CubicHermiteSpline
from scipy.special import ndtr


def time_call(fn,repeats=7):
    times=[]
    for _ in range(repeats):
        start=time.perf_counter();out=fn();times.append(time.perf_counter()-start)
    return out,{'median_seconds':float(np.median(times)),'all_seconds':times}


def probabilities(z,mu=-.25):
    return ndtr(-z-mu)+np.exp(-2*mu*z)*ndtr(mu-z)


def raw(shift,base,e,p):
    out=[[],[],[]]
    for u,v in shift:
        den=1+u*e+v*p
        w=base/np.sqrt(den)
        out[0].append(w.sum(1))
        slope=-.5*w/den
        out[1].append((slope*e).sum(1))
        out[2].append((slope*p).sum(1))
    return [np.stack(v,axis=1) for v in out]


def build(m,w,e,p):
    coefficients=[]
    for n in range(m+1):
        c=(-1.)**n*math.comb(2*n,n)/4**n
        for i in range(n+1):
            coefficients.append(c*math.comb(n,i)*(w*e**i*p**(n-i)).sum(1))
    return np.stack(coefficients,axis=1)


def query(m,coef,edits):
    features=[[],[],[]];a,b=edits.T
    for n in range(m+1):
        for i in range(n+1):
            j=n-i
            features[0].append(a**i*b**j)
            features[1].append(i*a**max(0,i-1)*b**j)
            features[2].append(j*a**i*b**max(0,j-1))
    return [coef@np.stack(f) for f in features]


def main(table):
    start=time.perf_counter()
    x=np.linspace(.03,1.95,2048)
    t,w=np.polynomial.legendre.leggauss(32)
    u=x[:,None]*(t+1)/2
    e=CubicHermiteSpline(table['knots'],table['equity'],table['slope'])(u)
    p=np.exp(-table['gamma']*np.log1p(u))/table['gamma']
    v=.22**2+4*(.025*e+.018*p)
    base=x[:,None]*w/2/np.sqrt(v)
    a=4*.025*e/v;b=4*.018*p/v
    common_seconds=time.perf_counter()-start
    rng=np.random.default_rng(81306)
    directions=np.vstack([rng.uniform(-1,1,(64,2)),[[-1,-1],[-1,1],[1,-1],[1,1]]])
    sets=[]
    for radius in [.25,.75]:
        edits=radius*directions
        exact,exact_time=time_call(lambda:raw(edits,base,a,b))
        q=radius*np.max(a+b)
        levels=[]
        for order in range(1,5):
            matrix,btime=time_call(lambda:build(order,base,a,b))
            estimated,qtime=time_call(lambda:query(order,matrix,edits))
            z_error=float(np.abs(estimated[0]-exact[0]).max())
            p_error=float(np.abs(probabilities(estimated[0])-probabilities(exact[0])).max())
            gradient_error=max(float(np.abs(estimated[k]-exact[k]).max()) for k in (1,2))
            c=math.comb(2*(order+1),order+1)/4**(order+1)
            max_distance=base.sum(1).max()
            bound=max_distance*c*q**(order+1)/(1-q)
            dbound=max_distance*np.maximum(a,b).max()*c*((order+1)*q**order/(1-q)+q**(order+1)/(1-q)**2)
            assert min(estimated[0].ravel())>0
            assert z_error<=bound+1.e-12 and p_error<=(2/np.sqrt(2*np.pi)+.5)*bound+1.e-12
            assert gradient_error<=dbound+1.e-12
            levels.append(dict(order=order,coefficients=matrix.shape[1],max_distance_error=z_error,max_firing_probability_error=p_error,
                               max_relative_gain_derivative_error=gradient_error,distance_bound=bound,derivative_bound=dbound,
                               build=btime,all_edits_with_derivatives=qtime,coefficient_bytes=matrix.nbytes))
        sets.append(dict(relative_radius=radius,max_variance_relative_change=q,exact=exact_time,levels=levels))
    return dict(inputs=len(x),edits_per_set=len(directions),quadrature_points=32,common_price_materialization_seconds=common_seconds,
                processor=platform.machine(),numpy=np.__version__,sets=sets)


if __name__=='__main__':
    table=json.loads(Path(sys.argv[1]).read_text());result=main(table)
    Path(sys.argv[2]).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
