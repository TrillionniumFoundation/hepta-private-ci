"""Deterministic finite-map checks for the static-capacity proof; no data fitting."""
import os
for _name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_name] = '1'
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time
import numpy as np
import mpmath as mp
HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(BASE/'fixed_upper_moving_network_20261222'))
from direct_target import DirectTargetPhase

SOURCES = [
    HERE/'qualify_capacity.py', HERE/'THEORY.md',
    BASE/'fixed_upper_moving_network_20261222/direct_target.py',
    BASE/'fixed_upper_moving_phase_20261222/moving.py',
    BASE/'fixed_upper_cost_20261222/fixed_upper.py',
]
FROZEN = {
    'direct_target.py': 'f178be87b3bda495a0bf8ec49419a99057f90748c4c7cc0d2873be9b69618cca',
    'moving.py': 'c172b95e96346827f44881cec76cf5843fe1cc38fc8da1c8f68525ead60fe095',
}
def identities():
    return {str(p.relative_to(BASE)): hashlib.sha256(p.read_bytes()).hexdigest() for p in SOURCES}
def rational_matrix(cell):
    k, eps = map(F.from_float, [cell.damping, cell.epsilon])
    a = eps*F.from_float(cell.gamma)
    h = F.from_float(cell.dt)/cell.substeps
    eye = np.array([[F(1),F(0)],[F(0),F(1)]],dtype=object)
    mat = np.array([[-k,F(-1)],[eps,-a]],dtype=object)
    powers = [eye,mat,mat@mat,mat@mat@mat,mat@mat@mat@mat]
    g = sum((h**j/F(math.factorial(j))*powers[j] for j in range(5)),
            np.full((2,2),F(0),dtype=object))
    q = [
        h/F(6)*(eye+h*mat+h*h/F(2)*powers[2]+h**3/F(4)*powers[3]),
        h/F(6)*(2*eye+h*mat+h*h/F(2)*powers[2]),
        h/F(6)*(2*eye+h*mat),
        h/F(6)*eye,
    ]
    e = np.array([F(1),F(0)],dtype=object)
    sh = sum((v@e for v in q),np.array([F(0),F(0)],dtype=object))
    expected_sh = h*(eye+h/F(2)*mat+h*h/F(6)*powers[2]+h**3/F(24)*powers[3])@e
    assert np.array_equal(sh,expected_sh)
    gain, power = F(0), eye.copy()
    for _ in range(cell.substeps):
        gain += (power@sh)[0]
        power = power@g
    p = np.array([[eps,F(0)],[F(0),F(1)]],dtype=object)
    assert k == a
    gram = g.T@p@g
    q_squared = gram[0,0]/eps
    assert np.array_equal(gram,q_squared*p)
    assert F(0)<q_squared<F(1) and gain>0
    return gain,g,q,p,q_squared
def as_mp(value):
    return mp.mpf(value.numerator)/value.denominator
def fraction_json(value):
    return {'numerator':str(value.numerator),'denominator':str(value.denominator)}

