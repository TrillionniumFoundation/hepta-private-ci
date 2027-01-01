"""Independent high-precision geometry and inversion qualification."""
import os
for n in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[n]='1'
import argparse,hashlib,json,math,time
from pathlib import Path
import mpmath as mp
import numpy as np
from geometry import MarginRiskGeometry,FixedUpperModel
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(output):
    if output.exists() or output.with_suffix('.npz').exists():raise FileExistsError(output)
    started=time.perf_counter();g=MarginRiskGeometry();m=g.model;mp.mp.dps=90
    mu,D,r,tau,H,R=map(mp.mpf,(m.mu,m.diffusion,m.discount,m.delay,m.upper,m.reset))
    disc=mp.sqrt(mu*mu+4*D*r);rp=(-mu+disc)/(2*D);rn=(-mu-disc)/(2*D)
    delta=mp.exp(-r*tau);eta=-mp.expm1(-r*tau)
    def independent(margin,b):
        L=H-b;q=mp.exp((rn-rp)*L)
        def hitting(y):return (rp*mp.exp(rn*y)-rn*q*mp.exp(rp*y))/(rp-rn*q)
        y=min(max(margin,mp.mpf(0)),L);h=hitting(y);hr=hitting(R-b)
        return eta*h*(2-h)/(eta+delta*(1-hr)**2)
    records=[];perturbations=[];fdrows=[];observations=[]
    for cost in (.05,.08,.2,.6,.8):
      b=m.solve_cost(cost).boundary;L=m.upper-b
      for margin in (-.3,0.,1e-6,.03,.4,L-.01,L,L+.2):
        e=g.at_margin(margin,b);d=g.decode(margin,e.risk)
        mb,mm=mp.mpf(b),mp.mpf(margin)
        exact=float(independent(mm,mb))
        pm=float(mp.diff(lambda z:independent(z,mb),mm))
        jb=float(mp.diff(lambda z:independent(mm,z),mb))
        forward=np.array([[1.,-1.],[e.risk_margin_derivative,e.risk_boundary_at_margin_derivative-e.risk_margin_derivative]])
        inverse=np.array(e.inverse_jacobian)
        row=dict(cost=cost,boundary=b,margin=margin,risk=e.risk,
          independent_risk_error=abs(e.risk-exact),
          independent_pm_error=abs(e.risk_margin_derivative-pm),
          independent_j_error=abs(e.risk_boundary_at_margin_derivative-jb),
          j=e.risk_boundary_at_margin_derivative,
          inverse_identity_error=float(np.max(abs(inverse@forward-np.eye(2)))),
          roundtrip_b_error=abs(d.boundary-b),roundtrip_x_error=abs(d.x-(b+margin)),
          numeric_residual=d.residual,residual_bound_indicator=d.boundary_error_bound)
        records.append(row)
        if cost in (.08,.2,.6) and margin not in (0.,L):
          center=np.array([margin,e.risk]);actual=[]
          for k in range(2):
            h=1e-7*(1+abs(center[k]));a=center.copy();a[k]+=h;c=center.copy();c[k]-=h
            da=g.decode(*a);dc=g.decode(*c)
            actual.append((np.array([da.x,da.boundary])-np.array([dc.x,dc.boundary]))/(2*h))
          actual=np.array(actual).T
          error=float(np.max(abs(actual-inverse)/(1+abs(actual)+abs(inverse))))
          fdrows.append(dict(cost=cost,margin=margin,maximum_scaled=error))
        if cost in (.08,.2,.6):
          b2=b+1e-4;mm2=margin-2e-4;e2=g.at_margin(mm2,b2)
          bound=g.perturbation_bound(abs(mm2-margin),abs(e2.risk-e.risk))
          perturbations.append(dict(b_error=abs(b2-b),x_error=abs(b2+mm2-b-margin),bound=bound))
        x=b+margin;v=.17-.2*cost;u=.8;weight=6.2594850859985565;relaxation=5.
        target=m.solve_cost(.3).boundary;f=m.fields(b);pos=min(max(x,b),m.upper)
        call=f.normalized_call(pos);mdot=u-.1*x-call-weight*e.risk-v-relaxation*(target-b)
        fd=m.fields(d.boundary);decoded_call=fd.normalized_call(min(max(d.x,d.boundary),m.upper))
        vhat=u-.1*d.x-decoded_call-weight*e.risk-relaxation*(target-d.boundary)-mdot
        observations.append(dict(cost=cost,margin=margin,recovery_error=abs(vhat-v)))
    grid=[]
    for b in np.linspace(g.lower,g.upper,17):
      L=m.upper-b
      for margin in [-.5,*np.linspace(0,L,31),L+.5]:
        e=g.at_margin(float(margin),float(b))
        grid.append([b,margin,e.risk,e.risk_margin_derivative,e.risk_boundary_at_margin_derivative])
    grid=np.array(grid)
    rejected=[]
    for name,call in [
      ('nan_margin',lambda:g.decode(float('nan'),.2)),
      ('infinite_risk',lambda:g.decode(.2,float('inf'))),
      ('outside_image',lambda:g.decode(.2,2.)),
      ('boundary_outside_box',lambda:g.encode(0.,g.lower-.1)),
      ('nonpositive_cost_box',lambda:MarginRiskGeometry(cost_lower=0.))]:
        try:call();rejected.append(dict(case=name,rejected=False))
        except (ValueError,ArithmeticError) as error:rejected.append(dict(case=name,rejected=True,error=type(error).__name__))
    maxima={k:max(v[k] for v in records) for k in (
      'independent_risk_error','independent_pm_error','independent_j_error',
      'inverse_identity_error','roundtrip_b_error','roundtrip_x_error')}
    maxima['inverse_fd_scaled']=max(v['maximum_scaled'] for v in fdrows)
    maxima['recovery_reconstruction']=max(v['recovery_error'] for v in observations)
    checks=dict(independent_risk=maxima['independent_risk_error']<2e-12,
      independent_partials=max(maxima['independent_pm_error'],maxima['independent_j_error'])<2e-11,
      inverse_jacobian_identity=maxima['inverse_identity_error']<2e-12,
      state_roundtrip=max(maxima['roundtrip_b_error'],maxima['roundtrip_x_error'])<2e-11,
      inverse_fd=maxima['inverse_fd_scaled']<2e-6,
      global_lower_bound_sampled=bool(grid[:,4].min()>=g.lower_jacobian*(1-1e-12)),
      spatial_bound_sampled=bool(abs(grid[:,3]).max()<=g.spatial_slope_bound*(1+1e-12)),
      perturbation_bounds=all(v['b_error']<=v['bound']['boundary']+2e-12 and
        v['x_error']<=v['bound']['x']+2e-12 for v in perturbations),
      known_controls_recovery=maxima['recovery_reconstruction']<2e-10,
      invalid_inputs=all(v['rejected'] for v in rejected))
    tensor=output.with_suffix('.npz');np.savez_compressed(tensor,grid=grid)
    record=dict(schema='hepta.hcsn.margin-risk.geometry.qualification.v1',
      status='passed' if all(checks.values()) else 'failed',checks=checks,configuration=g.configuration(),
      maxima=maxima,roundtrip_cases=records,inverse_fd=fdrows,perturbations=perturbations,
      recovery_cases=observations,rejections=rejected,grid_minimum_j=float(grid[:,4].min()),
      sources_sha256={'fixed_upper_cost_20261222/fixed_upper.py':sha(HERE.parent/'fixed_upper_cost_20261222/fixed_upper.py'),
        'fixed_upper_geometry_20261222/geometry.py':sha(HERE/'geometry.py'),
        'fixed_upper_geometry_20261222/qualify.py':sha(Path(__file__))},
      tensor_artifact=dict(filename=tensor.name,sha256=sha(tensor),shape=list(grid.shape),dtype=str(grid.dtype)),
      work=dict(high_precision_digits=90,roundtrip_cases=len(records),inverse_fd_coordinate_pairs=2*len(fdrows),
        sampled_grid_points=len(grid),parameter_updates=0,real_data_rows=0),
      wall_seconds=time.perf_counter()-started,
      interpretation=['global injectivity is a real-arithmetic theorem on a declared boundary box',
        'binary64 encode/decode residuals and grid checks are numerical diagnostics, not outward error enclosures',
        'recovery reconstruction requires known held drive, target cost and relaxation as well as a noiseless margin derivative',
        'no temporal learning, finite-bandwidth losslessness or improved task performance is inferred'])
    output.write_text(json.dumps(record,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(status=record['status'],checks=checks,maxima=maxima,
      lower_jacobian=g.lower_jacobian,grid_minimum_j=record['grid_minimum_j'])))
    return 0 if all(checks.values()) else 1
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();raise SystemExit(run(a.output))
