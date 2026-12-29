"""Two local partitions of a minimum-norm edit. No service or owner identity."""
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import math
import numpy as np
from source import digest, require

ALPHABET = np.array([-6., -3., 0., .5, 1., 1.5, 2.], '<f4')
DRIVE = np.array([-1., -.5, 0., .25, .5, .75, 1.], '<f4') * np.float32(.4)
CONTRAST = .7285917876150405
TOL = dict(primal=2e-7, stationarity=1e-8, gap=1e-7)


def generated(d, clock, scalar=False):
    c = np.empty((d, d), '<f8')
    k = np.arange(d)
    for start in range(0, d, 64):
        r = k[start:start+64, None]
        x = math.pi / d * (r + .5) * k
        if scalar:
            a = np.fromiter(map(math.cos, x.ravel()), dtype='<f8').reshape(x.shape)
        else:
            a = np.cos(x)
        a *= math.sqrt(2. / d)
        a[((2*r+1)*k) % (2*d) == d] = 0
        a[:, 0] = 1 / math.sqrt(d)
        c[start:start+64] = a
    return c.tobytes() + bytes.fromhex(clock) * (d // 16)


def heads(c):
    d = c.shape[0]
    scale = math.sqrt(d) / 8
    fields = [(c[:, :32]*scale, np.zeros(d))]
    obs, cost, ok, quick, slow = [c[:, i:i+4].T / scale for i in [0, 8, 12, 32, 36]]
    forecast = .25 * (quick + slow)
    value = forecast - cost
    for w, b in [(obs, 0.), (slow, 0.), (forecast, .5), (value, .5), (ok, -.5),
                 (value + 4 * ok, -3.5), (quick - slow, 0.)]:
        fields.append((w, np.full(4, b)))
    return b''.join(a.astype('<f4').tobytes(order='C') for pair in fields for a in pair)


def targets(data):
    values = np.frombuffer(bytes.fromhex(data['values']), dtype='<f4').reshape(733, 4)
    i = np.searchsorted(ALPHABET, values)
    require(np.array_equal(ALPHABET[i], values), 'drive scale')
    rhs = np.zeros((805, 4), '<f8')
    rhs[40:773] = DRIVE[i]
    return values, rhs


def solve(c, rhs, request, out):
    d = c.shape[0]
    scale = math.sqrt(.75 * d)

    def partition(slot):
        block = rhs[40:773, 2*slot:2*slot+2]
        # A = scale * C[:, :805].T. Only nonzero right hand sides enter the sum.
        z = np.zeros((2, d), '<f8')
        for k, row in enumerate(block, 40):
            z += row[:, None] * c[None, :, k]
        raw = (z / scale).astype('<f4').tobytes()
        (out/f'rows{slot}.f32le').write_bytes(raw)
        return dict(scope='unsigned-local-partition', request=request, slot=slot,
                    coordinates=2*d, rhs=digest(np.ascontiguousarray(block)),
                    output=digest(raw), rows=[2*slot, 2*slot+1])
    with ThreadPoolExecutor(max_workers=2) as pool:
        records = list(pool.map(partition, [0, 1]))
    payload = b''.join((out/f'rows{i}.f32le').read_bytes() for i in range(2))
    return records, np.frombuffer(payload, '<f4').reshape(4, d)


def linear_check(c, rhs, z):
    d = c.shape[0]
    op = math.sqrt(.75*d) * c[:, :805]
    lam = rhs / (.75*d)
    adjoint = op @ lam
    target = z.astype(float).T
    primal = op.T @ target - rhs
    dual = target - adjoint
    gap = abs(.5*np.sum(target**2) - np.sum(rhs*lam) + .5*np.sum(adjoint**2))
    errors = dict(primal=float(np.max(abs(primal))), stationarity=float(np.max(abs(dual))),
                  gap=float(gap))
    require(all(0 <= errors[k] <= TOL[k] for k in TOL), 'linear certificate')
    return dict(errors=errors, tolerance=TOL, rhs=digest(rhs), records={
        'dual_lambda_f64le': lam.tobytes().hex(), 'primal_residual_f64le': primal.tobytes().hex(),
        'stationarity_residual_f64le': dual.tobytes().hex()})


# One event with both initial populations at 1/2, using the original renewal law.
def response(x, clock):
    d1 = Fraction(5, 9)
    d2 = (1+4*d1)/9
    r = (3*d2-Fraction(2, 3)*d1)/(3-Fraction(2, 3))
    j = 2*(d2-r)
    w = 3*j/5
    u = (j+6*w)/5
    k = 3-2*d2
    b = (k/2+u-w)/3
    a = k/4-b-u
    y = np.maximum(.825-x, 0)
    z = np.exp(-y)
    gap = -np.expm1(-y)
    call = np.clip(gap**2*(float(a/b)*(2+z)+float(u/b)*(3+2*z+z*z))
                   + float(w/b)*(y*z**4-gap), 0, 1)
    put = np.clip((1+3*y)*np.exp(-3*y), 0, 1)
    hit = np.where(.825 >= x, (.625+.5*y)*z*z, 1-.375*np.exp(2*np.minimum(.825-x, 0)))
    dt = .05+.95/(1+np.exp(-clock))
    lam = .5+hit
    steady = .5/lam
    target = (3*call+9*put+4*steady*hit)/16
    db = np.exp(-.75*dt)
    v = (lam-.75)*dt
    near = abs(v) < 1.e-4
    phi = np.where(near, 1+v*(-.5+v*(1/6-v/24)), -np.expm1(-v)/np.where(near, 1., v))
    cross = .1875*hit*dt*db*phi
    rb = -np.expm1(-.75*dt)*target-cross*steady
    state = .5*db+.5*cross+rb
    require(((state >= 0) & (state <= 1)).all(), 'state')
    return 6*(state-.375)


def decode(x):
    drive = DRIVE.astype(float)
    level = np.zeros_like(drive)
    for weight, tau in [(.9, .91), (.1, .135)]:
        clock = math.log((tau-.05)/(1-tau))
        level += weight*(response(drive, clock)-response(-drive, clock))*.5/CONTRAST
    ix = np.argmin(abs(x[:, :, None]-level), axis=-1)
    return ALPHABET[ix], float(abs(x-level[ix]).max())


def forward(info, c, clock, input_raw, z, values):
    d = c.shape[0]
    lanes = np.arange(d)
    forms = {}
    for site in ['time', 'drive']:
        w = np.empty((d, d), '<f4')
        for i in range(0, d, 64):
            rows = lanes[i:i+64, None]
            phase = (rows//2) % 4
            if site == 'time':
                base = (.125*c[(rows+5)%d, d-1-lanes]).astype('<f4')
                term = 4*c[lanes, phase+4]*4/math.sqrt(d)
                w[i:i+64] = np.float32(.16)*base+term
            else:
                base = (.25*c[(rows+1)%d, (lanes+3)%d]).astype('<f4')
                term = .4*(1-2*(rows%2))*c[lanes, phase]*4/math.sqrt(d)
                w[i:i+64] = np.float32(.08)*base+term
        require(digest(w) == info['first'][f'blocks.0.{site}.weight'], 'first '+site)
        forms[site] = w
    edited = forms['drive'].copy()
    for i in range(8):
        edited[i::8] += z[i//2] if i % 2 == 0 else -z[i//2]
    require(digest(edited) == info['expected']['first'], 'edited drive')
    inputs = np.frombuffer(input_raw, '<f4', count=d*32).reshape(d, 32)
    address = (math.sqrt(12*d)/8 * c[:, 40:805].T).astype('<f4')
    address += inputs[:, 4:8].sum(axis=1)
    norm = address/np.sqrt((address*address).mean(axis=1, keepdims=True)+1e-6)
    t = norm @ forms['time'].T+(clock-4).astype('<f4')
    readout = (np.eye(4)[:, (lanes//2)%4]*(1-2*(lanes%2))*np.where(lanes%16 < 8, .9, .1)
               / (2*CONTRAST*(d//16))).astype('<f4')
    scores = []
    for w in [forms['drive'], edited]:
        raw = norm @ w.T
        scores.append(np.concatenate([response(raw[i:i+64], t[i:i+64]) @ readout.T
                                      for i in range(0, 765, 64)]))
    before, _ = decode(scores[0])
    current, error = decode(scores[1])
    require(np.array_equal(values, current[:733]) and not current[733:].any(), 'probe')
    misses = int((before[:733] != values).any(axis=1).sum())
    require(misses > 0, 'negative probe')
    return dict(phrases=733, blank=32, exact_edited=733, incorrect_parent=misses,
                peak_distance=error, active=digest(edited), decoded=digest(current[:733]),
                parent_scores=scores[0].tobytes().hex(), edited_scores=scores[1].tobytes().hex())

