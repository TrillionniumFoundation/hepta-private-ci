"""Frozen finite-law READ observability; no sampling, training or model forward."""
import os
for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[name] = '1'
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time
import numpy as np
from scipy.linalg import qr

sys.set_int_max_str_digits(0)
ROOT = Path(__file__).resolve().parent
PROTOCOL = '67a2a7543b9091ce30c5c6fb2a9592079b9ee049999251e2cc7701b16f39eea7'
SOURCES = '3da6bd8dece4dc55190965f2f8cbd9dd5d00cf4c661be27db7e10924e81fa903'
REFERENCE = '776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def dot(a, b):
    return sum((x*y for x, y in zip(a, b)), F(0))


def inverse(a):
    n = len(a)
    aug = [list(row)+[F(i == j) for j in range(n)] for i, row in enumerate(a)]
    determinant = F(1)
    for j in range(n):
        pivot = next((i for i in range(j, n) if aug[i][j]), None)
        if pivot is None:
            raise ValueError('singular proposed minor')
        if pivot != j:
            aug[pivot], aug[j] = aug[j], aug[pivot]
            determinant = -determinant
        scale = aug[j][j]
        determinant *= scale
        aug[j] = [x/scale for x in aug[j]]
        for i in range(n):
            if i != j:
                c = aug[i][j]
                aug[i] = [x-c*y for x, y in zip(aug[i], aug[j])]
    return [row[n:] for row in aug], determinant


def pivot_columns(a):
    b, pivots = [list(row) for row in a], []
    for j in range(len(b[0])):
        row = len(pivots)
        p = next((i for i in range(row, len(b)) if b[i][j]), None)
        if p is None:
            continue
        b[p], b[row] = b[row], b[p]
        s = b[row][j]
        b[row] = [x/s for x in b[row]]
        for i in range(row+1, len(b)):
            c = b[i][j]
            b[i] = [x-c*y for x, y in zip(b[i], b[row])]
        pivots.append(j)
        if len(pivots) == len(b):
            break
    return pivots


def write(name, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+'\n').encode()
    (ROOT/name).write_bytes(raw)
    return {'bytes': len(raw), 'sha256': sha(raw)}


