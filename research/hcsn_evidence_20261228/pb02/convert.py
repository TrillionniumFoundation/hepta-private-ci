"""Offline numerical subrecords only. No runtime credentials, headers or solver claims."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import ctypes
import ctypes.util
import math

import numpy as np

from tools.hcsn.native24_mapping_20261228.measure import inputs,errors
from tools.hcsn.native24_mapping_20261228.transfer import POINTS

GRID = np.vstack((POINTS, [[2.,1.],[0.,2.],[1.,2.],[2.,2.],[3.,0.],[3.,1.]]))
MIX = np.array([[[1.,0.],[1.,0.],[0.,1.]]])
SUM3 = np.array([[[1.,-1.],[1.,-1.],[1.,-1.],[0.,1.]]])
SUM2 = np.array([[[1.,-1.],[1.,-1.],[0.,1.]]])


def validate(w):
    if not (w.ndim==3 and len(w)>0 and 1<=w.shape[1]<=4096 and 2<=w.shape[2]<=256
            and w.dtype.kind=='f' and np.isfinite(w).all()):
        raise ValueError('parameter layout')


def encode(w):
    validate(w)
    return w.astype('>f8').tobytes()


def decode(raw,n,di,do):
    if (any(type(v) is not int or v<1 for v in [n,di,do]) or
            type(raw) is not bytes or len(raw)!=8*n*di*do):
        raise ValueError('record length')
    w = np.frombuffer(raw,dtype='>f8').astype(float).reshape(n,di,do)
    validate(w)
    return w


def coefficients(theta,x):
    # theta is (bias,u,v). No targets or archived predictions enter this function.
    if theta.shape!=(len(x),3) or x.shape!=(len(theta),2):
        raise ValueError('alignment')
    base = theta[:,[1,2,0]].astype(float)
    if not np.isfinite(base).all() or not np.isfinite(x).all():
        raise ValueError('finite input')
    if not (np.array_equal(base.astype('<f4'),base) and np.array_equal(x.astype('<f4'),x)):
        raise ValueError('f32 source')
    prod = base[:,:2]*x
    partial32 = prod.astype('<f4').sum(axis=1,dtype='<f4').astype(float)
    delta = partial32-(prod[:,0]+prod[:,1])
    shifted = base.copy()
    shifted[:,2] += delta
    def dual(t):
        w = np.stack((t,-t),axis=2)
        w[:,2,1] += 1.
        return w
    diagonal = base[:,:,None]*np.eye(3)[None,:,:]
    return dict(direct=dual(base), corrected=dual(shifted), terms=diagonal,
                mix=MIX, sum2=SUM2, sum3=SUM3)


def evaluate(w,x):
    """For these matrices every individual F64 product is exact (see check_exact)."""
    validate(w)
    if (len(w) not in (1,len(x)) or x.ndim!=2 or x.shape[1]!=w.shape[1]
            or not np.isfinite(x).all()):
        raise ValueError('features')
    y = np.zeros((len(x),w.shape[2]))
    for j in range(x.shape[1]):
        y = y+w[:,j,:]*x[:,j,None]
    if not np.isfinite(y).all():
        raise ValueError('output')
    return y


def check_exact(w,x):
    # Compare explicit FMA against all products and partial sums for the supplied rows.
    if hasattr(math,'fma'):
        fma = math.fma
    else:
        libc = ctypes.CDLL(ctypes.util.find_library('m'))
        fma = libc.fma
        fma.argtypes = [ctypes.c_double]*3
        fma.restype = ctypes.c_double
    y = np.zeros((len(x),w.shape[2]))
    for j in range(x.shape[1]):
        a,b,c = np.broadcast_arrays(w[:,j,:],x[:,j,None],y)
        out = np.fromiter((fma(u,v,t) for u,v,t in zip(a.flat,b.flat,c.flat)),
                          dtype=float,count=y.size).reshape(y.shape)
        y = y+a*b
        if not np.array_equal(out,y):
            raise ArithmeticError('FMA disagreement')
    return y.size*x.shape[1]


def append_one(x):
    return np.column_stack((x,np.ones(len(x))))


def predict(w,x,verify=False):
    count = 0
    def stage(name,features):
        nonlocal count
        result = evaluate(w[name],features)
        if verify:
            count += check_exact(w[name],features)
        return result.astype('<f4').astype(float)
    features = append_one(x)
    terms = stage('terms',features)
    part = stage('mix',terms)
    values = dict(direct=stage('direct',features), corrected=stage('corrected',features),
                  two=stage('sum3',append_one(terms)), three=stage('sum2',append_one(part)))
    return {k:np.clip(v,0.,1.) for k,v in values.items()}, count


def reference(theta,x):
    w = theta[:,[1,2,0]]
    products = w*append_one(x)
    old = np.clip(products.astype('<f4').sum(axis=1,dtype='<f4'),0.,1.)
    bias,u,v = theta.T
    exact = np.clip((bias+u*x[:,0])+v*x[:,1],0.,1.)
    return old,exact


def score(value,old,ideal):
    out = value[...,0]
    return dict(old_f32_mismatch=int((out.astype('<f4').view('<u4')!=old.astype('<f4').view('<u4')).sum()),
                old_f32=errors(out,old), ideal_f64=errors(out,ideal),
                max_sum_error=float(np.abs(value.sum(axis=-1)-1.).max()))


def experiment(source,receipts,emit=None):
    order,theta,x,y = inputs(source,receipts)
    table = {}
    loaded = {}
    if emit is not None:
        emit.mkdir(parents=True)
    for k,w in coefficients(theta,x).items():
        raw = encode(w)
        if emit is not None:
            path = emit/(k+'.bin')
            path.write_bytes(raw)
            raw = path.read_bytes()
        loaded[k] = decode(raw,*w.shape)
        if w.tobytes()!=loaded[k].tobytes():
            raise ArithmeticError('round trip')
        table[k] = dict(shape=list(w.shape), bytes=len(raw),sha256=sha256(raw).hexdigest())
    actual, nc = predict(loaded,x,verify=True)
    given,ideal = reference(theta,x)
    if given.tobytes()!=y.astype('<f4').tobytes():
        raise ArithmeticError('old publication')
    panel = [np.broadcast_to(point,x.shape) for point in GRID]
    grid = [predict(loaded,pt)[0] for pt in panel]
    match,target = [np.stack(v,axis=1) for v in zip(*(reference(theta,pt) for pt in panel))]
    wrong = actual['corrected'][:,0].astype('<f4')!=given
    old_partial = (x*theta[:,1:]).astype('<f4').sum(axis=1,dtype='<f4').astype(float)
    exact_sum = old_partial[wrong]+theta[wrong,0]
    raw_sum = evaluate(loaded['corrected'],append_one(x))[wrong,0]
    half = np.abs((given[wrong]-exact_sum)/np.spacing(given[wrong]))==.5
    one = np.abs((raw_sum-exact_sum)/np.spacing(exact_sum))==1.
    result = dict(order=order, numeric=table, current_partial_sums_checked_with_libm_fma=nc,
                  corrected_wrong_at_f32_midpoint_and_one_f64_ulp=int((half&one).sum()),
                  maximum_bias_adjustment=float(np.abs(loaded['corrected'][:,2,0]-theta[:,0]).max()),
                  methods={})
    for k,v in actual.items():
        eleven = np.stack([g[k] for g in grid],axis=1)
        def part(i):
            return dict(current=score(v[i],given[i],ideal[i]),eleven=score(eleven[i],match[i],target[i]))
        pos = 0
        details = []
        for item in order:
            details.append(part(slice(pos,pos+item['count'])))
            pos += item['count']
        result['methods'][k] = dict(**part(slice(None)),by_source=details)
    return result


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ['source','receipts','output']:
        p.add_argument(name,type=Path)
    p.add_argument('--emit',type=Path)
    args = p.parse_args()
    result = experiment(args.source,args.receipts,args.emit)
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    for k,r in result['methods'].items():
        print(k,r['current'],r['eleven'])
