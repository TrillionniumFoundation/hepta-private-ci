"""Freeze anonymous parameter-only plans. Run before opening the answer key."""
import os, sys, hashlib, importlib.util, json
from pathlib import Path

for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[name] = '1'
sys.dont_write_bytecode = True
import numpy as np
import edit

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get('RESEARCH_ROOT', HERE.parent)).resolve()
R15 = ROOT / 'challenge' / 'noref' / 'solve.py'
spec = importlib.util.spec_from_file_location('r15_solo', R15)
solo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(solo)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, obj):
    path.write_text(json.dumps(obj, allow_nan=False, indent=1, sort_keys=True) + '\n')


def load(path):
    with np.load(path, allow_pickle=False) as f:
        assert set(f.files) == {'A', 'b', 'W', 'c'}
        return tuple(f[k].astype(float) for k in ('A', 'b', 'W', 'c'))


def decisions(path):
    model = load(path)
    _, _, W, c = model
    geom = edit.geometry(*model)
    k, d = edit.plan(geom)
    h, p, scale = geom
    baseline = solo.Model(path)
    original = solo.solve([baseline])[baseline.name]
    j = original['row']
    if j >= 0:
        np.testing.assert_allclose(W[j] + .05 * (W[j] - W.mean(0)), original['W'],
                                   atol=1.e-11, rtol=1.e-11)
    # (row, bias increment, multiplier of the centered output row).
    plans = {'base': (-1, 0., 0.), 'adaptive': (k, d, 0.),
             'height_only': (*edit.plan(geom, mixing=0.), 0.),
             'mass_only': (*edit.plan(geom, mixing=1.), 0.),
             'no_gate': (*edit.plan(geom, gate=False), 0.),
             'half': (k, d * .5, 0.), 'double': (k, d * 2., 0.),
             'reverse': (k, -d, 0.), 'fixed_bias': (k, (2.45 if scale > 5.25 else 2.) if k >= 0 else 0., 0.),
             'fixed_r15': (k, (2.45 if scale > 5.25 else 2.) if k >= 0 else 0., .05 if k >= 0 else 0.),
             'r15': (j, float(original['c'] - c[j]) if j >= 0 else 0., .05 if j >= 0 else 0.),
             'adaptive_contrast': (k, d, .05 if k >= 0 else 0.)}
    seed = int(hashlib.sha256(np.ascontiguousarray(W).tobytes()).hexdigest()[:16], 16)
    random = np.random.default_rng(seed)
    plans['random_row'] = (int(random.integers(len(W))) if k >= 0 else -1, d, 0.)
    return {'sha256': digest(path), 'plans': plans, 'height': h.tolist(),
            'mass': p.tolist(), 'scale': scale}


def sources():
    return {str(p.relative_to(ROOT)) if ROOT in p.parents and p.parent != HERE else p.name: digest(p)
            for p in [HERE / (f + '.py') for f in ('cohort', 'edit', 'freeze', 'evaluate', 'report')]
            + [HERE / 'protocol.md', R15, R15.parent.parent / 'plan' / 'solve.py',
               ROOT / 'lit_extension' / 'transfer.py', ROOT / 'lit_work' / 'public_repair.py']}


def main():
    out = Path(os.environ['STUDY_DIR']).resolve()
    dest = out / 'sealed.json'
    if dest.exists():
        raise FileExistsError(dest)
    inputs = sorted((out / 'open').glob('*.npz'))
    assert len(inputs) == 280
    table = {f.stem: decisions(f) for f in inputs}
    write(dest, {'programs': sources(), 'cohort': digest(out / 'cohort.json'), 'cases': table})
    print('sealed.json', digest(dest), flush=True)


if __name__ == '__main__':
    main()
