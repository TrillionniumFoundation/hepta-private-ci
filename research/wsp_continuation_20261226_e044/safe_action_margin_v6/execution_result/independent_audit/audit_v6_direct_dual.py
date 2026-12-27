"""Independent integer-dyadic primal/dual audit, without optimizer imports."""
from fractions import Fraction as F
from pathlib import Path
import ast, gzip, hashlib, io, json, math, os, resource, signal, struct, time, zipfile

ROOT = Path('/dev/shm/e044_r26/neuron_v6_complete/artifacts')
OUT = Path(__file__).parent / 'v6_direct_dual_q1.json'
LAM, R = F(1, 65536), F(708199901541993, 1125899906842624)

def need(x, message):
    if not x:
        raise ValueError(message)

def pin(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}

def head(model):
    n = model['network']
    return [F(x) for i in range(3) for x in [*n['w2'][i], n['b2'][i]]]

def npy(raw):
    need(raw[:8] == b'\x93NUMPY\x01\x00', 'frozen NPY1 format')
    size = struct.unpack('<H', raw[8:10])[0]
    need(size <= 2048, 'bounded literal header')
    h = ast.literal_eval(raw[10:10+size].decode('latin1'))
    need(h['descr'] == '<f8' and h['fortran_order'] is False, 'F64 C-order input')
    shape = h['shape']
    need(len(shape) in (1, 2) and all(type(v) is int and 0 <= v <= 6000 for v in shape), 'bounded shape')
    count = math.prod(shape)
    need(len(raw) == 10 + size + count * 8, 'exact input length')
    values = struct.unpack('<' + 'd' * count, raw[10+size:])
    need(all(math.isfinite(x) for x in values), 'finite coefficients')
    return shape, values

