"""Reconcile recovered parameters, switch sensitivities and integer rank bounds."""
from fractions import Fraction
import json
import math
from pathlib import Path

BASE=Path(__file__).resolve().parent


def read(name):
    return json.loads((BASE/name).read_bytes())


def distance(a,b):
    return max(abs(x-y) for x,y in zip(a,b,strict=True))


def check():
    d=read('independent.json')
    f=read('fit.json')
    c=read('certificate.json')
    ref=read('../merton/flow.json')
    u=d['u']
    z=sum(u)/3
    assert abs(math.log(z)+d['values'][0])<1e-11
    for i,v in enumerate(u):
        exact=ref['results']['optimal']
        assert exact['low'][i]/ref['value_scale']<=v<=exact['high'][i]/ref['value_scale']
    V,R=d['resolved']['gradient']
    assert distance(V[:3],[.5*(1-u[0]/z),.5*(1-u[1]/z),.15])<1e-10
    assert R[:3]==[0,0,0] and max(map(abs,R[3:]))>.01
    assert distance(d['adjoint'],V)<1e-9
    for row in [*d['grids'],d['resolved']]:
        for i in (0,1):
            err=distance(row['gradient'][i],d['finite'][-1]['jacobian'][i])
            assert abs(err-row['error'][i])<1e-14
    assert max(d['resolved']['error'])<1e-6
    assert len(d['switches'])==2
    for item in d['gauge']:
        assert max(item.values())<1e-7
    final=d['kink']['traces'][-1]
    assert abs(final['left'][0])<1e-6 and final['right'][0]>.5
    for side in ('left','right'):
        assert abs(final[side][1]+.0121)<1e-7
    for a in d['resolved']['action_tau_one']:
        assert min(a)>=.05-1e-10 and abs(sum(a)-1)<1e-12
    for group in d['resolved']['action_derivative']:
        for vector in zip(*group,strict=True):
            assert abs(sum(vector))<1e-9
    bounds=[Fraction(v) for v in c['direction_lower']]
    assert min(bounds)>0 and 4*min(bounds)==Fraction(c['singular_lower'])
    for g,b,sign in zip(V,bounds,c['sign'],strict=True):
        assert g*sign>=float(b)-1e-11
    for name in ('identification_zero','identification_true'):
        assert f[name]['value']['rank']==8 and f[name]['first_action']['rank']==5
    assert f['identification_zero']['value']['singular'][-1]>c['decimal']>0
    for name in ('initial','values','noisy','policy','alternate'):
        row=f[name]
        assert abs(distance(row['parameters'],f['truth'])-row['max_parameter'])<1e-12
        assert abs(distance(row['parameters'][3:],f['truth'][3:])-row['dynamic_parameter_error'])<1e-12
    assert f['values']['max_parameter']<1e-6 and f['noisy']['max_parameter']>.01
    assert f['policy']['policy_regret']==f['alternate']['policy_regret']
    assert f['policy']['parameters'][:3]!=f['alternate']['parameters'][:3]
    assert f['policy']['dynamic_parameter_error']<1e-6
    assert f['alternate']['held_value_rmse']>f['policy']['held_value_rmse']>.02
    print('model and true-return gradient errors',d['resolved']['error'])
    print('minimum singular value lower bound',c['singular_lower'])
    print('calibration errors',f['values']['max_parameter'],f['noisy']['max_parameter'])


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    check()
