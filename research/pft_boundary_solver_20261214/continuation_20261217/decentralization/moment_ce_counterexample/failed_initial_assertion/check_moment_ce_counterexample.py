"""Exact rational moment check and scalar illustrative CE roots; no model inputs."""
import hashlib
import json
import math
from pathlib import Path
import time
from fractions import Fraction as F

A = tuple(map(F, [-1, 0, 0, 1, 1]))
B = (F(-3, 5), F(3, 5), F(-4, 5), F(4, 5), F(1))
Y = (0, 0, 0, 0, 1)

def moments(h):
    return {'n': len(h), 'sum_h': sum(h), 'sum_h_squared': sum(x*x for x in h),
            'sum_h_y': sum(x*y for x,y in zip(h,Y)),
            'class_h_sums': tuple(sum(x for x,y in zip(h,Y) if y==k) for k in (0,1)),
            'class_counts': tuple(Y.count(k) for k in (0,1))}

def sigmoid(x):
    return 1/(1+math.exp(-x))

def derivative(h, t, regularizer):
    return sum(float(x)*(sigmoid(float(x)*t)-y) for x,y in zip(h,Y))/len(h)+regularizer*t

def root(h, regularizer):
    lo, hi = 0., 2.
    assert derivative(h,lo,regularizer)<0<derivative(h,hi,regularizer)
    for _ in range(80):
        mid=(lo+hi)/2
        if derivative(h,mid,regularizer)<0: lo=mid
        else: hi=mid
    return (lo+hi)/2

def encode(value):
    if isinstance(value,F):return str(value)
    if isinstance(value,dict):return {k:encode(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)):return [encode(v) for v in value]
    return value

if __name__=='__main__':
    tick=time.perf_counter()
    assert moments(A)==moments(B)
    assert sum(x**4 for x in A)==F(3)
    assert sum(x**4 for x in B)==F(1162,625)
    assert sum(A)/2-sum(x*y for x,y in zip(A,Y))==F(-1,2)
    rows=[]
    for regularizer in (0.,1e-4,.1,10.):
        a,b=root(A,regularizer),root(B,regularizer)
        assert 0<b<a
        rows.append({'lambda':regularizer,'t_A':a,'t_B':b,'t_A_minus_t_B':a-b,
                     'absolute_gradient_A':abs(derivative(A,a,regularizer)),
                     'absolute_gradient_B':abs(derivative(B,b,regularizer))})
    assert abs(rows[0]['t_A']-math.log(2))<1e-14
    result={'schema':'pft.same-moments-different-ce-optima.v1','passed':True,
            'exact_rational_moments':encode(moments(A)),
            'fourth_moments':{'A':str(sum(x**4 for x in A)),'B':str(sum(x**4 for x in B))},
            'unregularized_zero_gradient':'-1/10','unregularized_zero_hessian':'3/20',
            'numerical_illustrations':rows,'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'scope':'Analytic strict ordering is proved in the companion note; these scalar checks are not natural-model experiments.',
            'model_or_heldout_data_read':False,'wall_seconds':time.perf_counter()-tick}
    destination=Path(__file__).with_name('MOMENT_CE_COUNTEREXAMPLE_RESULTS.json')
    with destination.open('x') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print(json.dumps(result,sort_keys=True))
