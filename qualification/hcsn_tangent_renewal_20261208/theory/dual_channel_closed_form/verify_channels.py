"""Independent BVP, free-boundary, derivative and arithmetic checks.

The value BVP uses the actual nonlocal reset condition, not lower Neumann
data copied from the analytic derivation. No training or Monte Carlo.
"""
import argparse
from dataclasses import replace
import hashlib
import json
import math
from pathlib import Path
import platform
import sys

sys.dont_write_bytecode=True

import mpmath as mp
import numpy as np
import scipy
from scipy.integrate import solve_bvp
from scipy.optimize import brentq

from analytic_channels import (Parameters,compile_boundary,evaluate,evaluate_ale,
    mass_readout,mass_readout_jvp,solve_boundary_for_cost)


def independent_value_bvp(b,cost,p,tol=2e-11):
    left=p.a-b;right=p.L-p.a;s=math.exp(-p.r*p.d)
    def ode(t,Y):
        yl=b+left*t;yr=p.a+right*t
        return np.array([left*Y[1],left*(p.r*Y[0]-(yl-p.c))/p.D,
                         right*Y[3],right*(p.r*Y[2]-(yr-p.c))/p.D])
    def bc(ya,yb):
        return np.array([ya[0]+cost-s*ya[2],yb[3],yb[0]-ya[2],yb[1]-ya[3]])
    mesh=np.linspace(0,1,101)
    sol=solve_bvp(ode,bc,mesh,np.zeros((4,len(mesh))),tol=tol,max_nodes=12000)
    if not sol.success:raise RuntimeError('Reset-value BVP failed: '+sol.message)
    def at(y,derivative=False):
        y=np.asarray(y);flat=y.ravel();values=np.empty_like(flat,dtype=float)
        lo=flat<=p.a;offset=1 if derivative else 0
        values[lo]=sol.sol((flat[lo]-b)/left)[offset]
        values[~lo]=sol.sol((flat[~lo]-p.a)/right)[2+offset]
        return values.reshape(y.shape)
    return {'at':at,'slope_at_boundary':float(sol.y[1,0]),
            'max_bc_residual':float(np.max(np.abs(bc(sol.y[:,0],sol.y[:,-1])))),
            'max_rms_ode_residual':float(np.max(sol.rms_residuals)),
            'nodes':len(sol.x)}


def independent_hit_bvp(b,p):
    def ode(y,H):return np.array([H[1],p.r/p.D*H[0]])
    def bc(left,right):return np.array([left[0]-1.,right[1]])
    mesh=np.linspace(b,p.L,121)
    sol=solve_bvp(ode,bc,mesh,np.vstack([np.ones(len(mesh)),np.zeros(len(mesh))]),
                  tol=2e-11,max_nodes=12000)
    if not sol.success:raise RuntimeError('First-hit BVP failed: '+sol.message)
    return sol


def independent_free_boundary(cost,bracket,p):
    root=brentq(lambda b:independent_value_bvp(b,cost,p)['slope_at_boundary'],
                 *bracket,xtol=2e-12,rtol=1e-12)
    return root,independent_value_bvp(root,cost,p)