def main():
    os.nice(19)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (25, 26))
    resource.setrlimit(resource.RLIMIT_AS, (384 * 1024**2,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('35s audit ceiling')))
    signal.alarm(35)
    cpu, wall = time.process_time(), time.monotonic()
    matrix = (ROOT / 'MARGIN_PROBLEMS.private.npz').read_bytes()
    need(pin(matrix) == {'bytes': 1799753, 'sha256': 'fa15d5c26bcc6cfa2c747e220eb20be58637cdfc2c58b9b5e0bcbf7ff8e4ebcc'}, 'original matrix pin')
    arrays = {}
    with zipfile.ZipFile(io.BytesIO(matrix)) as z:
        need(len(z.namelist()) == len(set(z.namelist())) == 12, 'original12 NPZ members')
        for suffix in ('safety', 'wait', 'read', 'terminal'):
            sa, aa = npy(z.read('A_' + suffix + '.npy'))
            sb, bb = npy(z.read('b_' + suffix + '.npy'))
            need(sa == (len(bb), 147) and sb == (len(bb),), '147-column problem')
            rows = [[(j, *v.as_integer_ratio()) for j, v in enumerate(aa[i*147:(i+1)*147]) if v != 0]
                    for i in range(len(bb))]
            arrays[suffix] = (rows, [x.as_integer_ratio() for x in bb])
    D = max([q for rows, b in arrays.values() for row in rows for _, _, q in row]
            + [q for rows, b in arrays.values() for _, q in b])
    need(D > 0 and D & (D - 1) == 0, 'dyadic coefficient denominator')
    scaled = {}
    for suffix, (rows, b) in arrays.items():
        scaled[suffix] = ([[(j, n * (D // q)) for j, n, q in row] for row in rows],
                          [n * (D // q) for n, q in b])
    del arrays
    original_raw = (ROOT / 'MODEL.private.json.gz').read_bytes()
    need(pin(original_raw)['sha256'] == '5eb60cd9e3199b635e73f720cd9aa96d68ff0f1dec38460e14904f98aaca76e5', 'original model')
    original, results = head(json.loads(gzip.decompress(original_raw))), {}
    for suffix in ('wait', 'read', 'terminal'):
        label = 'direct_' + suffix
        fit_raw = (ROOT / ('FIT_' + label + '.json')).read_bytes()
        fit = json.loads(fit_raw)
        saved_raw = (ROOT / fit['candidate']['file']).read_bytes()
        need(pin(saved_raw) == fit['candidate']['identity'], 'saved candidate pin')
        x = [b - a for a, b in zip(original, head(json.loads(gzip.decompress(saved_raw))))]
        X = max(v.denominator for v in x)
        need(X & (X - 1) == 0, 'saved-difference denominator')
        xi = [v.numerator * (X // v.denominator) for v in x]
        a0, b0 = scaled['safety']; a1, b1 = scaled[suffix]
        rows, offsets = a0 + a1, b0 + b1
        need(len(rows) == len(offsets) == 5742, '5742 constraints')
        residuals = [max(0, b * X - sum(c * xi[j] for j, c in row)) for row, b in zip(rows, offsets)]
        aty = [0] * 147
        for row, y in zip(rows, residuals):
            if y:
                for j, c in row:
                    aty[j] += c * y
        norm2 = F(sum(v*v for v in xi), X*X)
        y2 = F(sum(v*v for v in residuals), D*D*X*X)
        bty = F(sum(b*y for b, y in zip(offsets, residuals)), D*D*X)
        aty2 = F(sum(v*v for v in aty), D**4 * X*X)
        tau = F(fit['realized_certificate']['mu'])
        need(tau == 0 and norm2 <= R*R, 'original feasible interior dual')
        primal = LAM * norm2 / 2 + y2 / 2
        dual = bty - y2 / 2 - aty2 / (2 * (LAM + tau)) - tau * R*R / 2
        gap = primal - dual
        gradient2 = sum(((LAM + tau) * F(v, X) - F(a, D*D*X))**2 for v, a in zip(xi, aty))
        need(gap >= 0 and gap == gradient2 / (2 * LAM), 'Fenchel and stationarity equality')
        active = [i for i, value in enumerate(residuals) if value]
        expected = fit['realized_certificate']
        for key, value in {'objective': primal, 'lower_bound': dual, 'gap_upper_bound': gap,
                           'norm_squared': norm2, 'radius_squared': R*R,
                           'stationarity_residual_squared': gradient2}.items():
            need(value == F(expected[key]), 'exact original fraction: ' + label + ':' + key)
        need(len(active) == expected['active_hinges'], 'exact active count')
        results[label] = {'fit': pin(fit_raw), 'saved_candidate': pin(saved_raw), 'constraints': len(rows),
                          'active_indices': active, 'active_y_exact': [str(F(residuals[i], D*X)) for i in active],
                          'primal': str(primal), 'dual': str(dual), 'gap': str(gap),
                          'gap_float_for_display_only': float(gap), 'tau': str(tau),
                          'saved_norm_squared': str(norm2), 'all_original_exact_fractions_equal': True}
    result = {'schema': 'hepta-v6-independent-integer-dyadic-dual-audit.v1', 'passed': True,
              'matrix': pin(matrix), 'original_model': pin(original_raw), 'ridge': str(LAM), 'radius': str(R),
              'coefficient_common_denominator': str(D), 'candidates': results, 'checkpoint_reads': 4,
              'new_Actor_calls': 0, 'new_worlds': 0, 'new_fits': 0, 'optimizer_imports': 0,
              'NumPy_imports': 0, 'new_native_calls': 0, 'CPU_seconds': time.process_time() - cpu,
              'wall_seconds': time.monotonic() - wall, 'max_RSS_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              'scope': 'frozen finite coefficient surrogate only; no NDU or statistical improvement claim'}
    with OUT.open('x') as f:
        f.write(json.dumps(result, sort_keys=True, indent=2) + '\n')
    signal.alarm(0)
    print(json.dumps({'passed': True, 'receipt': str(OUT), 'identity': pin(OUT.read_bytes()),
                      'CPU_seconds': result['CPU_seconds'], 'gaps': {k: v['gap_float_for_display_only'] for k, v in results.items()}}))

if __name__ == '__main__':
    main()
