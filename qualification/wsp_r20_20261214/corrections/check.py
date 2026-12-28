"""Independent ablation replay. All changes are applied to bytearray copies, never exported."""
from pathlib import Path
import csv
import json
import os
import sys

for var in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'BLIS_NUM_THREADS', 'OMP_NUM_THREADS'):
    os.environ[var] = '1'
HERE = Path(__file__).resolve().parent
R20 = HERE.parent
sys.path.insert(0, str(R20 / 'raw'))
from assess import Circuit, decode, law, norm, np, parse, quality, control
from route import SCALE
from price import sha
from scipy.optimize import brentq

B = float(np.float32(SCALE))
RESPONSE = 'f8f3fd78043155199c547a5e073584a77a47315b2c6fbdc301a32bf68261ec09'
TABLE = '64ee49495ea7dbe7c14ae0044422c582bc64b330f258d7021eec3669d6fc63c2'


def ball(G, q, r):
    """Minimise x'Gx / 2 + q'x on the origin-centred ball. G is positive semidefinite."""
    if len(q) == 0:
        return np.zeros_like(q)
    lam, U = np.linalg.eigh(G)
    assert lam.min() >= -1e-11
    if r == 0:
        return np.zeros_like(q)
    lam = np.maximum(0., lam)
    y = U.T @ q
    # Least-norm unconstrained solution, with an explicit stationarity check.
    init = np.linalg.lstsq(G, -q, rcond=None)[0]
    if norm(init) <= r and norm(G @ init + q) < 1.e-12:
        return init
    def f(t):
        if t == 0. and not np.all(lam > 0.):
            return 1e100
        return norm(y / (lam + t)) - r
    hi = max(1., 2 * norm(q) / r)
    t = brentq(f, 0., hi, xtol=1e-18)
    assert t > 0.
    return -U @ (y / (lam + t))


def cap(G, q, r, h, c):
    """Intersect a ball with h'x+c >= 0. If needed solve on the flat face."""
    u = ball(G, q, r)
    if u @ h + c >= 0:
        return u
    assert norm(h) and c >= -r * norm(h)
    v = -c * h / (h @ h)
    P = np.linalg.qr(h[:, None], mode='complete')[0][:, 1:]
    width = np.sqrt(max(0., r*r - v@v))
    return v + P @ ball(P.T @ G @ P, P.T @ (q + G @ v), width)


def gap(v, g, r, h, c):
    """Upper bound on suboptimality from the first-order supporting hyperplane."""
    assert v@h + c >= -1.e-11 and norm(v) <= r + 1.e-11
    # Dual support of the spherical cap. Minimise g'x over its two faces.
    if norm(g) == 0.:
        return 0.
    if -r * (g@h)/norm(g) + c >= 0:
        lo = -r * norm(g)
    else:
        d = h/norm(h)
        b = -c/norm(h)
        lo = b*(g@d) - np.sqrt(max(0., r*r-b*b))*norm(g-(g@d)*d)
    return float(max(0., g@v - lo))


def cases(c):
    raw = (R20 / 'price/results/comparison.csv').read_bytes()
    assert sha(raw) == TABLE
    table = {row['arm']:row['hash'] for row in csv.DictReader(raw.decode().splitlines())}
    for name, k, protect in [('keep8', 7, True), ('free7', 6, False), ('keep33', 32, True)]:
        S, v = c.proposal(k, protect)
        yield name, S, protect, v, table[name], table[name + '_adam_energy']
    src = (R20 / 'raw/replies.json').read_bytes()
    assert sha(src) == RESPONSE
    answers = json.loads(src)
    report = json.loads((R20 / 'raw/report.json').read_bytes())
    for key in ('moment', 'permuted'):
        S, _ = decode(c, key, answers[key])
        marker = sha(S.astype('<i8').tobytes())
        rows = report['matched_controls'][marker]
        v, r, h, k = c.region(S, preserve=False)
        v[S] = c.project(-c.g[S], r, h, k, True)
        yield key, S, False, v, rows['direction']['sha'], rows['energy']['sha']


