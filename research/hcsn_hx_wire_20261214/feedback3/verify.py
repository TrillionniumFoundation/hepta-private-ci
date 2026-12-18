"""Deterministic verification of the moving-boundary model, run on one CPU thread."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'

import platform
from dataclasses import asdict
import json
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import brentq
import scipy
import mpmath
from bounds import check
from continuous import Model,Solver,Operator
from independent import Nonuniform,physical_residual,Bridge
from network import Table,pathwise


def err(a,b):
    return float(np.max(np.abs(a-b)))


def summary(s,o):
    c = s.c
    d = s.op.at_horizon(c.m,o['B'],c.p,o['C'])
    d2 = s.op.at_horizon(c.m,o['B'],o['p2'],np.full_like(s.x,c.C_minus))
    area = s.x<=2.
    f0 = [c.delta(0.)*o['B']+o[k][0] for k in ['g','g2']]
    assert max(f0)<0 and min(o['Ex'][1:])>0 and min(o['E2x'][1:])>0
    assert abs(o['Ex'][0])+abs(o['E2x'][0])<1.e-11
    assert err(d,o['d'])<1.e-9 and err(d2,o['d2'])<1.e-9
    assert min(np.diff(o['d'][area]))>0
    out = {key:o[key] for key in ('gain','B','Bg','JB','Jg','steps')}
    return dict(**out,P_minus=c.m*o['p2'],P_minus_gain=c.m*o['p2g'],
                f_contact=f0,slope=[o['Ex'][0],o['E2x'][0]],
                max_repricing_error=max(err(d,o['d']),err(d2,o['d2'])))


def shape(s,o):
    op = Operator(s,o)
    y = np.array([-1.,0.,1.])
    v = np.log(o['B']*np.cosh(y))+.32
    u = op(v,y)
    assert abs(u['P'][0]-u['P'][2])<1.e-14 and abs(u['A'][0]-u['A'][2])>.04
    assert u['log_boundary_y'][1]==0 and abs(u['A_y'][1])>.02
    return dict(y=y.tolist(),V=np.exp(v).tolist(),
                channels={k:np.asarray(z).tolist() for k,z in u.items()},
                same_boundary_minimax_error=.5*abs(u['A'][0]-u['A'][2]))


def gain_fold(s):
    low = s.solve(0.)
    gain = brentq(lambda g:s.contact(low['B'],g),.01,.2)
    other = s.solve(gain)
    v = np.log(low['B'])+.32
    a = [float(Operator(s,p)(v,0.)['A']) for p in [low,other]]
    assert low['Bg']>0 and other['Bg']<0 and abs(a[1]-a[0])>.002
    return dict(dx=s.dx,B0=low['B'],Bg0=low['Bg'],gain=gain,B=other['B'],Bg=other['Bg'],A=a)


def channels_test(s,o):
    x = np.array([.025,.08,.185,.32,.55,.92,1.3])[:,None]
    y = np.array([-1.,-.5,0.,.5,1.])[None,:]
    ell = np.log(o['B']*np.cosh(y))+x
    op = Operator(s,o)
    h = 2.e-5
    z = op(ell,y)
    g = o['gain']
    steps = dict(logV=(op(ell+h,y),op(ell-h,y)),y=(op(ell,y+h),op(ell,y-h)),
                 gain=(Operator(s,s.solve(g+h))(ell,y),Operator(s,s.solve(g-h))(ell,y)))
    errors = {}
    for mode,(plus,minus) in steps.items():
        for k in ('A','P','log_boundary'):
            diff = (plus[k]-minus[k])/(2*h)
            errors[k+'_'+mode] = err(diff,z.get(k+'_'+mode,0.))
    assert max(errors.values())<2.e-8
    return dict(points=ell.size,step=h,max_errors=errors)


def channels_table(t,s):
    rows = []
    for g in [.037,.167,.329,.452,.577]:
        o = s.solve(g)
        y = np.linspace(-1.,1.,9)[None,:]
        v = s.x[1:round(2./s.dx):3,None]+np.log(o['B']*np.cosh(y))
        u = Operator(s,o)(v,y)
        b = t(v,y,g)
        e = {k:err(u[k],b[k]) for k in ('A','P','A_logV','P_logV','A_y','P_y','A_gain','P_gain',
                                       'log_boundary','log_boundary_gain')}
        rows.append(dict(gain=g,points=v.size,max_errors=e))
    assert max(max(z['max_errors'].values()) for z in rows)<1.e-4
    net = pathwise(t)
    assert net['max_error']<1.e-8 and net['detached_max_error']>1.e-4
    return dict(knots=[len(t.g),len(t.x)],off_grid=rows,pathwise=net)


def other_solver(s,o):
    test = s.x<=1.6
    rows = []
    for n in [160,320,640]:
        fd = Nonuniform(n=n,nt=round(n/3.2))
        sol = fd.solve(o['gain'])
        e = {k:err(CubicSpline(fd.x,sol[k])(s.x[test]),o[k][test]) for k in ('d','d2','E','E2')}
        e['B'],e['P_minus'] = abs(sol['B']-o['B']),s.c.m*abs(sol['p2']-o['p2'])
        rows.append(dict(n=n,nt=fd.nt,B=sol['B'],P_minus=s.c.m*sol['p2'],max_errors=e))
    assert max(e.values())<4.e-5
    assert all(rows[-2]['max_errors'][k]>3*e[k] for k in e)
    return rows


def main():
    pars = Model()
    gain = .4
    refinement = []
    folds = []
    for dx,L in [(.02,8.),(.01,8.),(.005,9.6),(.005,8.)]:
        s = Solver(dx,L,pars)
        o = s.solve(gain)
        refinement.append(dict(dx=dx,L=L,B=o['B'],Bg=o['Bg'],P_minus=pars.m*o['p2'],
                               physical=physical_residual(s,o,h=dx/2)))
        if L==8.:
            folds.append(gain_fold(s))
        if dx==.01:
            table = Table(s)
    assert abs(refinement[-1]['B']-refinement[-2]['B'])<1.e-8
    p = refinement[-1]['physical']
    assert max(p['max_abs_equity'],p['max_abs_bond'])<6.e-6 and p['missing_mixed_term']>.01
    mc = Bridge(seed=20261214).verify(s,o)
    assert max(abs(z['z']) for z in mc['stats'].values())<3.5
    direct = channels_test(s,o)
    compressed = channels_table(table,s)
    matched = channels_table(Table(s,stride=4),s)
    result = dict(versions=dict(python=platform.python_version(),numpy=np.__version__,
                                scipy=scipy.__version__,mpmath=mpmath.__version__),
                  parameters=asdict(pars),intervals=check(),gain=gain,
                  moments=dict(a=s.a,H=s.mH,D=s.mD,W=s.mS),
                  sweep=[summary(s,s.solve(g)) for g in [0.,.2,.4,.6]],
                  shape=shape(s,o),folds=folds,refinement=refinement,direct=direct,
                  compiled=compressed,compiled_same_grid=matched,bridge=mc,independent=other_solver(s,o))
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__':
    main()
