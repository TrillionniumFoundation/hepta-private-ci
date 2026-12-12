#!/usr/bin/env python3
"""Reproduce the near-boundary cancellation and validate a minimal repair.

Creates isolated patched copies and unified diffs; never edits historical files.
The independent oracle uses 80-digit original closed resolvent formulas, while
the repair uses an eight-point local Volterra quadrature with initial smooth fit.
"""
from dataclasses import replace
import difflib
import importlib.util
import json
from pathlib import Path
import sys

import mpmath as mp

ROOT=Path(__file__).resolve().parent
mp.mp.dps=80

LOCAL_METHOD='''    def _equity_near_boundary(self, x, derivative):
        """Stable local evaluation of the same finite-maturity equity equation.

        At the endogenous boundary E(0)=E_x(0)=0. The original closed
        resolvent subtracts O(1) terms to produce an O(x**2) value. This
        equivalent Volterra initial-value formula uses an eight-point
        Gauss--Legendre rule on a short interval and has no such subtraction.
        This local numerical stabilization is not a new closed-form claim.
        """
        nodes = (
            (-0.9602898564975363, 0.1012285362903763),
            (-0.7966664774136267, 0.2223810344533745),
            (-0.5255324099163290, 0.3137066458778873),
            (-0.1834346424956498, 0.3626837833783620),
            ( 0.1834346424956498, 0.3626837833783620),
            ( 0.5255324099163290, 0.3137066458778873),
            ( 0.7966664774136267, 0.2223810344533745),
            ( 0.9602898564975363, 0.1012285362903763),
        )
        boundary_source = (
            self.params.dividend * self.boundary
            + self.recovery_value - self.overhead
        )
        result = 0.0
        for node, weight in nodes:
            y = 0.5 * x * (1.0 + node)
            distance = x - y
            # The boundary value is retained explicitly, so subtracting debt
            # prices cannot destroy the leading source near y=0.
            cash = (
                boundary_source
                + self.params.dividend * self.boundary * expm1(y)
                + self.terminal * (1.0 - self.passage(y, self.params.maturity))
                + (self.recovery_value - self.amortized)
                * (self.passage(y, self.params.maturity, self.q) - 1.0)
            )
            if derivative:
                kernel = self.neg * exp(self.neg * distance) - self.pos * exp(self.pos * distance)
            else:
                kernel = -exp(self.neg * distance) * expm1((self.pos - self.neg) * distance)
            result += weight * kernel * cash
        return 0.5 * x * result / self.scale

'''


def patched_text(text):
    marker='    def _equity_resolvent(self, x, derivative):\n'
    if text.count(marker)!=1:
        raise ValueError('historical equity function is not unique')
    updated=text.replace(marker,LOCAL_METHOD+marker)
    old='''    def _equity_resolvent(self, x, derivative):
        if x <= 0:
            return 0.0
        return (
'''
    new='''    def _equity_resolvent(self, x, derivative):
        if x <= 0:
            return 0.0
        local_cutoff = min(0.02, 0.1 * self.width, 0.1 / (self.pos - self.neg))
        if x <= local_cutoff:
            return self._equity_near_boundary(x, derivative)
        return (
'''
    if updated.count(old)!=1:
        raise ValueError('historical equity body did not match')
    return updated.replace(old,new)


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    sys.modules[name]=mod
    spec.loader.exec_module(mod)
    return mod


