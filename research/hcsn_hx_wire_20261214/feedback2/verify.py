"""Run all deterministic checks. Use python -B verify.py > results.json."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'

import json
import platform
from dataclasses import asdict
import numpy as np
import scipy
import mpmath
from scipy.interpolate import CubicSpline
from equilibrium import Solver
from independent import FiniteDifference
from bounds import check
from compiled import Channels,network_check


def absmax(a):
    return float(np.max(np.abs(a)))


def derivative_test(s,o,gain):
    h = 2.e-5
    plus,minus = s.solve(gain+h),s.solve(gain-h)
    x = np.array([.01,.08,.14,.32,.4,.63,.81,1.,1.6])
    idx = np.rint(x/s.dx).astype(int)
    logV = x+np.log(o['B'])
    err = dict(Bg=abs((plus['B']-minus['B'])/(2*h)-o['Bg']))
    for name in ['A','P']:
        def read(sol,off=0.):
            return CubicSpline(s.x,sol[name])(logV+off-np.log(sol['B']))
        err[name+'_gain_fixed_logV'] = absmax((read(plus)-read(minus))/(2*h)-o[name+'g_at_V'][idx])
        err[name+'_gain_fixed_x'] = absmax((plus[name][idx]-minus[name][idx])/(2*h)-o[name+'g'][idx])
        err[name+'_logV'] = absmax((read(o,h)-read(o,-h))/(2*h)-o[name+'x'][idx])
    for name in ['E','d']:
        err[name+'_gain_fixed_x'] = absmax((plus[name][idx]-minus[name][idx])/(2*h)-o[name+'_total'][idx])
    assert max(err.values())<2.e-8
    return dict(x=x.tolist(),step=h,max_abs_error=err)


def table_test(s):
    table = Channels()
    out = []
    for gain in (.014,.173,.321,.478,.589):
        exact = s.solve(gain)
        ids = np.where(s.x<3.2)[0][1::3]
        u = s.x[ids]+np.log(exact['B'])
        y,J = table(u,gain)
        ref = np.stack([exact['A'][ids],exact['P'][ids]],axis=-1)
        dx = np.stack([exact['Ax'][ids],exact['Px'][ids]],axis=-1)
        dg = np.stack([exact['Ag_at_V'][ids],exact['Pg_at_V'][ids]],axis=-1)
        out.append(dict(gain=gain,n=len(ids),values=absmax(ref-y[:,:2]),
                        d_logV=absmax(dx-J[:,:2,0]),d_gain=absmax(dg-J[:,:2,1]),
                        log_B=absmax(np.log(exact['B']/s.c.B1)-y[:,2]),
                        d_log_B=absmax(exact['Bg']/exact['B']-J[:,2,1])))
    m = np.linspace(0.,.6,201)
    y,J = table(np.log(table.boundary(m)),m)
    assert absmax(y[:,:2]-np.array([0.,1.]))==0 and absmax(J[:,:2])==0
    assert max(z['values'] for z in out)<2.e-6
    assert max(max(z['d_gain'],z['d_logV']) for z in out)<2.e-4
    net = network_check(table)
    assert net['max_abs_error']<1.e-8 and net['loss_after_gradient_step']<net['loss']
    return dict(grid=[len(table.gains),len(table.x)],off_grid=out,
                exact_contact_samples=len(m),network=net)


def independent_test(s,o,gain):
    rows = []
    for h in [.04,.02,.01,.005]:
        fd = FiniteDifference(dx=h,dt=h)
        cn = fd.solve(gain)
        keep = np.where(fd.x<=1.6)[0]
        idx = np.rint(fd.x[keep]/s.dx).astype(int)
        err = {k:absmax(cn[k][keep]-o[k][idx]) for k in ('d','E','F','A','P')}
        err['B'] = abs(cn['B']-o['B'])
        rows.append(dict(dx_dt=h,B=cn['B'],max_abs_error=err))
    for k in err:
        assert rows[-2]['max_abs_error'][k]/rows[-1]['max_abs_error'][k]>3.7
    assert err['B']<6.1e-5 and max(err['A'],err['P'])<2.e-5
    return rows


def model_check(s,gain):
    c = s.c
    o = s.solve(gain)
    valid = s.x<=2.0
    j = round(.32/s.dx)
    quote = o['base']+gain/c.m*s.K(c.psi(o['d']))
    f_contact = (c.delta+c.rate)*o['B']+o['g'][0]
    assert f_contact<0 and absmax(quote-o['d'])<1.e-12
    assert abs(o['Ex'][0])<1.e-11 and o['F'][0]==1.
    assert np.min(np.diff(o['A'][valid]))>0 and np.max(np.diff(o['P'][valid]))<0
    return dict(gain=gain,B=o['B'],dB_dgain=o['Bg'],quote_iterations=o['steps'],
                max_price_residual=absmax(quote-o['d']),f_contact=f_contact,
                dE_dx_contact=o['Ex'][0],F_contact=o['F'][0],B1=c.B1,
                J_B=c.eta*o['I_B'],J_gain=c.eta*o['I_g'],
                x032={k:o[k][j] for k in ('d','C','E','F','A','P','Ax','Px','Ag','Pg','Ag_at_V','Pg_at_V')})


def counterexample(s,o,gain):
    c = s.c
    frozen = s.solve(gain,frozen=True)
    residual = frozen['d']-frozen['base']-gain*s.K(c.psi(frozen['d']))/c.m
    analytical_mass = (1-np.exp(-c.Q*c.m))/(c.Q*c.m)
    actual = np.where(s.x<=3.2)[0]
    frozen_prob = s.F*(2-s.F)
    assert absmax(residual[actual])>.0026 and absmax(frozen_prob-o['P'])>.024
    return dict(frozen_B=frozen['B'],frozen_quote_residual=absmax(residual[actual]),
                frozen_quote_residual_argmax=s.x[actual[np.argmax(abs(residual[actual]))]],
                max_frozen_call_error_at_same_x=absmax((o['A']-frozen['A'])[actual]),
                max_frozen_panic_error_at_same_x=absmax((o['P']-frozen['P'])[actual]),
                max_panic_error_ignoring_switch=absmax((frozen_prob-o['P'])[actual]),
                linear_unbounded_threshold=1/analytical_mass)


def main():
    gain = .4
    s = Solver(.0025,L=12.,nt=240)
    o = s.solve(gain)
    grid = []
    for dx,nt,L in [(.02,80,12.),(.01,120,12.),(.005,180,12.),
                   (.0025,240,12.),(.0025,320,14.),(.00125,360,12.)]:
        t = Solver(dx,L,nt)
        p = t.solve(gain)
        j = round(.32/dx)
        grid.append(dict(dx=dx,L=L,nt=nt,B=p['B'],Bg=p['Bg'],Ax=p['Ax'][j],Px=p['Px'][j]))
    assert abs(grid[3]['B']-grid[-1]['B'])<1.e-9
    assert abs(grid[3]['B']-grid[4]['B'])<1.e-9
    result = dict(versions=dict(python=platform.python_version(),numpy=np.__version__,
                                scipy=scipy.__version__,mpmath=mpmath.__version__),
                  parameters=asdict(s.c),gain=gain,interval_bounds=check(),
                  sweep=[model_check(s,g) for g in (0.,.2,.4,.6)],
                  primary_refinement=grid,full_resolve_derivatives=derivative_test(s,o,gain),
                  counterexamples=counterexample(s,o,gain),compiled=table_test(s),
                  independent=independent_test(s,o,gain))
    print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))


if __name__=='__main__':
    main()