def bvp_and_qvi_checks(p):
    rows=[]
    for b in [-1.,0.,.5]:
        cost=float(compile_boundary(b,p)['K']);assert cost>0
        y=np.linspace(b,p.L,151);op=evaluate(b,y,p)
        oracle=independent_value_bvp(b,cost,p);hit=independent_hit_bvp(b,p)
        value_error=float(np.max(np.abs(oracle['at'](y)-op['U'])))
        h_oracle=hit.sol(y)[0];ha_oracle=float(hit.sol(p.a)[0])
        n_oracle=h_oracle/(1-math.exp(-p.r*p.d)*ha_oracle)
        h_error=float(np.max(np.abs(h_oracle-op['h'])))
        n_error=float(np.max(np.abs(n_oracle-op['N'])))
        actual_root,root_oracle=independent_free_boundary(cost,(b-.2,b+.2),p)
        analytic_root=solve_boundary_for_cost(cost,(b-.2,b+.2),p)
        lower=evaluate(b,b,p);upper=evaluate(b,p.L,p);reset=evaluate(b,p.a,p)
        vm=float(lower['U']+cost-math.exp(-p.r*p.d)*reset['U'])
        pde=p.D*op['dyy']['U']-p.r*op['U']+y-p.c
        stop_y=b-np.array([0.,.1,.5,1.])
        stop_residual=stop_y-p.c-p.r*float(lower['U'])
        intervention=-cost+math.exp(-p.r*p.d)*float(reset['U'])
        advantage=op['U']-intervention
        assert np.min(op['C'])>=0 and np.min(op['dy']['U'])>=0
        assert np.max(stop_residual)<0
        # Re-solve the free boundary with the nonlocal-reset BVP after a cost edit.
        dc=2e-5;site=b+.6*(p.L-b)
        bm,om=independent_free_boundary(cost-dc,(b-.2,b+.2),p)
        bp,oplus=independent_free_boundary(cost+dc,(b-.2,b+.2),p)
        value_cost_fd=float((oplus['at'](site)-om['at'](site))/(2*dc))
        atsite=evaluate(b,site,p)
        envelope=-float(atsite['N'])
        row={'boundary':b,'compiled_cost':cost,'compiled_cost_derivative':float(lower['K_db']),
            'value_bvp_max_error':value_error,'hit_bvp_max_error':h_error,
            'renewal_risk_bvp_max_error':n_error,
            'value_bvp_boundary_slope_not_imposed':oracle['slope_at_boundary'],
            'value_bvp_max_bc_residual':oracle['max_bc_residual'],
            'value_bvp_max_rms_ode_residual':oracle['max_rms_ode_residual'],
            'independent_bvp_free_boundary':actual_root,'independent_boundary_error':abs(actual_root-b),
            'analytic_compiler_inverse':analytic_root,'analytic_inverse_error':abs(analytic_root-b),
            'value_matching_residual':vm,'smooth_fit_residual':float(lower['dy']['U']),
            'upper_reflection_residual':float(upper['dy']['U']),
            'max_continuation_pde_residual':float(np.max(np.abs(pde))),
            'minimum_intervention_advantage':float(np.min(advantage)),
            'maximum_stopping_generator_residual':float(np.max(stop_residual)),
            'N_reset_matching_residual':float(lower['N']-1-math.exp(-p.r*p.d)*reset['N']),
            'envelope_identity':{'site':site,'cost_increment':dc,
                'boundary_at_smaller_cost':bm,'boundary_at_larger_cost':bp,
                'independently_resolved_value_cost_fd':value_cost_fd,
                'minus_renewal_risk':envelope,'absolute_error':abs(value_cost_fd-envelope)}}
        assert max(value_error,h_error,n_error)<2e-9
        assert abs(actual_root-b)<2e-8 and abs(vm)<2e-12
        assert abs(value_cost_fd-envelope)<2e-6
        rows.append(row)
    return rows


def gradient_checks(p):
    channels=['U','C','h','N'];rows=[];eps=2e-6
    for b in [-1.,0.,.5]:
        x=np.array([.07,.23,.51,.86]);y=b+(p.L-b)*x
        op=evaluate(b,y,p);ale=evaluate_ale(b,x,p)
        bm=evaluate(b-eps,y,p);bp=evaluate(b+eps,y,p)
        ym=evaluate(b,y-eps,p);yp=evaluate(b,y+eps,p)
        am=evaluate_ale(b-eps,x,p);ap=evaluate_ale(b+eps,x,p)
        for name in channels:
            fb=(bp[name]-bm[name])/(2*eps);fy=(yp[name]-ym[name])/(2*eps)
            fa=(ap[name]-am[name])/(2*eps)
            rows.append({'boundary':b,'channel':name,
                'fixed_physical_b_max_error':float(np.max(np.abs(fb-op['db'][name]))),
                'physical_y_max_error':float(np.max(np.abs(fy-op['dy'][name]))),
                'moving_ALE_b_max_error':float(np.max(np.abs(fa-ale['db_ale'][name])))})
    assert max(v for row in rows for key,v in row.items() if key.endswith('_max_error'))<2e-8
    rng=np.random.default_rng(20261208);shape=(2,3,31)
    b=np.array([[-1.,0.,.5],[-.8,.2,.6]])
    x=(np.arange(shape[-1])+.5)/shape[-1]
    mass=rng.uniform(.2,1.,shape);mass*=rng.uniform(.2,.8,shape[:-1])[...,None]/mass.sum(axis=-1,keepdims=True)
    dm=rng.normal(0,.01,shape);db=rng.normal(0,.2,shape[:-1]);dx=rng.normal(0,.02,shape)
    jvp=mass_readout_jvp(b,x,mass,db,dm,p,channels=channels,delta_x=dx)
    plus=mass_readout(b+eps*db,x+eps*dx,mass+eps*dm,p,channels=channels)
    minus=mass_readout(b-eps*db,x-eps*dx,mass-eps*dm,p,channels=channels)
    fd=(plus-minus)/(2*eps);error=float(np.max(np.abs(jvp-fd)))
    site=evaluate_ale(b[...,None],x,p)
    values=np.stack([site[name] for name in channels],axis=-1)
    fixed_db=np.stack([site['db'][name] for name in channels],axis=-1)
    site_dx=np.stack([site['dx'][name] for name in channels],axis=-1)
    incomplete=np.sum(dm[...,None]*values+mass[...,None]*(
        fixed_db*db[...,None,None]+site_dx*dx[...,None]),axis=-2)
    missing_ALE_error=float(np.max(np.abs(incomplete-fd)))
    assert error<2e-8 and missing_ALE_error>1e-4
    return {'point_derivatives':rows,'mass_readout':{'shape':list(shape),'channels':channels,
        'jvp_fd_max_error':error,'error_when_ALE_site_motion_is_omitted':missing_ALE_error,
        'active_mass_totals':mass.sum(axis=-1).tolist(),
        'readout':mass_readout(b,x,mass,p,channels=channels).tolist(),
        'scope':'Unnormalized active cell masses; all mass, boundary and optional reference-site tangents included.'}}