class MPCell:
    """80-digit original closed resolvent, independently evaluated."""
    def __init__(self,p):
        self.p={k:mp.mpf(str(v)) for k,v in vars(p).items()}
        a=self.p
        self.q=a['rate']+a['premium']
        self.var=a['volatility']**2
        self.mu=a['rate']-a['dividend']-self.var/2
        self.pos,self.neg=self.roots(a['rate'])
        self.scale=(self.pos-self.neg)*self.var/2
        self.width=a['volatility']*mp.sqrt(a['maturity'])
        self.coupon=a['annual_coupon']/a['maturity']
        self.face=a['aggregate_face']/a['maturity']
        self.amortized=self.coupon/self.q
        self.terminal=(self.face-self.amortized)*mp.exp(-self.q*a['maturity'])
        self.overhead=(1-a['tax'])*a['annual_coupon']+self.face
        self.fixed=self.amortized+self.terminal-self.overhead
        f=sum(self.j(self.pos-power,center,self.width) for power,center in self.terms(mp.mpf(0)))
        g=sum(self.j(self.pos-power,center,self.width) for power,center in self.terms(self.q))
        self.boundary=(-self.fixed/self.pos+self.terminal*f+self.amortized*g)/(a['dividend']/(self.pos-1)+a['recovery']/a['maturity']*g)
        self.recovery=a['recovery']*self.boundary/a['maturity']

    @staticmethod
    def normal(x):
        return mp.erfc(-x/mp.sqrt(2))/2

    def j(self,k,c,h):
        if abs(k)<mp.mpf('1e-70'):
            return c*self.normal(c/h)+h*mp.exp(-c*c/(2*h*h))/mp.sqrt(2*mp.pi)
        return (self.normal(c/h)-mp.exp(-k*c+(k*h)**2/2)*self.normal(c/h-k*h))/k

    def roots(self,q):
        root=mp.sqrt(self.mu*self.mu+2*self.var*q)
        return (root-self.mu)/self.var,(-root-self.mu)/self.var

    def terms(self,q):
        d=mp.sqrt(self.mu*self.mu+2*self.var*q)
        pos,neg=self.roots(q)
        return [(pos,-d*self.p['maturity']),(neg,d*self.p['maturity'])]

    def power(self,x,power,derivative):
        fac=mp.exp(power*x)
        up=fac/(self.pos-power)
        lo=-fac*mp.expm1((self.neg-power)*x)/(power-self.neg)
        return self.pos*up+self.neg*lo if derivative else up+lo

    def passage_resolvent(self,x,q,derivative):
        up=mp.mpf(0);lo=mp.mpf(0)
        for power,c in self.terms(q):
            factor=mp.exp(power*x)
            up+=factor*self.j(self.pos-power,c-x,self.width)
            lo+=mp.exp(self.neg*x)*self.j(self.neg-power,c,self.width)
            lo-=factor*self.j(self.neg-power,c-x,self.width)
        return self.pos*up+self.neg*lo if derivative else up+lo

    def equity(self,x,derivative=False):
        x=mp.mpf(str(x))
        return (self.p['dividend']*self.boundary*self.power(x,mp.mpf(1),derivative)
                +self.fixed*self.power(x,mp.mpf(0),derivative)
                -self.terminal*self.passage_resolvent(x,mp.mpf(0),derivative)
                +(self.recovery-self.amortized)*self.passage_resolvent(x,self.q,derivative))/self.scale


