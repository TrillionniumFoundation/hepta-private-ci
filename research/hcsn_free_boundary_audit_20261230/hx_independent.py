"""Independent high-precision Eq12 audit of the already-stabilized HX kernel.

This script does not claim a new production repair, network experiment, or
extension of R11's API. Original equations are evaluated at 80 decimal digits.
"""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

import mpmath as mp
import numpy as np
from scipy.integrate import quad
from scipy.special import log_ndtr, ndtr

NAMES = ('r','delta','sigma','alpha','tax','liquidity','maturity','coupon','principal')
PINS = {'kernel.py':'509a4811d9f6ac9b96ef8933e82bd8ad6045f040',
        'oracle.py':'57d2b9ce486437df830176aa0819ee83ebf43121',
        'cashflow_oracle.py':'8d12b030a96466454f8dd8302e45a0f3f5785f96'}
REPOSITORY_PATHS = {
    'kernel':'tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py',
    'oracle':'tools/hcsn/rollover_oracle_20261228/oracle.py',
    'cashflow_oracle':'tools/hcsn/rollover_oracle_20261228/cashflow_oracle.py',
}


def exact_expression(t):
    r,d,sig,alpha,tax,ell,m,C,P=t
    s2,q=sig*sig,r+ell
    a=(r-d-s2/2)/s2
    z,zq=mp.sqrt(a*a+2*r/s2),mp.sqrt(a*a+2*q/s2)
    eta,gamma=z-a,z+a
    s,c,p=sig*mp.sqrt(m),C/m,P/m
    Phi=lambda x:mp.erfc(-x/mp.sqrt(2))/2
    phi=lambda x:mp.exp(-x*x/2)/mp.sqrt(2*mp.pi)
    def B(y):
        if z+y==0:
            return s*phi(z*s)-z*s*s*Phi(-z*s)
        return (Phi(y*s)-mp.exp((z*z-y*y)*s*s/2)*Phi(-z*s))/(z+y)
    IF,IG=B(-a)+B(a),B(-zq)+B(zq)
    gap,discount=p-c/q,mp.exp(-q*m)
    cost=(1-tax)*C-mp.expm1(-q*m)*gap
    return (cost/eta+discount*gap*IF+c/q*IG)/(s2*(gamma+1)/2+alpha/m*IG)


def high_precision(theta):
    with mp.workdps(80):
        t=[mp.mpf(str(x)) for x in theta]
        value=exact_expression(t)
        derivatives=[]
        for j in range(9):
            def f(x):
                arg=t.copy();arg[j]=x
                return exact_expression(arg)
            # The removable quotient needs extra guard precision when its
            # derivative is taken exactly at zero liquidity. Default mp.diff
            # lost ~1e-5 here; 100 guard bits agrees with 200 and 1e-20/1e-25
            # symmetric high-precision differences (retained v1 failure).
            derivatives.append(float(mp.diff(f,t[j],addprec=100)))
        return float(value),mp.nstr(value,80),np.asarray(derivatives)


def resolvent(theta):
    r,d,sig,alpha,tax,ell,m,C,P=theta
    s2,q=sig*sig,r+ell
    mu=r-d-s2/2;a=mu/s2;s=sig*math.sqrt(m)
    z=math.hypot(a,math.sqrt(2*r/s2));eta,gamma=z-a,z+a
    root=math.hypot(mu,math.sqrt(2*q*s2))
    def fg(x,k):
        if k==0:
            return ndtr((-x-mu*m)/s)+math.exp(-2*mu*x/s2+log_ndtr((-x+mu*m)/s))
        return (math.exp((-mu+root)*x/s2+log_ndtr((-x-root*m)/s))
                +math.exp((-mu-root)*x/s2+log_ndtr((-x+root*m)/s)))
    IF,IG=[quad(lambda y:math.exp(-y)*fg(y/eta,k),0,math.inf,
                epsabs=1e-12,epsrel=1e-12,limit=200)[0]/eta for k in (0,1)]
    gap=P/m-C/(m*q);discount=math.exp(-q*m)
    cost=(1-tax)*C-math.expm1(-q*m)*gap
    return (cost/eta+discount*gap*IF+C/(m*q)*IG)/(s2*(gamma+1)/2+alpha/m*IG)


def load_references(directory):
    modules={}
    for name in ('oracle','cashflow_oracle','kernel'):
        path=Path(directory)/(name+'.py')
        if not path.is_file():path=Path(directory)/REPOSITORY_PATHS[name]
        raw=path.read_bytes()
        actual=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
        if actual!=PINS[path.name]:raise ValueError('source pin mismatch: '+path.name)
        spec=importlib.util.spec_from_file_location(name,path)
        module=importlib.util.module_from_spec(spec);sys.modules[name]=module
        spec.loader.exec_module(module);modules[name]=module
    return modules


def run(directory):
    modules=load_references(directory)
    oracle,cash,kernel=[modules[k] for k in ('oracle','cashflow_oracle','kernel')]
    rows=[]
    templates=[[.05,.02,.3,.6,.27,0.,2.,3.,50.],
               [.08,.02,.23,.6,.27,0.,1.,6.39,61.68]]
    for template_id,base in enumerate(templates):
        for ell in (0.,1e-16,1e-12,1e-10,1e-8,1e-6,1e-4,.01,.1):
            theta=base.copy();theta[5]=ell
            value,decimal,jac=high_precision(theta)
            p=oracle.Parameters(*theta)
            basis=np.eye(9)
            model=kernel.FullHX([kernel.Dual(x,basis[j]) for j,x in enumerate(theta)])
            rows.append({'template':template_id,'theta':dict(zip(NAMES,theta)),
                'mp_boundary_80dps':decimal,
                'resolvent_abs_error':abs(resolvent(theta)-value),
                'existing_oracle_abs_error':abs(oracle.boundary(p)['boundary']-value),
                'existing_cashflow_oracle_abs_error':abs(cash.boundary(p)['boundary']-value),
                'existing_internal_FullHX_abs_error':abs(float(model.b.v)-value),
                'existing_internal_FullHX_scaled_jacobian_error':float(np.max(abs(model.b.g-jac)/np.maximum(1.,abs(jac)))),
                'public_R11_domain':bool(np.all(np.asarray(theta)>=kernel.LOWER) and np.all(np.asarray(theta)<=kernel.UPPER))})
    keys=[k for k in rows[0] if k.endswith('error')]
    metrics={k:max(row[k] for row in rows) for k in keys}
    return {'source_commit':'6d341283fb8c4eda5b147f77b4c8fb09c7e305ef',
            'audit_source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'source_pins':PINS,'provider':'local CPU independent numerical audit',
            'cases':len(rows),'acceptance':all(v<1e-8 for v in metrics.values()),
            'metrics':metrics,'rows':rows,
            'scope':'Existing zero/nearzero stabilization independently checked; internal calls do not expand public R11 domain; no network-performance claim.'}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--compare-dir',required=True)
    parser.add_argument('--output',required=True);args=parser.parse_args()
    result=run(args.compare_dir)
    Path(args.output).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:result[k] for k in ('acceptance','cases','metrics','scope')},indent=2))
    sys.exit(0 if result['acceptance'] else 1)
