"""Strong convex CE training control for the frozen actual last-row editor.

Whitening uses the same B-only SVD as the analytic least-squares edit. It
changes the optimizer metric, not the feasible effective weight-change ball.
All selection uses C; F is reused historical evaluation after selection.
"""
import hashlib, importlib.util, json, os, sys, time
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='2', OMP_NUM_THREADS='2', MKL_NUM_THREADS='2')
import numpy as np
from scipy.linalg import svd
from scipy.special import logsumexp

READER_SHA = 'd6bcc8b7b3ac30553b6487899aac2131d03b3a3f9302fc6ac1e024800d35c928'
RADII = (.129, .4128, 2., 8., 32., 128.)
MAX_STEPS = 10_000
GAP_TOLERANCE = 1.e-7


def sha(b):
    return hashlib.sha256(b).hexdigest()


def load_reader(path):
    assert sha(Path(path).read_bytes()) == READER_SHA
    spec = importlib.util.spec_from_file_location('frozen_readout_reader', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def project(v, s, radius):
    if np.linalg.norm(v / s) <= radius:
        return v.copy()
    s2 = s * s
    def point(lam):
        return v * s2 / (s2 + lam)
    lo, hi = 0., max(1., float(s2[0]))
    while np.linalg.norm(point(hi) / s) > radius:
        hi *= 2
    for _ in range(90):
        mid = (lo + hi) / 2
        if np.linalg.norm(point(mid) / s) > radius:
            lo = mid
        else:
            hi = mid
    value = point(hi)
    assert np.linalg.norm(value / s) <= radius * (1 + 5.e-15)
    return value


def main():
    began = time.monotonic()
    cfg = json.load(sys.stdin)
    dest = Path(cfg['output']); dest.mkdir(parents=True, exist_ok=True)
    R = load_reader(cfg['reader'])
    source, h, cached, labels, blocks = R.inputs(cfg)
    w, bias = R.read_base(cfg['base'])
    a0 = R.tensor(source, 'model.scorer.3.A').reshape(-1).astype(float)
    scale = float(R.tensor(source, 'model.scorer.3.B')[0, 0])
    fixed = (R.lanes(h, w) + bias).astype('float32')
    forward = lambda a: (fixed + R.lanes(h, a) * np.float32(scale)).reshape(935, 7)
    original = forward(a0)
    assert np.abs(original.astype(float) - cached).max() < 5.e-5
    y = labels['y'][:, 0].astype(int); day = labels['day']; part = labels['part']
    B = (part == 'B') & (y >= 0); C = part == 'C'; F = part == 'F'
    assert B.sum() == 200
    bh = h[B].astype(float)
    design = (bh - bh.mean(axis=1, keepdims=True)).reshape(-1, 768)
    start = time.monotonic()
    u, s, vt = svd(design, full_matrices=False, lapack_driver='gesdd')
    rank = int((s > np.finfo(float).eps * max(design.shape) * s[0]).sum())
    u, s, vt = u[:, :rank], s[:rank], vt[:rank]
    svd_seconds = time.monotonic() - start
    zb = original[B].astype(float)
    zb -= zb.mean(axis=1, keepdims=True)
    truth = np.eye(7)[y[B]]
    def objective(coordinate):
        z = zb + (u @ coordinate).reshape(-1, 7)
        logz = logsumexp(z, axis=1)
        loss = float((logz - z[np.arange(len(z)), y[B]]).mean())
        gradient = u.T @ (np.exp(z - logz[:, None]) - truth).ravel() / len(z)
        return loss, gradient
    # This is an actual-data gradient check, independent of F labels.
    rng = np.random.default_rng(20261214)
    probe = rng.normal(size=rank); probe /= np.linalg.norm(probe)
    _, g0 = objective(np.zeros(rank))
    numerical = (objective(probe * 1.e-4)[0] - objective(-probe * 1.e-4)[0]) / 2.e-4
    gradient_error = abs(numerical - float(g0 @ probe))
    assert gradient_error < 1.e-8
    offset = 8 + int.from_bytes(source[:8], 'little')
    meta = json.loads(source[8:offset])
    offset += meta['model.scorer.3.A']['data_offsets'][0]
    records, candidates = [], {}
    out = dict(schema='hepta.wsp.actual-row-convex-ce.v1', complete=False,
               base_sha256=R.BASE, adapter_sha256=R.ADAPTER, settlement_sha256=R.SETTLED,
               reader_sha256=READER_SHA, block_sha256=blocks, rank=rank,
               design_shape=list(design.shape), svd_seconds=svd_seconds,
               finite_difference_error=gradient_error,
               optimizer='monotone accelerated gradient in B-whitened logit coordinates, exact ellipsoid projection',
               objective='B row-mean multiclass cross entropy under the same effective-row L2 radius',
               max_steps=MAX_STEPS, gap_tolerance=GAP_TOLERANCE,
               gap_meaning='Convex Frank-Wolfe upper bound on continuous CE suboptimality; not a machine-rounding or generalization bound.',
               production_eligible=False, F_is_reused_history=True,
               baseline={n:R.quality(original, y, m, day) for n,m in [('B',B),('C',C)]})
    def snapshot(coordinate, radius, steps, seconds, gap, reason):
        physical = vt.T @ (coordinate / s)
        actual_a = (a0 + physical / scale).astype('<f4')
        effective = scale * (actual_a.astype(float) - a0)
        assert np.linalg.norm(effective) <= radius
        image = bytearray(source); image[offset:offset+3072] = actual_a.tobytes()
        key = f'r{radius:g}_s{steps}'
        path = dest / (key + '.safetensors')
        path.write_bytes(image); written = path.read_bytes(); assert written == image
        logits = forward(R.tensor(written, 'model.scorer.3.A').reshape(-1))
        restored = bytearray(written); restored[offset:offset+3072] = source[offset:offset+3072]
        path.write_bytes(restored); assert path.read_bytes() == source
        candidate_hash = sha(written)
        record = dict(id=key, radius=radius, steps=steps, reason=reason,
                      converged=gap <= GAP_TOLERANCE, continuous_CE=objective(coordinate)[0],
                      convex_gap=gap, effective_norm=float(np.linalg.norm(effective)),
                      changed=int((actual_a.astype(float) != a0).sum()),
                      candidate_sha256=candidate_hash, restored_sha256=sha(path.read_bytes()),
                      optimizer_seconds=seconds,
                      B=R.quality(logits,y,B,day), C=R.quality(logits,y,C,day))
        records.append(record); candidates[key]=(logits, written)
        return key
    final_ids = {}
    lipschitz = .5 / int(B.sum())
    for radius in RADII:
        start = time.monotonic(); budget = radius * (1 - 1.e-5)
        x = np.zeros(rank); extrapolated = x.copy(); alpha = 1.
        fx, gx = objective(x); gap = budget * float(np.linalg.norm(s * gx))
        restarts = 0
        for step in range(1, MAX_STEPS + 1):
            _, g = objective(extrapolated)
            candidate = project(extrapolated - g / lipschitz, s, budget)
            fc, gc = objective(candidate)
            if fc > fx + 1.e-13:
                restarts += 1; alpha = 1.; extrapolated = x.copy()
                candidate = project(x - gx / lipschitz, s, budget)
                fc, gc = objective(candidate)
            assert fc <= fx + 1.e-10
            next_alpha = (1 + np.sqrt(1 + 4 * alpha * alpha)) / 2
            extrapolated = candidate + (alpha - 1) / next_alpha * (candidate - x)
            x, fx, gx, alpha = candidate, fc, gc, next_alpha
            gap = float(gx @ x + budget * np.linalg.norm(s * gx))
            assert gap >= -1.e-9
            if step == 300:
                snapshot(x,radius,step,time.monotonic()-start,gap,'fixed_300')
            if gap <= GAP_TOLERANCE or step == MAX_STEPS:
                key = f'r{radius:g}_s{step}'
                if key not in candidates:
                    snapshot(x,radius,step,time.monotonic()-start,gap,'converged_or_cap')
                final_ids[f'{radius:g}'] = key
                records[-1]['restarts'] = restarts
                break
        out['candidates']=records
        (dest/'partial.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    baseline = dict(id='original', C=out['baseline']['C'], radius=0., steps=0)
    selected = min([baseline]+records, key=lambda q:(q['C']['nll_day'],q['radius'],q['steps']))
    out.update(C_selected=selected['id'], selection_frozen_before_F=True,
               selection='C day-mean NLL, original included, then lower radius and fewer steps',
               final_ids=final_ids)
    evaluate = set([selected['id'], final_ids['2'], final_ids['128'], 'original'])
    out['test'] = {key:R.quality(original if key=='original' else candidates[key][0],y,F,day)
                   for key in sorted(evaluate)}
    if selected['id']!='original':
        (dest/'selected_classification_only.safetensors').write_bytes(candidates[selected['id']][1])
    assert sha(Path(cfg['adapter']).read_bytes()) == R.ADAPTER
    out.update(complete=True, seconds=time.monotonic()-began, source_unchanged=True,
               limitations='Same frozen 768-dimensional representation and only final-row edits. Shared SVD is disclosed. Original 4096-step least-squares gradient comparison remains separate.')
    (dest/'result.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    print(json.dumps(out,allow_nan=False),flush=True)


if __name__=='__main__':
    main()