def train(c, S, protect):
    """Keep the pre-existing energy Adam path, then train on all fitting inputs."""
    a = c.a
    for method in ('adam76','adam79','metric_adam79'):
        masked = method == 'adam76'
        # Nominal B is retained here to reproduce the archive word for word.
        off, r, h, k = c.region(S, preserve=protect)
        x = a.Hcur[c.fit & (a.y >= 0) if masked else c.fit]
        assert len(x) == (76 if masked else 79)
        z0 = x @ (a.w + off) + a.bias
        D = x[:, :, S]
        v = c.project(c.v0[S], r, h, k, False)
        m = np.zeros_like(v)
        s = np.zeros_like(v)
        for i in range(1, 257):
            z = z0 + D@v
            gr = np.einsum('ij,ijk->k', z-z.mean(1, keepdims=True), D) / len(x)
            m = .9*m + .1*gr
            s = .999*s + .001*gr*gr
            lr = .05*r*(.01+.99*(1+np.cos(np.pi*i/256))/2)
            pre = np.sqrt(s/(1-.999**i))+1.e-8
            step = lr*(m/(1-.9**i))/pre
            if method == 'metric_adam79':
                v = cap(np.diag(pre), -pre*(v-step), r, h, k)
            else:
                v = c.project(v-step, r, h, k, False)
        off[S] = v
        yield method, off


def quadratic(c, S, protect):
    """Use the same nominal B and feasible set as Adam, including the rounding reserve."""
    a = c.a
    x = a.Hcur[c.fit]
    off, r, h, k = c.region(S, preserve=protect)
    D = x[:, :, S]
    z = x@(a.w+off) + a.bias
    A = (D-D.mean(1,keepdims=True)).reshape(-1,len(S))
    e = (z-z.mean(1,keepdims=True)).ravel()
    G = A.T@A / len(x)
    q = A.T@e / len(x)
    v = cap(G, q, r, h, k)
    assert gap(v, G@v+q, r, h, k) < 1e-11
    u = c.project(c.v0[S], r, h, k, False)
    lr = 1 / np.linalg.eigvalsh(G).max()
    for _ in range(256):
        # A full pass through the 79 x 7 rows on every step, no Gram acceleration.
        g = A.T@(A@u+e) / len(x)
        u = c.project(u - lr*g, r, h, k, False)
    for tag, vec in [('gradient79',u), ('quadratic79',v)]:
        proposal = off.copy()
        proposal[S] = vec
        yield tag, proposal


def rollback_control(c, S, v):
    """The only difference allowed between the direct control and its ablation is B."""
    raw = ((v[S]+c.p[S])/B).astype('<f4')
    same = c.v0.copy()
    same[S] = c.B*raw.astype(float)-c.p[S]
    return same


def image(c, db, S, v, scale):
    """Reconstruct the factor from original bytes, verify against a second reader and restore."""
    a = c.a
    z, dat = c.physical(scale,S,v)
    data = bytearray(a.raw)
    try:
        new_A = ((v[S]+c.p[S])/float(np.float32(scale))).astype('<f4')
        org = np.frombuffer(a.raw, '<u4', offset=a.spans['3.A'].start)
        view = np.frombuffer(data, '<f4', offset=a.spans['3.A'].start)
        view[S] = new_A
        view[-1] = scale
        actual = view.view('<u4')
        assert np.array_equal(np.flatnonzero(actual[:-1]!=org[:-1]),S)
        assert dat['hash'] == sha(data)
        weights, spans = parse(data)
        assert spans == a.spans
        row = weights['3.B'].item() * weights['3.A'][0] - c.p
        recomputed = a.Hcur@(a.w+row)+a.bias
        np.testing.assert_allclose(z,recomputed,atol=1.e-12,rtol=0.)
        train = z[c.fit]
        en = float(np.sum((train-train.mean(1,keepdims=True))**2)/(2*len(train)))
        test = quality(a,z,c.tst)
        stress = control(db,z)
        record = dict(sha256=sha(data),words=dat['words'],raw_l2=float(dat['raw_l2']),
                      radius=float(dat['radius']),aggregate=float(dat['aggregate']),
                      fit79_energy=en,test_pair=test['pair'],test_nll=test['nll'],
                      hits=test['hits'],lost=test['lost'],all_flips=int((a.z0.argmax(1)!=z.argmax(1)).sum()),
                      margin=float(c.delta+c.D@row),
                      day_pass={n:y['passes'] for n,y in stress.items()})
        return record, actual.copy()
    finally:
        data[:] = a.raw
        assert data == a.raw and sha(data) == sha(a.raw)