def high_precision_arithmetic():
    rows=[]
    with mp.workdps(90):
        for span in [1e-6,1e-3,.5,1.,10.,100.,1000.]:
            p=Parameters(r=(span/2)**2);b=-1.
            for x in [0.,1e-8,.01,.4,.5,.93,1.]:
                y=(1-x)*b+x*p.L;got=evaluate(b,y,p)
                D=mp.mpf(str(p.D));r=mp.mpf(str(p.r));c=mp.mpf(str(p.c))
                L=mp.mpf(str(p.L));a=mp.mpf(str(p.a));d=mp.mpf(str(p.d))
                bb=mp.mpf(str(b));yy=mp.mpf(str(y));k=mp.sqrt(r/D)
                Z=L-bb;z=L-yy;t=mp.tanh(k*Z/2)
                U=lambda v:(v-c)/r+mp.sinh(k*(L-v-Z/2))/(r*k*mp.cosh(k*Z/2))
                h=lambda v:mp.cosh(k*(L-v))/mp.cosh(k*Z)
                den=1-mp.exp(-r*d)*h(a)
                refs={'U':U(yy),'C':U(yy)-U(bb),'h':h(yy),
                      'N':h(yy)/den,'K':mp.exp(-r*d)*U(a)-U(bb)}
                errors={key:float(abs(mp.mpf(float(got[key]))-value)/max(1,abs(value)))
                        for key,value in refs.items()}
                rows.append({'dimensionless_span':span,'reference_x':x,
                    'normalized_absolute_errors':errors})
    maximum=max(v for row in rows for v in row['normalized_absolute_errors'].values())
    assert maximum<2e-12
    return {'precision_decimal_digits':90,'normalization':'abs(error)/max(1,abs(reference))',
        'maximum_normalized_absolute_error':maximum,'cases':rows,
        'scope':'Finite test grid of spans 1e-6 to 1000; not a formal uniform floating-point error proof.'}


def run(output):
    p=Parameters();base=Path(__file__).resolve().parent
    report={'scope':'Exact stationary frozen-boundary value/risk family with its compiled K(b), and active-mass ALE readouts. Fixed D,r,c,L,a,d. No nonstationary future-value claim.',
        'parameters':p.__dict__,'bvp_compiler_qvi':bvp_and_qvi_checks(p),
        'gradients':gradient_checks(p),'arithmetic':high_precision_arithmetic(),
        'environment':{'python':platform.python_version(),'numpy':np.__version__,
            'scipy':scipy.__version__,'mpmath':mp.__version__},
        'source_hashes':{name:hashlib.sha256((base/name).read_bytes()).hexdigest()
            for name in ['analytic_channels.py','verify_channels.py']}}
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'output':str(output),'compiled_costs':[row['compiled_cost'] for row in report['bvp_compiler_qvi']],
        'maximum_value_BVP_error':max(row['value_bvp_max_error'] for row in report['bvp_compiler_qvi']),
        'maximum_independent_boundary_error':max(row['independent_boundary_error'] for row in report['bvp_compiler_qvi']),
        'maximum_envelope_error':max(row['envelope_identity']['absolute_error'] for row in report['bvp_compiler_qvi']),
        'mass_readout_JVP_error':report['gradients']['mass_readout']['jvp_fd_max_error'],
        'arithmetic_maximum_normalized_error':report['arithmetic']['maximum_normalized_absolute_error']},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=Path(__file__).with_name('RESULTS.json'))
    run(parser.parse_args().output)
