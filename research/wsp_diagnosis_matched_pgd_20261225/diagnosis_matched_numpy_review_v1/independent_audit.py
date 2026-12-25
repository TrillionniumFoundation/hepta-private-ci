"""Independent integer/Fraction audit; no optimizer, model, or core import."""
from fractions import Fraction
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import math
import time
import sys
import numpy as np


def f(x):
    return x if isinstance(x, Fraction) else Fraction.from_float(float(x))


def q(x):
    return Fraction(int(x['numerator']), int(x['denominator']))


def portable(x):
    if isinstance(x, Fraction):
        return {'numerator': str(x.numerator), 'denominator': str(x.denominator)}
    if isinstance(x, dict):
        return {k: portable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [portable(v) for v in x]
    return x


def lift(a):
    a = np.asarray(a)
    ratios = [f(x) for x in a.flat]
    d = max((x.denominator for x in ratios), default=1)
    assert all(d % x.denominator == 0 for x in ratios)
    z = [x.numerator * (d // x.denominator) for x in ratios]
    return np.array(z, dtype=object).reshape(a.shape), d


def norm2(a):
    return sum(f(x)**2 for x in np.asarray(a).flat)


def raw_loss(H, T, selected, rows):
    D = np.full((T.shape[1], H.shape[1]), Fraction(0), dtype=object)
    for i, row in enumerate(rows):
        D[row] = [f(x) for x in selected[i]]
    h, hd = lift(H)
    d, dd = lift(D)
    t, td = lift(T)
    residual = (h @ d.T) * td - t * (hd * dd)
    return Fraction(sum(int(x)**2 for x in residual.flat), 2 * len(H) * (hd * dd * td)**2)


def statistics(H, T):
    h, hd = lift(H)
    t, td = lift(T)
    G = [[Fraction(int(x), len(H) * hd**2) for x in row] for row in h.T @ h]
    N = [[Fraction(int(x), len(H) * hd * td) for x in row] for row in t.T @ h]
    return G, N


def lower_bound(H, T, G, N, D, rows, mu, radius2):
    mu = f(mu)
    residual2 = Fraction(0)
    for a, row in zip(D, rows):
        a = [f(x) for x in a]
        for j in range(H.shape[1]):
            r = sum(a[i] * G[i][j] for i in range(H.shape[1])) + mu * a[j] - N[row][j]
            residual2 += r*r
    return raw_loss(H, T, D, rows) + mu * (norm2(D) - radius2)/2 - residual2/(2*mu)


def main():
    start = time.process_time()
    wall = time.perf_counter()
    program, inputs, results, output = map(Path, sys.argv[1:])
    assert not output.exists()
    protocol = json.loads((program/'PROTOCOL.json').read_text())
    structural = json.loads((program/'PUBLIC_CHECKPOINT_STRUCTURAL_AUDIT.json').read_text())
    tensors = {x['id']: {y['key']: y['tensor_bytes_sha256'] for y in x['tensors']} for x in structural['cases']}
    receipt = json.loads((results/'RUN_RECEIPT.json').read_text())
    assert receipt['completed'] and receipt['completed_real_updates'] == 6144
    assert receipt['completed_synthetic_updates'] == 128 and receipt['new_model_calls'] == 0
    records = []
    for pin in protocol['cases']:
        case = pin['case']
        with np.load(inputs/case/'COMMON_REPAIR_INPUTS.npz', allow_pickle=False) as bank:
            H, T, W = bank['H'], bank['T'], bank['source_weight']
        assert hashlib.sha256(H.tobytes()).hexdigest() == pin['H_F32_SHA256']
        assert hashlib.sha256(T.tobytes()).hexdigest() == pin['T_F64_SHA256']
        G, N = statistics(H, T)
        R = f(pin['radius']['radius'])
        cap2 = norm2(W)/40000
        assert cap2 == q(pin['radius']['physical_cap2_exact'])
        for domain, rows in [('full', tuple(range(10))), ('row', (pin['diagnosed_row'],))]:
            name = domain+'_NumPy_PGD'
            meta = json.loads((results/case/(name+'.json')).read_text())
            old = json.loads((inputs/case/(domain+'_direct.json')).read_text())
            with np.load(results/case/(name+'.npz'), allow_pickle=False) as bank:
                D, edited = bank['continuous_delta'], bank['classifier_weight']
            with np.load(inputs/case/(domain+'_direct.npz'), allow_pickle=False) as bank:
                Q, direct = bank['continuous_delta'], bank['classifier_weight']
            n2 = norm2(D)
            assert (R*(1-Fraction(1,2**34)))**2 <= n2 <= R**2
            objective = raw_loss(H,T,D,rows)
            lower = lower_bound(H,T,G,N,Q,rows,old['fit']['mu'],R**2)
            physical = lower_bound(H,T,G,N,Q,rows,old['fit']['mu'],cap2)
            assert objective == q(meta['continuous_J_exact'])
            assert lower == q(meta['continuous_LB_exact']) == q(old['continuous_LB_exact'])
            assert objective >= lower and objective-lower == q(meta['continuous_gap_exact'])
            expected = W.copy()
            expected[list(rows)] = (W[list(rows)].astype(np.float64)+D).astype(np.float32)
            assert expected.tobytes() == edited.tobytes()
            effective = [[f(edited[r,j])-f(W[r,j]) for j in range(W.shape[1])] for r in rows]
            stored = raw_loss(H,T,effective,rows)
            assert norm2(effective) <= cap2 and stored == q(meta['stored_F32_J_exact'])
            assert stored >= physical and physical == q(meta['physical_cap_LB_exact'])
            checks = {}
            with np.load(results/case/(name+'_full_state.npz'), allow_pickle=False) as state:
                assert set(state.files) == set(tensors[case])
                for key in state.files:
                    value = state[key]
                    if key == 'classifier.weight':
                        assert value.tobytes() == edited.tobytes()
                        checks[key] = value.tobytes() == direct.tobytes()
                    else:
                        assert hashlib.sha256(value.tobytes()).hexdigest() == tensors[case][key]
                        checks[key] = True
            same = all(checks.values())
            assert same == meta['full_model_tensor_byte_gate']['all_four_tensor_bytes_equal_to_same_domain_direct']
            assert meta['fit']['actual_updates'] == 1024 and meta['fit']['Torch_updates'] == 0
            records.append({'case':case,'domain':domain,'raw_residual_exact_loss':objective,
                            'independent_exact_lower_bound':lower,'exact_gap':objective-lower,
                            'exact_gap_float':float(objective-lower),'continuous_norm2':n2,
                            'stored_effective_norm2':norm2(effective),'stored_exact_loss':stored,
                            'physical_lower_bound':physical,'all_four_tensor_bytes_equal':same,
                            'per_tensor_equal':checks,'distance_to_retained_direct':math.sqrt(float(norm2(D-Q))),
                            'source_bias_and_features_unchanged':True,'actual_updates':1024})
    result = {'schema':'hepta.wsp.numpy_pgd.independent_exact_audit.v1',
              'at_utc':datetime.now(timezone.utc).isoformat(),'passed':True,
              'method':'Raw residual integer arithmetic plus independently rebuilt exact Gram and residual-corrected dual bound; no matched_core import',
              'records':records,'candidate_count':len(records),'new_optimizer_updates':0,
              'new_model_calls':0,'new_direct_solves':0,'new_test_label_reads':0,
              'CPU_seconds':time.process_time()-start,'wall_seconds':time.perf_counter()-wall}
    output.write_text(json.dumps(portable(result),indent=2,allow_nan=False)+'\n')
    print(json.dumps({'passed':True,'candidates':len(records),
                      'same_full_tensor_bytes':sum(x['all_four_tensor_bytes_equal'] for x in records),
                      'gaps':[x['exact_gap_float'] for x in records],
                      'CPU_seconds':result['CPU_seconds'],'wall_seconds':result['wall_seconds'],
                      'SHA256':hashlib.sha256(output.read_bytes()).hexdigest()}))


if __name__ == '__main__':
    main()
