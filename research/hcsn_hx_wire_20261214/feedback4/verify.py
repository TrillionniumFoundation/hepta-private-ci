"""Recompute the interval bounds, primary solution, independent checks and BP tests."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'
from dataclasses import asdict
import json
import platform
import numpy as np
import scipy
import mpmath
from scipy.interpolate import CubicSpline
from loss import Solver,mix
from independent import first_hit,Maturity
from bounds import check
from layer import Layer


def maxabs(x):
    return float(np.max(np.abs(x)))


def row(s,gain):
    o = s.solve(gain)
    c = s.c
    slopes = {k:o[k][0] for k in ('Ex','E2x','Lx','L2x')}
    keep = (s.x>0)&(s.x<=3.2)
    assert max(map(abs,slopes.values()))<1.e-10
    assert min(o['L'][keep])>0 and min(o['L2'][keep])>0
    assert max(o['Lx'][keep])<0 and max(o['L2x'][keep])<0
    assert min(o['Ex'][keep])>0 and min(o['E2x'][keep])>0
    assert c.Q*c.m*o['beta']>max(o['C']+gain*o['f']) and c.Q*c.m*o['beta']>o['C2']
    i = round(.32/s.dx)
    values = [{**{k:v[i] for k,v in mix(o,y).items()},'y':y} for y in [-1.,0.,1.]]
    return dict(gain=gain,B=o['B'],Bg=o['Bg'],C_plus=o['C'],C_minus=o['C2'],
                P_minus=c.m*o['p2'],beta=o['beta'],iterations=o['iterations'],
                average=o['avg'],current_feedback=o['f'][0],slope=slopes,
                contact_loss=[o['L'][0],o['L2'][0]],x032=values,
                max_normalized_loss_difference=maxabs(o['L']/o['L'][0]-o['L2']/o['L2'][0]),
                max_normalized_equity_difference=maxabs(o['E']/(o['B']+o['E'])-o['E2']/(o['B']+o['E2'])))


def finite_difference(s,o):
    h = 2.e-5
    gains = [s.solve(o['gain']+dh) for dh in [h,-h]]
    x = np.array([.02,.06,.32,.55,.8,1.,1.6,2.])
    j = np.rint(x/s.dx).astype(int)
    errors = {'B':abs((gains[0]['B']-gains[1]['B'])/(2*h)-o['Bg'])}
    for y in [-1.,-.4,0.,.4,1.]:
        ell = x+np.log(o['B']*np.cosh(y))
        ref = mix(o,y)
        def read(solution,dv=0.,dy=0.):
            levels = mix(solution,y+dy)
            v = ell+dv-np.log(solution['B']*np.cosh(y+dy))
            return {k:CubicSpline(s.x,levels[k])(v) for k in ('A','P')}
        for symbol,u,v in [('x',read(o,h),read(o,-h)),('y',read(o,dy=h),read(o,dy=-h)),
                           ('g',read(gains[0]),read(gains[1]))]:
            for k in ['A','P']:
                key = k+symbol
                errors[key] = max(errors.get(key,0.),maxabs((u[k]-v[k])/(2*h)-ref[key][j]))
    assert max(errors.values())<1.e-7
    return dict(step=h,n_states=5*len(j),max_errors=errors)


def compiled(s):
    layer = Layer(s)
    values,jac = [],[]
    records = []
    for g in [.011,.033,.058,.085,.114]:
        o = s.solve(g)
        j = np.arange(1,round(3.2/s.dx)-2,3)
        for y in [-1.,-.5,0.,.5,1.]:
            ell = s.x[j]+np.log(o['B']*np.cosh(y))
            a,J = layer(ell,y,g)
            ref = mix(o,y)
            for i,k in enumerate(['A','P']):
                values.append(maxabs(a[:,i]-ref[k][j]))
                for col,name in enumerate(['x','y','g']):
                    jac.append(maxabs(J[:,i,col]-ref[k+name][j]))
    for y in [-1.,0.,1.]:
        gain = np.linspace(0.,.12,101)
        ell = np.log(layer.boundary(gain))+np.logaddexp(y,-y)-np.log(2.)
        a,J = layer(ell,y,gain)
        assert maxabs(a[:,:2]-[0.,1.])==0 and maxabs(J[:,:2])==0
    rng = np.random.default_rng(1207)
    args = np.stack([rng.uniform(.3,1.8,256),rng.uniform(-1.2,1.2,256),
                     rng.uniform(.001,.119,256)])
    y,J = layer(*args)
    h = 2.e-6
    adj = rng.normal(size=y.shape)
    vjp = np.einsum('bi,bij->jb',adj,J)
    for k in range(3):
        eps = np.zeros_like(args)
        eps[k] = h
        num = np.sum(adj*(layer(*(args+eps))[0]-layer(*(args-eps))[0]),axis=1)/(2*h)
        records.append(maxabs(num-vjp[k]))
    assert max(values)<1.e-6 and max(jac)<1.e-4 and max(records)<1.e-7
    return dict(knots=[len(layer.g),len(layer.x)],off_grid_states=25*len(j),
                max_value_error=max(values),max_jac_error=max(jac),
                contact_states=303,vjp_states=256,max_vjp_errors=records)


def by_maturity(s,o):
    data = []
    for h in [.04,.02,.01,.005]:
        solver = Maturity(dx=h,dt=h)
        a = solver.solve(o['gain'])
        ids = solver.x<=2.
        j = np.rint(solver.x[ids]/s.dx).astype(int)
        errors = {k:abs(a[k]-o[k]) for k in ('B','C','C2')}
        errors['P_minus'] = s.c.m*abs(a['p2']-o['p2'])
        errors.update({k:maxabs(a[k][ids]-o[k][j]) for k in ('L','L2','E','E2','d','d2')})
        data.append(dict(dx_dt=h,iterations=a['iterations'],B=a['B'],max_errors=errors))
    assert errors['B']<3.e-6 and max(errors['L'],errors['L2'])<7.e-8
    assert all(data[-2]['max_errors'][k]>3.*e for k,e in errors.items())
    return data


def main():
    s = Solver()
    o = s.solve(.1)
    frozen = s.solve(.1,local=True)
    assert frozen['Lx'][0]>.002
    direct = first_hit(s,o)
    assert max(direct[k]['max_Lx_error'] for k in ('plus','minus'))<2.e-9
    refinement = []
    for dx,L in [(.02,10.),(.01,10.),(.005,10.),(.005,12.),(.0025,10.)]:
        op = Solver(dx,L)
        z = op.solve(.1)
        refinement.append(dict(dx=dx,L=L,B=z['B'],C=z['C'],Bg=z['Bg'],Lx0=z['Lx'][0],
                               plus_put_at_032=z['L'][round(.32/dx)]/z['L'][0]))
    assert abs(refinement[-1]['B']-o['B'])<1.e-9
    result = dict(versions=dict(python=platform.python_version(),numpy=np.__version__,
                             scipy=scipy.__version__,mpmath=mpmath.__version__),
                  parameters=asdict(s.c),bounds=check(),gamma=.10,
                  sweep=[row(s,g) for g in (0.,.06,.10,.12)],
                  main=dict(U=s.U,W=s.W,z=s.k.z,t=s.k.t,Zeta=s.denom),
                  local_approximation=dict(B=frozen['B'],C=frozen['C'],Lx0=frozen['Lx'][0],
                         normalized_slope=frozen['Lx'][0]/frozen['L'][0]),
                  refinement=refinement,first_hit=direct,full_resolve=finite_difference(s,o),
                  compiled=compiled(s),maturity=by_maturity(s,o))
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__':
    main()
