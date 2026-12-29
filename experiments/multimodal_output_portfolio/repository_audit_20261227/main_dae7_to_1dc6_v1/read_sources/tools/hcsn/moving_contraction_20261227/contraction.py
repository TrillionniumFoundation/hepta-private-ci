"""Uniform incremental bounds for the existing moving-phase cell.

Field bounds use outward interval arithmetic. The two-dimensional matrix
inequalities and RK4 vertex checks use exact rational arithmetic.
"""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import sys
from types import MappingProxyType
import mpmath as mp
import numpy as np

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'fixed_upper_moving_network_20261222'))
from direct_target import DirectTargetPhase


def rational(value):
    return value if isinstance(value, F) else F(value)


def interval(value):
    value = rational(value)
    return mp.iv.mpf(value.numerator) / value.denominator


def endpoint(value, side):
    sign, mantissa, exponent, bit_count = value._mpi_[side]
    if bit_count < 0:
        raise ArithmeticError('finite interval endpoint required')
    result = F((-1 if sign else 1) * mantissa)
    return result * 2**exponent if exponent >= 0 else result / 2**(-exponent)


def upper(value, places=12):
    value = endpoint(value, 1) * 10**places
    return F(-(-value.numerator // value.denominator), 10**places)


def field_intervals(phase, boundary, position):
    """Independent exponential fields, with exact binary64 input identities."""
    m = phase.model
    mu, diffusion, rate, reward, delay, wall, reset = map(interval, (
        m.mu, m.diffusion, m.discount, m.reward, m.delay, m.upper, m.reset))
    boundary, position = interval(boundary), interval(position)
    disc = mp.iv.sqrt(mu*mu + 4*diffusion*rate)
    p, n = (-mu+disc)/(2*diffusion), (-mu-disc)/(2*diffusion)
    length, y = wall-boundary, position-boundary
    z = mp.iv.exp((n-p)*length)
    ac = (1-mp.iv.exp(n*length))*mp.iv.exp(-p*length)/(1-z)
    bc = (1-mp.iv.exp(-p*length))/(1-z)
    def hitting(distance):
        return (p*mp.iv.exp(n*distance)-n*z*mp.iv.exp(p*distance))/(p-n*z)
    h, hr, hh = hitting(y), hitting(reset-boundary), hitting(length)
    hx = p*n*(mp.iv.exp(n*y)-z*mp.iv.exp(p*y))/(p-n*z)
    ell = -p*n*(1-z)/(p-n*z)
    survival = mp.iv.exp(-rate*delay)
    missing = 1-survival
    den = missing+survival*(1-hr)**2
    amplitude = missing/den
    call_h = reward/rate*(length-ac*(mp.iv.exp(p*length)-1)/p
                         -bc*(mp.iv.exp(n*length)-1)/n)
    call_x = reward/rate*(1-ac*mp.iv.exp(p*y)-bc*mp.iv.exp(n*y))/call_h
    risk_x = 2*amplitude*(1-h)*hx
    return dict(p=p, n=n, hr=hr, hh=hh, ell=ell, amplitude=amplitude,
                call_h=call_h, call_x=call_x, risk_x=risk_x,
                survival=survival, missing=missing, den=den)


def channel_bounds(phase, digits=80):
    mp.iv.dps = digits
    low, high = phase.boundary_box
    left = field_intervals(phase, low, phase.model.reset)
    right = field_intervals(phase, high, phase.model.reset)
    q, r = interval(phase.model.reward), interval(phase.model.discount)
    sc = q/(r*right['call_h'])
    sp = right['amplitude']*(-right['n'])/2
    scb = q*(-right['n'])*(1-left['hh'])/(r*right['ell']*right['call_h'])
    # h_R(1-h_R) <= 1/4 is uniform and does not sample the boundary box.
    mpb = right['survival']*right['missing']*left['ell']/(2*right['den']**2)
    spb = mpb+right['amplitude']*left['ell']/2
    raw = dict(call_x=sc, risk_x=sp, call_b=scb, risk_b=spb)
    if any(endpoint(v, 0) <= 0 for v in raw.values()):
        raise ArithmeticError('strict positive field bounds unresolved')
    return {key: upper(value) for key, value in raw.items()}


def matrix(a, phase):
    e, g = rational(phase.epsilon), rational(phase.gamma)
    return np.array([[a, F(-1)], [e, -e*g]], dtype=object)


def minors(value):
    a = value[0, 0]
    determinant = value[0, 0]*value[1, 1]-value[0, 1]*value[1, 0]
    return dict(positive=bool(a > 0 and determinant > 0),
                first=str(a), determinant=str(determinant))


def rk4_jacobian(slopes, phase):
    h = rational(phase.dt)/phase.substeps
    eye = np.array([[F(1), F(0)], [F(0), F(1)]], dtype=object)
    stages = []
    for index, slope in enumerate(slopes):
        stage = eye if index == 0 else eye+(h if index == 3 else h/2)*stages[-1]
        stages.append(matrix(slope, phase) @ stage)
    return eye+h/6*(stages[0]+2*stages[1]+2*stages[2]+stages[3])


def assess(phase, *, rate=F(1, 50), factor=F(999, 1000), boundary_weight=F(2, 5)):
    rate, factor, boundary_weight = map(rational, (rate, factor, boundary_weight))
    if not rate > 0 or not 0 < factor < 1 or not boundary_weight > 0:
        raise ValueError('positive rate/weight and a contraction factor in (0,1) required')
    if rational(phase.dt/phase.substeps)*phase.substeps != rational(phase.dt):
        raise ValueError('this exact check requires a representable equal substep division')
    bounds = channel_bounds(phase)
    a, b, k = map(rational, (phase.restoring, phase.risk_weight, phase.damping))
    limits = (-k-a*bounds['call_x'], -k+b*bounds['risk_x'])
    metric = np.array([[F(1, 10), -F(3, 50)], [-F(3, 50), F(1)]], dtype=object)
    continuous, norms, vertices = [], [], []
    operator_bound, injection_bound = F(2), F(1, 3)
    for slope in limits:
        jac = matrix(slope, phase)
        continuous.append(minors(-(jac.T@metric+metric@jac+2*rate*metric)))
        norms.append(minors(operator_bound**2*metric-jac.T@metric@jac))
    for choices in product((0, 1), repeat=4):
        jac = rk4_jacobian([limits[i] for i in choices], phase)
        vertices.append(dict(choices=choices,
            **minors(factor**2*metric-jac.T@metric@jac)))
    h, steps = rational(phase.dt)/phase.substeps, phase.substeps
    q_boundary = upper(mp.iv.exp(-interval(phase.relaxation)*interval(h)))
    alpha = upper(1-mp.iv.exp(-interval(phase.relaxation)*interval(phase.dt)))
    force_b = a*bounds['call_b']+b*bounds['risk_b']
    continuous_boundary_margin = (boundary_weight*(rational(phase.relaxation)-rate)
                                  -injection_bound*force_b)
    gu = injection_bound*h*(1+h*operator_bound/2+h*h*operator_bound**2/6
                           +h**3*operator_bound**3/24)
    gu_macro = gu*sum((factor**j for j in range(steps)), F(0))
    gb_macro = gu*force_b*sum((factor**(steps-1-j)*q_boundary**j
                              for j in range(steps)), F(0))
    qw, qb = factor**steps, q_boundary**steps
    qcell = max(qw, qb+gb_macro/boundary_weight)
    coordinate_bound = F(10, 3)
    inverse_11 = metric[1, 1]/(metric[0, 0]*metric[1, 1]-metric[0, 1]**2)
    lmessage = max(coordinate_bound, 1/boundary_weight,
                   bounds['risk_x']*coordinate_bound, bounds['risk_b']/boundary_weight)
    valid_auxiliary = (injection_bound**2 >= metric[0, 0]
                      and coordinate_bound**2 >= inverse_11 and 0 <= qb < 1)
    return dict(bounds=bounds, slope_interval=limits, metric=metric, rate=rate,
        factor=factor, continuous=continuous, stage_operator=norms, rk4_vertices=vertices,
        continuous_pass=all(v['positive'] for v in continuous),
        continuous_boundary_margin=continuous_boundary_margin,
        continuous_full_pass=bool(all(v['positive'] for v in continuous)
            and rational(phase.relaxation) > rate and continuous_boundary_margin >= 0),
        rk4_pass=all(v['positive'] for v in vertices),
        auxiliary_pass=bool(valid_auxiliary and all(v['positive'] for v in norms)),
        phase_factor=qw, boundary_factor=qb, boundary_weight=boundary_weight,
        drive_gain=gu_macro, boundary_gain=gb_macro, target_gain=force_b*gu_macro,
        target_boundary_gain=alpha, cell_factor=qcell, message_gain=lmessage,
        full_cell_pass=bool(qcell < 1 and valid_auxiliary
            and all(v['positive'] for v in vertices+norms)))


def cascade_bound(phase, report, parameters):
    """Fixed max-over-cells norm; finite row sums must satisfy this budget."""
    width = rational(phase.boundary_box[1])-rational(phase.boundary_box[0])
    target = report['target_gain']+report['boundary_weight']*report['target_boundary_gain']
    coupling = []
    for layer in range(1, len(parameters['U'])):
        rows = []
        for drive, boundary in zip(parameters['U'][layer], parameters['V'][layer]):
            du = sum((abs(rational(float(x))) for x in drive), F(0))
            db = sum((abs(rational(float(x))) for x in boundary), F(0))
            rows.append(report['message_gain']*(report['drive_gain']*du+target*width*db/4))
        coupling.append(max(rows))
    factor = report['cell_factor']+max(coupling, default=F(0))
    return dict(coupling=coupling, factor=factor,
                passed=bool(report['full_cell_pass'] and factor < 1))


def bounded_rows(raw, budget=.01):
    """Smooth row parameterization; its l1 norm is at most budget in real arithmetic."""
    raw = np.asarray(raw, dtype=float)
    if (raw.ndim != 2 or raw.shape[1] < 1 or not np.all(np.isfinite(raw))
            or not 0 < budget < 1):
        raise ValueError('finite matrix and budget in (0,1) required')
    denominator = np.sqrt(raw.shape[1])*np.hypot.reduce(
        np.column_stack((np.ones(raw.shape[0]), raw)), axis=1, keepdims=True)
    if not np.all(np.isfinite(denominator)):
        raise ArithmeticError('row-normalization scale exceeds binary64 range')
    return budget*raw/denominator


def validate_configuration(network, parameters):
    """Bind a passing encoder profile to the actual configuration and parameters.

    Re-run after changing weights or physics. The oscillatory default is unchanged.
    """
    parameters = network.parameters(parameters)
    report = assess(network.phase)
    budget = cascade_bound(network.phase, report, parameters)
    if not report['continuous_full_pass'] or not budget['passed']:
        raise ValueError('continuous/RK4/coupling contraction conditions do not pass')
    return MappingProxyType(dict(profile='hepta.hcsn.fixed-H.contractive-encoder.v1',
        network_signature=network.signature(),
        parameter_signature=network.parameter_signature(parameters),
        factor=budget['factor'], phase=report, cascade=budget))


def run_validated(network, parameters, receipt, initial, inputs):
    """Execute the bound configuration; reject stale weights or a changed clock."""
    parameters = network.parameters(parameters)
    if (receipt['network_signature'] != network.signature()
            or receipt['parameter_signature'] != network.parameter_signature(parameters)):
        raise ValueError('contraction receipt belongs to different configuration or parameters')
    return network.run(initial, inputs, parameters)


def json_value(value):
    if isinstance(value, F):
        return dict(exact=str(value), value=float(value))
    if isinstance(value, np.ndarray):
        return json_value(value.tolist())
    if isinstance(value, dict):
        return {key: json_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [json_value(item) for item in value]
    return value