def replay(path):
    source = path / 'WSP12/review/source/latest.safetensors'
    c = Circuit(path)
    db = law.load(path/'R13/control/sample.npz')
    a = c.a
    with np.load(source.with_name('market.npz'),allow_pickle=False) as ar:
        assert np.array_equal(ar['ids'],db['Y_ix'])
        assert np.array_equal(ar['t'],db['Y_t'][db['Y_ix']]-db['Y_age'])
        assert np.array_equal(ar['z'],db['Y_z'])
        assert np.array_equal(ar['pay'],db['Y_pay'],equal_nan=True)
        diff = float(np.max(np.abs(ar['cost']-(db['Y_cost']+.1))))
        assert diff < 2e-12
    out = {}
    for tag,S,protect,direct,sig,old_adam in cases(c):
        branches = {}
        ready = [('direct',direct),*train(c,S,protect),*quadratic(c,S,protect)]
        # The proposals above use no held labels, scores or settlement counts.
        for method,v in ready:
            values, bits = image(c,db,S,v,B)
            if method == 'direct':
                assert values['sha256'] == sig
                before = bits
            if method == 'adam76':
                assert values['sha256'] == old_adam
            off,r,h,k = c.region(S,preserve=protect)
            x = a.Hcur[c.fit]
            centered = x@(a.w+v)+a.bias
            g = np.einsum('ij,ijk->k',centered-centered.mean(1,keepdims=True),x[:,:,S])/len(x)
            values['continuous_energy'] = float(np.sum((centered-centered.mean(1,keepdims=True))**2)/(2*len(x)))
            values['continuous_energy_gap_upper'] = gap(v[S],g,r,h,k)
            branches[method] = values
        assert branches['gradient79']['sha256'] == branches['quadratic79']['sha256']
        opt = branches['quadratic79']['continuous_energy']
        for m in branches.values():
            diff = m['continuous_energy'] - opt
            assert -1e-11 <= diff <= m['continuous_energy_gap_upper'] + 1e-11
        correct,after = image(c,db,S,rollback_control(c,S,direct),c.B)
        assert np.array_equal(np.flatnonzero(before!=after),[768])
        branches['remove_B_only'] = correct
        if tag == 'keep8':
            old = c.v0.copy()
            old[S] = c.B*(direct[S]+c.p[S])/SCALE-c.p[S]
            recorded, old_bits = image(c,db,S,old,c.B)
            assert recorded['sha256'] == '77db6978d55a2d7fcb51a5042cb95d4ceda6f6fc3152457410adf146faa71fef'
            assert np.array_equal(np.flatnonzero(after!=old_bits),[238])
            assert abs(int(old_bits[238])-int(after[238])) == 1
            recorded['A_words_different'] = 1
            recorded['ulp_difference'] = 1
            branches['archived_noB'] = recorded
        out[tag] = dict(support_sha256=sha(S.astype('<i8').tobytes()),
                        protected=protect,methods=branches)
    assert a.raw == source.read_bytes()
    assert c.nundo == sum(len(case['methods']) for case in out.values()) == 36
    return dict(source=sha(a.raw),restored_per_reader=c.nundo,
                max_cost_delta=diff,arms=out)


if __name__ == '__main__':
    if not __debug__:raise SystemExit('assertions required')
    print(json.dumps(replay(Path(sys.argv[1])),indent=2,allow_nan=False))