def compare():
    source_paths={
        'he_xiong_reference':ROOT/'history/upstream_951e/qualification/hcsn_reset_identification_20261204/hx_reset_bridge/native_source/theory/he_xiong_reference.py',
        'native_contract':ROOT/'history/hcsn_boundary_mechanism_20261208/runtime/lineage/native_contract.py',
    }
    rows=[];cuts=[]
    for label,path in source_paths.items():
        original=path.read_text()
        repaired=patched_text(original)
        target=ROOT/(label+'_stabilized.py')
        target.write_text(repaired)
        patch=''.join(difflib.unified_diff(original.splitlines(True),repaired.splitlines(True),
                                          fromfile='a/'+label+'.py',tofile='b/'+label+'.py'))
        (ROOT/(label+'_stabilization.patch')).write_text(patch)
        old=load(label+'_old',path)
        fixed=load(label+'_fixed',target)
        for maturity,liquidity in ((.02,0.),(.02,.2),(.2,.01),(1.,.01),(2.,.02),(10.,0.),(10.,.2)):
            p=old.Parameters(maturity=maturity,premium=liquidity)
            op=old.RolloverCell(p)
            fp=fixed.RolloverCell(fixed.Parameters(**vars(p)))
            hp=MPCell(p)
            for x in (1e-14,1e-12,1e-10,1e-8,1e-6,1e-4,1e-3,1e-2):
                for derivative in (False,True):
                    ref=hp.equity(x,derivative)
                    ov=op.equity_gradient(x) if derivative else op.equity(x)
                    fv=fp.equity_gradient(x) if derivative else fp.equity(x)
                    absolute=abs(mp.mpf(fv)-ref)
                    relative=absolute/abs(ref)
                    rows.append(dict(source=label,maturity=maturity,premium=liquidity,x=x,
                                     derivative=derivative,reference_80digit=mp.nstr(ref,75),
                                     old=ov,stabilized=fv,
                                     old_relative_error=float(abs(mp.mpf(ov)-ref)/abs(ref)),
                                     stabilized_relative_error=float(relative),
                                     stabilized_absolute_error=float(absolute)))
            cutoff=min(.02,.1*op.width,.1/(op.pos-op.neg))
            for derivative in (False,True):
                local=fp._equity_near_boundary(cutoff,derivative)
                general=op._equity_resolvent(cutoff,derivative)
                ref=hp.equity(cutoff,derivative)
                cuts.append(dict(source=label,maturity=maturity,premium=liquidity,
                                 cutoff=cutoff,derivative=derivative,
                                 absolute_jump=abs(local-general),
                                 normalized_jump=abs(local-general)/(1+abs(float(ref))),
                                 local_relative_error=float(abs(mp.mpf(local)-ref)/abs(ref))))
    results=dict(precision_digits=80,scope='two exact historical scalar implementations; seven maturity/liquidity pairs; eight margins; equity and x derivative',
                 method='original closed resolvent at 80 digits versus local eight-point Volterra quadrature at float64',
                 rows=rows,cutoff_checks=cuts,
                 max_old_relative_error=max(v['old_relative_error'] for v in rows),
                 max_stabilized_relative_error=max(v['stabilized_relative_error'] for v in rows),
                 max_cutoff_normalized_jump=max(v['normalized_jump'] for v in cuts),
                 nonpositive_reference_rows=sum(mp.mpf(v['reference_80digit'])<=0 for v in rows))
    independent=load('independent_hx_reference',ROOT/'hx_exact_reference.py')
    baseline=independent.Parameters()
    mapping={'r':'rate','delta':'dividend','sigma':'volatility','coupon':'annual_coupon',
             'principal':'aggregate_face','maturity':'maturity','recovery':'recovery',
             'tax':'tax','liquidity':'premium'}
    original_params=old.Parameters(**{mapping[k]:v for k,v in vars(baseline).items()})
    value,analytic_gradient=independent.boundary_with_gradient(baseline)
    gradient_rows=[]
    for key,legacy_key in mapping.items():
        ref=mp.diff(lambda v:MPCell(replace(original_params,**{legacy_key:v})).boundary,
                    mp.mpf(str(getattr(baseline,key))))
        derivative=analytic_gradient[key]
        err=abs(mp.mpf(derivative)-ref)/(1+abs(ref))
        gradient_rows.append(dict(parameter=key,analytic_float64=derivative,
                                  reference_80digit=mp.nstr(ref,75),
                                  normalized_abs_error=float(err)))
    results['boundary_parameter_gradient_checks']=gradient_rows
    results['max_boundary_gradient_normalized_error']=max(v['normalized_abs_error'] for v in gradient_rows)
    (ROOT/'hx_stabilization_high_precision.json').write_text(json.dumps(results,indent=2)+'\n')
    assert results['max_stabilized_relative_error']<5e-10
    assert results['max_cutoff_normalized_jump']<1e-10
    assert results['max_boundary_gradient_normalized_error']<1e-10
    assert all((v['stabilized']>0)==(mp.mpf(v['reference_80digit'])>0) for v in rows)
    print(json.dumps({k:v for k,v in results.items() if k not in ('rows','cutoff_checks','boundary_parameter_gradient_checks')},indent=2))


if __name__=='__main__':
    compare()