def qualify(output):
    start,cpu = time.perf_counter(),time.process_time()
    hashes = identities()
    for name,expected in FROZEN.items():
        assert next(v for k,v in hashes.items() if k.endswith('/'+name))==expected
    retained,rows,gains = {},[],[]
    fixed_drives = np.array([-128.,-64.,-16.,-4.,0.,4.,16.,64.,128.])
    mp.mp.dps = 90
    base = DirectTargetPhase(dt=.1,substeps=1)
    lo,hi = base.boundary_box
    boundary = lo+(hi-lo)*.5
    before = np.array([boundary+.3,boundary+.3,boundary])
    amplitude = base.channels(boundary,boundary)[1]
    terminal_risk = base.channels(base.model.upper,boundary)[1]
    assert 0<terminal_risk<amplitude<1
    k,eps,t = map(lambda z:as_mp(F.from_float(z)),[base.damping,base.epsilon,base.dt])
    omega = mp.sqrt(eps)
    continuous_gain = (k+mp.exp(-k*t)*(-k*mp.cos(omega*t)+omega*mp.sin(omega*t)))/(k*k+omega*omega)
    assert continuous_gain>0 and t<mp.pi/(2*omega)
    maximum_identity_error,maximum_bound_ratio = 0.,0.
    for count in (1,2,3,4,5,8,16):
        cell = DirectTargetPhase(dt=.1,substeps=count)
        gain,g,qs,p,q2 = rational_matrix(cell)
        gains.append(dict(substeps=count,exact_gain=fraction_json(gain),gain=float(gain),
            exact_q_squared=fraction_json(q2),exact_stable_p_identity=True,
            absolute_continuous_gain_error=mp.nstr(abs(as_mp(gain)-continuous_gain),35)))
        if count not in (1,2,3,4,5):
            continue
        gf,pf = np.array(g,dtype=float),np.array(p,dtype=float)
        qf = [np.array(q,dtype=float) for q in qs]
        sh = sum((q[:,0] for q in qf),np.zeros(2))
        normp = lambda v:math.sqrt(float(v@pf@v))
        contraction = math.sqrt(float(q2))
        forcing_norm = sum(normp(q[:,0]) for q in qf)
        remainder_bound = math.sqrt(1/pf[0,0])*(contraction**count*normp(before[:2])+
            (cell.restoring+cell.risk_weight)*forcing_norm*
            sum(contraction**j for j in range(count)))
        states,observations,sigmoids,remainder = [],[],[],[]
        for drive in fixed_drives:
            step = cell.step(before,[drive,boundary])
            assert step.after[2]==boundary
            identity_errors = []
            for substep in range(count):
                nonlinear = []
                for stage in range(4):
                    call,risk = cell.channels(step.stage_states[substep,stage,0],boundary)[:2]
                    nonlinear.append(-cell.restoring*call-cell.risk_weight*risk)
                reconstructed = (gf@step.stage_states[substep,0]+drive*sh+
                    sum((qf[j][:,0]*nonlinear[j] for j in range(4)),np.zeros(2)))
                actual = step.stage_states[substep+1,0] if substep+1<count else step.after[:2]
                identity_errors.append(float(np.max(np.abs(reconstructed-actual)/(1+np.abs(actual)))))
            identity_error = max(identity_errors)
            maximum_identity_error = max(maximum_identity_error,identity_error)
            assert identity_error<3e-14
            residual = float(step.after[0]-float(gain)*drive)
            ratio = abs(residual)/remainder_bound
            maximum_bound_ratio = max(maximum_bound_ratio,ratio)
            assert ratio<=1+1e-12
            cr = step.observation.value[:2]
            normalized_risk = (amplitude-cr[1])/(amplitude-terminal_risk)
            assert -1e-14<=normalized_risk<=1+1e-14
            states.append(step.after);observations.append(cr)
            sigmoids.append([cr[0],normalized_risk]);remainder.append(residual)
        sigmoids = np.array(sigmoids)
        assert np.array_equal(sigmoids[0],np.zeros(2))
        assert np.array_equal(sigmoids[-1],np.ones(2))
        rows.append(dict(substeps=count,drive_count=len(fixed_drives),
            gain=float(gain),remainder_bound_numeric=remainder_bound,
            maximum_observed_absolute_remainder=max(map(abs,remainder)),
            exactly_zero_negative_tail_at=float(fixed_drives[0]),
            exactly_one_positive_tail_at=float(fixed_drives[-1])))
        retained['states_M'+str(count)] = np.array(states)
        retained['channels_M'+str(count)] = np.array(observations)
        retained['sigmoids_M'+str(count)] = sigmoids
        retained['remainders_M'+str(count)] = np.array(remainder)

    assert identities()==hashes
    output.mkdir(parents=True,exist_ok=True)
    for suffix in ('json','npz'):
        assert not (output/('QUALIFICATION.'+suffix)).exists(),'qualification output already exists'
    retained['drives'] = fixed_drives
    retained['initial_state'] = before
    np.savez_compressed(output/'QUALIFICATION.npz',**retained)
    result = dict(schema='hepta.hcsn.static-capacity.qualify.v1',status='passed',
        source_sha256=hashes,configuration=base.configuration(),initial_state=before.tolist(),
        gain_semantics='exact rational products of declared binary64 parameters and mathematical dt/M; numerical flow evaluated separately',
        continuous_gain_90_digits=mp.nstr(continuous_gain,90),gain_cases=gains,
        risk_amplitude=amplitude,upper_risk=terminal_risk,forward_cases=rows,
        maximum_rk4_algebra_scaled_error=maximum_identity_error,
        maximum_remainder_to_bound_ratio=maximum_bound_ratio,
        synthetic_cell_forward_calls=45,learning_updates=0,real_data_read=False,
        environment=dict(python=platform.python_version(),numpy=np.__version__,
            mpmath=mp.__version__,platform=platform.platform()),
        limitations=[
            'Finite input numerical checks do not prove density; the theorem and cited classical result supply that argument.',
            'Remainder norm bounds are numerical evaluations, not outward-rounded enclosures.',
            'The exact rational gain and P-identity checks do not make the binary64 implementation exact.',
            'No finite-width rate, temporal universal approximation or optimization result is claimed.'],
        qualification_wall_seconds=time.perf_counter()-start,
        qualification_cpu_seconds=time.process_time()-cpu,
        artifact_sha256=hashlib.sha256((output/'QUALIFICATION.npz').read_bytes()).hexdigest())
    (output/'QUALIFICATION.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:result[k] for k in ('status','continuous_gain_90_digits',
        'maximum_rk4_algebra_scaled_error','maximum_remainder_to_bound_ratio',
        'synthetic_cell_forward_calls','qualification_wall_seconds','learning_updates')}))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    qualify(parser.parse_args().out)
