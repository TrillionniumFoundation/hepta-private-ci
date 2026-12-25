"""Nine predeclared phase regimes; no data fitting or parameter selection."""
import os
for n in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[n]='1'
import argparse, hashlib, json, math, platform, sys, time
from pathlib import Path
import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path.insert(0,str(BASE/'fixed_upper_phase_20261222'))
from phase import PhaseCell
SPEC=dict(epsilons=[.1,.03,.01],excess=[.02,.5,2.],xi=-.2,
 radii=[.0001,.0003,.001,.003,.01,.03,.1,.3,1.,3.],
 rtol=3e-12,atol=1e-13,root_xtol=1e-11,root_iterations=50,
 direct_rtol=5e-13,direct_atol=2e-14,agreement_tolerance=1e-7,
 duty_level=.8,seconds=150,real_data_rows=0,parameter_updates=0)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(output):
    if output.exists() or output.with_suffix('.npz').exists():raise FileExistsError(output)
    start=time.perf_counter();cpu=time.process_time();rows=[];arrays={}
    sources={str(p.relative_to(BASE)):sha(p) for p in (
     BASE/'fixed_upper_cost_20261222/fixed_upper.py',
     BASE/'fixed_upper_phase_20261222/phase.py',Path(__file__))}
    assert sources['fixed_upper_cost_20261222/fixed_upper.py']=='7c8abb00d3866557b075c53c71d35490f0c39e2d1873ba71246d4d9b87749cb3'
    assert sources['fixed_upper_phase_20261222/phase.py']=='7d275ca50c91f4e42291e4e054ec260c218c1afb223a1efe756faf95c3e0dc00'
    counts=dict(poincare_calls=0,canonical_rhs=0,physical_rhs=0,orbit_roots=0)
    for epsilon in SPEC['epsilons']:
      for excess in SPEC['excess']:
        row=dict(epsilon=epsilon,excess=excess,scans=[],cycles=[]);rows.append(row)
        try:
          cell=PhaseCell(epsilon=epsilon);xi=SPEC['xi'];hopf=cell.hopf(xi)
          weight=hopf['critical_risk_weight']+excess;drive=cell.equilibrium_drive(xi,weight)
          jet=cell.jet(xi);fp=-cell.damping-cell.restoring*jet[1,0]-weight*jet[1,1]
          trace=fp-cell.epsilon*cell.gamma;det=cell.epsilon-cell.epsilon*cell.gamma*fp
          unique=cell.damping+1/cell.gamma-weight*hopf['risk_slope_upper_bound']
          row.update(hopf=hopf,risk_weight=weight,drive=drive,trace=float(trace),
            determinant=float(det),uniqueness_margin=float(unique),
            periodic_orbit_existence_hypotheses=bool(trace>0 and det>0 and unique>0))
          cache={}
          def evaluate(radius):
            if time.perf_counter()-start>SPEC['seconds']:raise TimeoutError('fixed science budget')
            radius=float(radius)
            if radius not in cache:
              counts['poincare_calls']+=1
              rec,t,z=cell.poincare(xi,weight,radius,rtol=SPEC['rtol'],atol=SPEC['atol'])
              counts['canonical_rhs']+=rec['function_evaluations'];cache[radius]=(rec,t,z)
            return cache[radius]
          last=None;brackets=[]
          for radius in SPEC['radii']:
            try:
              rec,_,_=evaluate(radius);row['scans'].append(rec)
              if last and last[1]*rec['displacement']<0:brackets.append((last[0],radius))
              last=(radius,rec['displacement'])
            except TimeoutError:raise
            except Exception as error:
              row['scans'].append(dict(radius=radius,error=type(error).__name__,message=str(error)));last=None
          row['brackets']=brackets
          for number,bracket in enumerate(brackets):
            counts['orbit_roots']+=1
            radius=brentq(lambda r:evaluate(r)[0]['displacement'],*bracket,
              xtol=SPEC['root_xtol'],rtol=4*np.finfo(float).eps,maxiter=SPEC['root_iterations'])
            rec,t,z=evaluate(radius);period=rec['period']
            def rhs(_,state):
              c,p,cx,px=cell.channels(float(state[0]));counts['physical_rhs']+=1
              return [drive-cell.damping*state[0]-cell.restoring*c-weight*p-state[1],
                cell.epsilon*(state[0]-cell.gamma*state[1]),
                -cell.damping-cell.restoring*cx-weight*px-cell.epsilon*cell.gamma]
            direct=solve_ivp(rhs,(0,period),[*z[0],0.],t_eval=t,method='DOP853',
              max_step=period/200,rtol=SPEC['direct_rtol'],atol=SPEC['direct_atol'])
            if not direct.success:raise ArithmeticError(direct.message)
            state=direct.y[:2].T;agreement=float(np.max(abs(state-z)/(1+abs(state)+abs(z))))
            closure=float(np.max(abs(state[-1]-state[0])));mult=math.exp(float(direct.y[2,-1]))
            delta=min(radius/4,1e-5*max(1.,radius))
            fd=(evaluate(radius+delta)[0]['returned_radius']-evaluate(radius-delta)[0]['returned_radius'])/(2*delta)
            fd_error=abs(fd-mult)/(1+abs(fd)+abs(mult))
            channels=np.array([cell.channels(float(x))[:2] for x in state[:,0]])
            rates=np.array([cell.rhs(ti,s,risk_weight=weight,drive=drive) for ti,s in zip(t,state)])
            x=state[:,0];amplitude=float(x.max()-x.min());assert amplitude>0
            duty=float(np.trapezoid(((x-x.min())/amplitude>=SPEC['duty_level']).astype(float),t)/period)
            prefix=f'case_{len(rows)-1}_cycle_{number}'
            for name,value in dict(time=t,state=state,canonical=z,channels=channels,rhs=rates).items():arrays[prefix+'_'+name]=value
            checks=dict(physical_orbit=agreement<SPEC['agreement_tolerance'],
              closure=closure<SPEC['agreement_tolerance'],return_derivative=fd_error<2e-4)
            row['cycles'].append(dict(section=rec,independent_scaled_error=agreement,
              physical_closure=closure,floquet=mult,return_derivative=fd,derivative_error=fd_error,
              checks=checks,numerically_stable=bool(0<mult<1),minimum_x=float(x.min()),
              maximum_x=float(x.max()),amplitude=amplitude,
              crosses_fixed_boundary=bool(x.min()<cell.boundary<x.max()),
              high_amplitude_duty_fraction=duty,duty_resolution=1/(len(t)-1),
              normalized_rise=float(rates[:,0].max()*period/amplitude),
              normalized_fall=float(-rates[:,0].min()*period/amplitude),tensor_prefix=prefix))
          row['status']='resolved' if row['cycles'] else 'no_resolved_bracket'
        except Exception as error:row.update(status='unresolved',error=dict(type=type(error).__name__,message=str(error)))
    record=dict(schema='hepta.hcsn.phase-pulse-fixed-probe.v1',status='completed',spec=SPEC,
      sources_sha256=sources,cases=rows,work=counts,wall_seconds=time.perf_counter()-start,
      cpu_seconds=time.process_time()-cpu,environment=dict(python=platform.python_version(),numpy=np.__version__),
      interpretation=['all nine predeclared cases and failed scans retained','no task data or weight learning',
       'time is model time, not wall-clock hours','pulse descriptors do not establish biological spikes',
       'canonical RHS counts cover returned calls; all failed calls remain in attempted calls and wall time',
       'periodic-orbit existence uses the analytical theorem; computed orbit stability is numerical'])
    tensor=output.with_suffix('.npz');np.savez_compressed(tensor,**arrays)
    record['tensor_artifact']=dict(filename=tensor.name,sha256=sha(tensor),
      arrays={k:dict(shape=list(v.shape),dtype=str(v.dtype),sha256=hashlib.sha256(v.tobytes()).hexdigest()) for k,v in arrays.items()})
    output.write_text(json.dumps(record,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(status=record['status'],cases=len(rows),resolved=sum(bool(r['cycles']) for r in rows),wall_seconds=record['wall_seconds'])))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();run(a.output)
