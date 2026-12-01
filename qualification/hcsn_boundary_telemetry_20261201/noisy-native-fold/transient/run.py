import json
from pathlib import Path
import sys
import numpy as np
from transient import network,D,HOLD
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from study import load_force,UC,native_time

def run(root):
    H,meta=load_force(root)
    # Expand the distant field by the same directly priced tabulation; the upper check has larger x.
    from contract_edit import prices,smooth_contract
    from scipy.interpolate import CubicSpline
    cell,_=smooth_contract(.6,premium=.08)
    grid=np.linspace(1.29,1.95,1401);price=np.array([prices(cell,x) for x in grid])
    outer=CubicSpline(grid,grid+.1*price[:,0]+.6*price[:,1]**2/(price[:,1]**2+.03**2))
    extended=lambda x:np.where(x<=1.3,H(x),outer(x))
    rows=[]
    for n,dt in [(160,.025),(320,.025),(320,.0125),(640,.0125),(640,.00625)]:
        r=network(H,n=n,dt=dt,derivative=True)
        rows.append(dict(n=n,dt=dt,run=r))
    theta=np.array([.035,.65,.495])
    central=rows[2]['run']['gradient']
    dd=[]
    for j in range(3):
        d=np.eye(3)[j]*1e-5
        vals=[network(H,theta=theta+sgn*d)['objective'] for sgn in [-1,1]]
        dd.append((vals[1]-vals[0])/(2e-5))
    err=float(np.max(abs(np.array(dd)-central)/(1+abs(np.array(central)))))
    assert err<1e-6
    for row in rows:
        assert all(q['mass_max_error']<3e-10 and q['min_mass']>=-1e-14 for q in row['run']['population_invariants'])
    upper=network(extended,n=480,dt=.0125,xmax=1.95,derivative=True)
    off=network(H,theta=[theta[0],0.,theta[2]],derivative=True)
    wrong=network(H,derivative=True,improper=True)
    # At constant drive and reset, the first finite interval is a first-passage distribution, not a stationary flux.
    constant=network(H,theta=[0.,0.,theta[2]])['first_by_six_time_units']
    mean,_=native_time(H,.495,D,16384);ss=6/(mean+HOLD)
    return dict(force=meta,mesh=rows,objective_gradient_order=['upstream_input_amplitude','wall_coupling','downstream_input_level'],
        central_difference=dd,relative_gradient_error=err,center_run=rows[2]['run'],larger_upper_same_spacing=upper,
        no_wall_coupling=off,missing_refractory_return_adjoint=wrong['gradient'],
        constant_first_cell_from_reset=constant,stationary_expected_per_6_units=ss)

if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1])),indent=2,allow_nan=False))
