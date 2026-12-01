"""Construct and exactly verify a captured charge-difference rank witness."""
from collections import defaultdict
from fractions import Fraction as F
import gzip
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import time
import zipfile

import numpy as np

P1 = 2**61-1
P2 = 2**31-1
ARCHIVE_SHA = '5466a067bad6f75bbbf8e877461b56632fbcaffe6fa2af9dd3248842428e2dca'


def key(state):
    future = dict(state)
    del future['charges']
    return json.dumps(future, sort_keys=True, separators=(',', ':'))


def mod_float(value, prime):
    num, den = float(value).as_integer_ratio()
    return num % prime * pow(den, prime-2, prime) % prime


def mod_rank(rows, prime):
    rows = [r[:] for r in rows]
    rank = 0
    for col in range(48):
        pivot = next((i for i in range(rank, len(rows)) if rows[i][col] % prime), None)
        if pivot is None:
            continue
        rows[rank], rows[pivot] = rows[pivot], rows[rank]
        inv = pow(rows[rank][col] % prime, prime-2, prime)
        for i in range(rank+1, len(rows)):
            ratio = rows[i][col] * inv % prime
            for j in range(col, 48):
                rows[i][j] = (rows[i][j]-ratio*rows[rank][j]) % prime
        rank += 1
    return rank


def bareiss(matrix):
    a = [r[:] for r in matrix]
    previous, sign = 1, 1
    for k in range(len(a)-1):
        pivot = next((i for i in range(k, len(a)) if a[i][k]), None)
        if pivot is None:
            return 0
        if pivot != k:
            a[k], a[pivot] = a[pivot], a[k]
            sign = -sign
        value = a[k][k]
        for i in range(k+1, len(a)):
            for j in range(k+1, len(a)):
                numerator = value*a[i][j]-a[i][k]*a[k][j]
                assert numerator % previous == 0
                a[i][j] = numerator//previous
            a[i][k] = 0
        previous = value
    return sign*a[-1][-1]


def run(archive, output):
    started = time.process_time()
    output.mkdir(exist_ok=False)
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == ARCHIVE_SHA
    basis, witnesses = {}, []
    considered = 0
    with zipfile.ZipFile(archive) as z:
        for ordinal in range(128):
            prefix = f'repair/confirmation/world_{ordinal:03}/'
            graph = json.loads(gzip.decompress(z.read(prefix+'graph.private.json.gz')))
            with np.load(BytesIO(z.read(prefix+'arrays.private.npz')), allow_pickle=False) as a:
                hidden = a['hidden'][:, :48].copy()
            groups = defaultdict(list)
            for i, state in enumerate(graph['states']):
                groups[key(state)].append(i)
            for members in groups.values():
                if max(graph['states'][i]['charges'] for i in members)-min(graph['states'][i]['charges'] for i in members) <= 1e-12:
                    continue
                anchor = members[0]
                for other in members[1:]:
                    if graph['states'][anchor]['charges'] == graph['states'][other]['charges']:
                        continue
                    row = [(mod_float(b, P1)-mod_float(a, P1)) % P1 for a, b in zip(hidden[anchor], hidden[other])]
                    considered += 1
                    for pivot, existing in sorted(basis.items()):
                        factor = row[pivot]
                        row = [(v-factor*w) % P1 for v, w in zip(row, existing)]
                    pivot = next((j for j, value in enumerate(row) if value), None)
                    if pivot is not None:
                        inv = pow(row[pivot], P1-2, P1)
                        basis[pivot] = [v*inv % P1 for v in row]
                        witnesses.append({'ordinal': ordinal, 'anchor': anchor, 'other': other})
                    if len(basis) == 48:
                        break
                if len(basis) == 48:
                    break
            if len(basis) == 48:
                break
        pairs, exact_rows, scales = [], [], []
        for witness in witnesses:
            prefix = f"repair/confirmation/world_{witness['ordinal']:03}/"
            graph = json.loads(gzip.decompress(z.read(prefix+'graph.private.json.gz')))
            with np.load(BytesIO(z.read(prefix+'arrays.private.npz')), allow_pickle=False) as a:
                left = a['hidden'][witness['anchor'], :48].copy()
                right = a['hidden'][witness['other'], :48].copy()
            assert key(graph['states'][witness['anchor']]) == key(graph['states'][witness['other']])
            assert graph['states'][witness['anchor']]['charges'] != graph['states'][witness['other']]['charges']
            exact = [F(float(b))-F(float(a)) for a, b in zip(left, right)]
            denominator = max(v.denominator for v in exact)
            assert denominator & (denominator-1) == 0
            integer_row = [int(v*denominator) for v in exact]
            assert all(F(n, denominator) == v for n, v in zip(integer_row, exact))
            exact_rows.append(integer_row)
            scales.append(denominator)
            pairs.append((left, right))
    rank1 = mod_rank([[int(x) % P1 for x in row] for row in exact_rows], P1)
    rank2 = mod_rank([[int(x) % P2 for x in row] for row in exact_rows], P2)
    determinant = bareiss(exact_rows) if len(witnesses) == 48 else None
    if len(basis) == 48:
        assert rank1 == 48 and determinant != 0
    np.savez_compressed(output/'WITNESS.private.npz', pairs=np.asarray(pairs))
    private = {'witnesses': witnesses, 'row_denominators': [str(v) for v in scales],
               'scaled_integer_matrix': [[str(v) for v in row] for row in exact_rows],
               'exact_scaled_determinant': str(determinant)}
    (output/'CERTIFICATE.private.json').write_text(json.dumps(private, indent=2)+'\n')
    result = {'status': 'EXACT_CAPTURED_CHARGE_DIFFERENCE_RANK_CERTIFIED', 'rank_mod_2p61_minus1': rank1,
              'rank_mod_2p31_minus1': rank2, 'witness_rows': len(witnesses), 'difference_rows_considered': considered,
              'worlds_in_witness': len({r['ordinal'] for r in witnesses}),
              'exact_Bareiss_determinant_nonzero': determinant is not None and determinant != 0,
              'scaled_determinant_bits': abs(determinant).bit_length() if determinant is not None else None,
              'scaled_determinant_utf8_sha256': hashlib.sha256(str(determinant).encode()).hexdigest(),
              'archive_sha256': ARCHIVE_SHA, 'witness_npz_sha256': hashlib.sha256((output/'WITNESS.private.npz').read_bytes()).hexdigest(),
              'exact_affine_logit_nullspace_dimension': 48-rank1,
              'claim': 'Exact affine-logit invariance on the captured pairs forces all 48 hidden coefficients to zero if rank48; bias remains free',
              'not_claimed': ['same rounded sigmoid outputs impossible', 'same argmax impossible', 'changed body impossible', 'market validity', 'different numerical H kernels certified'],
              'new_worlds': 0, 'training_steps': 0, 'new_cloud512_used': False,
              'cpu_seconds': time.process_time()-started}
    (output/'RESULT.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    run(*(Path(x) for x in sys.argv[1:]))