def main():
    wall, cpu = time.perf_counter(), time.process_time()
    assert sha((ROOT/'PROTOCOL.md').read_bytes()) == PROTOCOL
    assert sha((ROOT/'SOURCES.json').read_bytes()) == SOURCES
    frozen = json.loads((ROOT/'FROZEN.json').read_text())
    assert frozen['protocol_sha256'] == PROTOCOL and frozen['sources_sha256'] == SOURCES
    pins = json.loads((ROOT/'SOURCES.json').read_text())
    for item in pins['files']:
        raw = (ROOT/item['path']).read_bytes()
        assert sha(raw) == item['sha256'] and len(raw) == item['bytes']
    decoded = gzip.decompress((ROOT/'ENVIRONMENT_REFERENCE.json.gz').read_bytes())
    assert sha(decoded) == REFERENCE
    ref = json.loads(decoded)
    coordinates = [(-1+i/16) for i in range(1, 32)]+[-1., 1.]
    assert ref['coordinates'] == coordinates and coordinates[15] == 0
    n, one = 33, [F(1)]*33
    sign = [F(x > 0) for x in coordinates]
    assert sum(sign) == 16 and sign[15] == 0
    row_defects, entry_changes = [], []

    def normalize(matrix):
        out = []
        for row in matrix:
            exact = [F(float(x)) for x in row]
            total = sum(exact, F(0))
            assert total > 0 and min(exact) >= 0
            normalized = [x/total for x in exact]
            assert sum(normalized, F(0)) == 1
            row_defects.append(abs(total-1))
            entry_changes.extend(abs(a-b) for a, b in zip(exact, normalized))
            out.append(normalized)
        return out

    tables = {(x['drive'], x['dt']): normalize(x['matrix']) for x in ref['tables']}
    assert set(tables) == {(d,t) for t in (.25,.5,.75,1.5) for d in (-1,0,1)}
    confusion = normalize(ref['confusion'])
    short_keys = [(d,t) for t in (.25,.5) for d in (-1,0,1)]
    k = {key: [dot(row, sign) for row in p] for key, p in tables.items()}
    b = [one]+[k[key] for key in short_keys]
    a, contexts = [], []
    f = F(.08)
    contrasts = []
    for d, t in short_keys:
        for rho_word in (.65, .85):
            rho = F(rho_word)
            e0 = rho*confusion[0][1]+(1-rho)*confusion[1][1]
            beta = (2*rho-1)*(confusion[1][1]-confusion[0][1])
            assert (1-f)*beta != 0
            p1 = [e0+beta*x for x in k[d,t]]
            a.extend([[f/F(12)]*n, [(1-f)*(1-x)/12 for x in p1],
                      [(1-f)*x/12 for x in p1]])
            contexts.append({'drive':d, 'duration':t, 'reliability':rho_word})
            contrasts.append(float((1-f)*beta))
    assert min(min(row) for row in a) >= 0
    assert all(sum((row[i] for row in a), F(0)) == 1 for i in range(n))
    bf = np.array(b, dtype=float)
    _, _, order = qr(bf, mode='economic', pivoting=True)
    rows, cols = list(range(7)), [int(i) for i in order[:7]]
    selection = 'binary64 QR proposal, exact nonzero minor confirmation'
    try:
        inv, determinant = inverse([[b[i][j] for j in cols] for i in rows])
    except ValueError:
        rows = pivot_columns(list(map(list, zip(*b))))
        cols = pivot_columns([b[i] for i in rows])
        inv, determinant = inverse([[b[i][j] for j in cols] for i in rows])
        selection = 'exact left-to-right fallback'
    reduced = [b[i] for i in rows]
    nulls = []
    for j in range(n):
        if j in cols:
            continue
        v = [F(0)]*n
        v[j] = F(1)
        bj = [row[j] for row in reduced]
        for i, state in enumerate(cols):
            v[state] = -dot(inv[i], bj)
        assert all(dot(row, v) == 0 for row in b+a)
        nulls.append((j, v, sum(map(abs, v), F(0))))
    targets = [(f'table_d{d}_t{t}', 'stored_table', d, t, k[d,t], 0)
               for t in (.25,.5,.75,1.5) for d in (-1,0,1)]
    for d, t in short_keys:
        p = tables[d,t]
        denominator = math.lcm(*(x.denominator for row in p for x in row))
        integer = [[x.numerator*(denominator//x.denominator) for x in row] for row in p]
        nums = [int(x) for x in sign]
        for _ in range(6):
            nums = [sum(x*y for x, y in zip(row, nums)) for row in integer]
        total = denominator**6
        r = [F(x, total) for x in nums]
        targets.append((f'deadline6_d{d}_t{t}', 'six_boundary_schedule', d, t, r, total.bit_length()))
    cert = {'basis_rows':rows, 'basis_columns':cols, 'inverse_minor':[[str(x) for x in row] for row in inv],
            'minor_determinant':str(determinant), 'epsilon':'1/50', 'targets':[]}
    results, plus_arrays, minus_arrays, target_arrays = [], [], [], []
    for name, kind, d, t, r, bits in targets:
        values = [(dot(r,v), j, v, norm) for j, v, norm in nulls]
        member = all(value == 0 for value, _, _, _ in values)
        record = {'name':name, 'kind':kind, 'drive':d, 'duration':t, 'in_rowspan':member,
                  'common_denominator_bits':bits}
        proof = {'name':name, 'in_rowspan':member}
        if member:
            coeff = [sum((r[cols[l]]*inv[l][i] for l in range(len(cols))), F(0))
                     for i in range(len(rows))]
            assert all(sum((coeff[i]*reduced[i][j] for i in range(len(rows))), F(0)) == r[j]
                       for j in range(n))
            proof['row_coefficients'] = [str(x) for x in coeff]
            record['row_coefficient_l1'] = float(sum(map(abs, coeff), F(0)))
            plus = minus = [F(1, n)]*n
        else:
            value, j, v, norm = max(values, key=lambda item:(abs(item[0])/item[3], -item[1]))
            if value < 0:
                value, v = -value, [-x for x in v]
            eps = F(1,50)
            plus = [(1-eps)*2*max(x,0)/norm+eps/n for x in v]
            minus = [(1-eps)*2*max(-x,0)/norm+eps/n for x in v]
            gap = dot(r, [x-y for x,y in zip(plus,minus)])
            assert min(plus+minus) > 0 and sum(plus) == sum(minus) == 1
            assert gap == 2*(1-eps)*value/norm > 0
            assert all(dot(row, plus) == dot(row, minus) for row in a)
            proof.update({'witness_state':j, 'sparse_null_vector':[[i,str(x)] for i,x in enumerate(v) if x],
                          'task_gap':str(gap)})
            record.update({'witness_state':j, 'task_gap':float(gap), 'plus_expectation':float(dot(r,plus)),
                           'minus_expectation':float(dot(r,minus)), 'minimum_belief_mass':float(min(plus+minus)),
                           'floating_observation_residual':float(np.max(np.abs(np.array(a,dtype=float) @
                                                                        np.array([float(x-y) for x,y in zip(plus,minus)]))))})
        cert['targets'].append(proof)
        results.append(record)
        plus_arrays.append(list(map(float, plus)))
        minus_arrays.append(list(map(float, minus)))
        target_arrays.append(list(map(float, r)))
    assert all(x['in_rowspan'] for x in results[:6])
    certificate_file = write('CERTIFICATES.json', cert)
    np.savez_compressed(ROOT/'arrays.npz', A=np.array(a,dtype=float), B=bf,
                        targets=np.array(target_arrays), p_plus=np.array(plus_arrays), p_minus=np.array(minus_arrays))
    singular = np.linalg.svd(bf, compute_uv=False)
    report = {'schema':'fit53-controlled-read-observability-v1', 'protocol_sha256':PROTOCOL,
              'sources_sha256':SOURCES, 'reference_decoded_sha256':REFERENCE,
              'study_sha256':sha(Path(__file__).read_bytes()), 'python':platform.python_version(),
              'rank_B_exact':len(rows), 'B_singular_values':singular.tolist(),
              'B_condition_number':float(singular[0]/singular[-1]), 'basis_selection':selection,
              'contexts':contexts, 'successful_READ_contrasts':contrasts,
              'raw_max_row_defect':float(max(row_defects)), 'normalization_max_entry_change':float(max(entry_changes)),
              'coordinates_zero_nonpositive':True, 'exact_stochastic_and_certificate_checks_pass':True,
              'certificate_file':certificate_file, 'arrays_sha256':sha((ROOT/'arrays.npz').read_bytes()),
              'targets':results, 'wall_seconds':time.perf_counter()-wall, 'cpu_seconds':time.process_time()-cpu,
              'new_samples':0, 'model_forwards':0, 'training_calls':0, 'owner_calls':0,
              'claim_scope':'all simplex beliefs under 12 controlled single READ laws, not actual reachable TRAIN histories'}
    write('RESULTS.json', report)
    print(json.dumps({k:report[k] for k in ('rank_B_exact','B_condition_number','wall_seconds','cpu_seconds')},indent=2))
    print(json.dumps(results,indent=2))


if __name__ == '__main__':
    main()
