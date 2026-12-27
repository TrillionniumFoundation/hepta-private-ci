"""Bound arithmetic checks and a concrete unmerged-factor counterexample."""
import hashlib
import json
from fractions import Fraction as Q
from pathlib import Path
import struct
import numpy as np
import mpmath as mp
from exact_bound import PI, gelu_interval, grid_interval, Interval, sqrt_interval


def fword(x):
    return struct.pack('<f', float(x)).hex()


def qualify():
    checks = []
    def check(name, ok):
        if not ok:
            raise AssertionError(name)
        checks.append(name)
    for i,q in enumerate((Q(0),Q(1),Q(2),Q(1,3),Q(10**80+1,7),Q(1,2**300))):
        s = sqrt_interval(q)
        check('sqrt_'+str(i), s.lo*s.lo <= q <= s.hi*s.hi and s.hi-s.lo <= Q(1,2**128))
    check('pi_rational_known_interval', Q(3141592653589793238462643383279502884197,10**39)
          < PI.lo < PI.hi < Q(3141592653589793238462643383279502884198,10**39))
    for i,v in enumerate((Interval(Q(-2,3),Q(-1,3)),Interval(Q(-1,7),Q(2,7)),Interval(Q(0),Q(0)))):
        g = grid_interval(v)
        check('grid_'+str(i), g.lo<=v.lo<=v.hi<=g.hi)
    # Independent high precision checks are diagnostics, not the proof of erf bounds.
    mp.mp.dps = 160
    for i,x in enumerate((Q(0),Q(1,7),Q(-1,7),Q(3),Q(-3),Q(8),Q(-8),Q(16),Q(-16))):
        a,_ = gelu_interval(x)
        b,_ = gelu_interval(-x)
        difference = a-b
        check('gelu_symmetry_'+str(i), difference.lo <= x <= difference.hi)
        xx = mp.mpf(x.numerator)/x.denominator
        yy = xx*(1+mp.erf(xx/mp.sqrt(2)))/2
        check('gelu_high_precision_diagnostic_'+str(i),
              mp.mpf(a.lo.numerator)/a.lo.denominator <= yy
              <= mp.mpf(a.hi.numerator)/a.hi.denominator)
    # Same merged F32 weight = 1, radically different unmerged forward.
    x = np.float32(1+2**-23)
    B = np.array([1,-1],dtype=np.float32)
    A0 = np.array([1,0],dtype=np.float32)
    A1 = np.array([2**24,2**24-1],dtype=np.float32)
    def dot2(a,b):
        q = np.multiply(a,b,dtype=np.float32)
        return np.add(q[0],q[1],dtype=np.float32)
    merged0,merged1 = dot2(B,A0),dot2(B,A1)
    y0 = dot2(B,np.multiply(A0,x,dtype=np.float32))
    y1 = dot2(B,np.multiply(A1,x,dtype=np.float32))
    check('gauge_exact_real_equal',sum(Q(float(a))*Q(float(b)) for a,b in zip(A0,B))
          ==sum(Q(float(a))*Q(float(b)) for a,b in zip(A1,B))==1)
    check('gauge_merged_words_equal',fword(merged0)==fword(merged1)==fword(1))
    check('gauge_unmerged_forward_difference',fword(y0)==fword(x) and fword(y1)==fword(2))
    return {'schema':'hepta.wsp.cached-head-exact-reachability.qualification.v1',
            'checks':checks,'passed':len(checks),'failed':0,
            'gauge_witness':{'A_parent':[1,0],'A_candidate':[2**24,2**24-1],'B':[1,-1],
              'input':float(x),'merged_weight_parent':float(merged0),
              'merged_weight_candidate':float(merged1),'effective_budget_distance':0,
              'parent_forward':float(y0),'candidate_forward':float(y1),
              'forward_absolute_difference_exact':str(Q(float(y1))-Q(float(y0))),
              'scope':'Small constructed FP32 operator witness, not a Hepta checkpoint modification.'},
            'qualified_source_sha256':hashlib.sha256((Path(__file__).parent/'exact_bound.py').read_bytes()).hexdigest(),
            'qualification_source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'mpmath_diagnostic_is_not_used_in_bound_runner':True}


if __name__=='__main__':
    result=qualify()
    path=Path(__file__).parent/'QUALIFICATION.json'
    with path.open('x') as stream:
        json.dump(result,stream,sort_keys=True,indent=2,allow_nan=False);stream.write('\n')
    print(json.dumps({'checks':result['passed'],'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}))
