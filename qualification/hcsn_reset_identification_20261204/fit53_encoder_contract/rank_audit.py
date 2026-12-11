"""Pure fixed-parameter algebra, with no neural forward or data generation."""
import os
for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[name] = '1'
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import numpy as np

ROOT = Path(__file__).resolve().parent
P = 2147483647
PROTOCOL = 'cc30dc1373698b702e3c77ca1b6162c35788767c82d374ba444172111214bfca'
SOURCES = '7bad5db3f93c5584be15795be4ff497522c878b089a8c1a6037cc6f1d0758755'
MODEL = '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'


def sha(value):
    return hashlib.sha256(value).hexdigest()


def write(name, value):
    raw = (json.dumps(value,indent=2,allow_nan=False)+'\n').encode()
    (ROOT/name).write_bytes(raw)
    return {'bytes':len(raw),'sha256':sha(raw)}


def reduced(value):
    denominator = value.denominator
    assert denominator > 0 and denominator & (denominator-1) == 0
    return (value.numerator % P)*pow(denominator % P,-1,P) % P


def pivots(matrix):
    a = [row.copy() for row in matrix]
    row_ids, columns, used = list(range(len(a))), [], 0
    for j in range(len(a[0])):
        chosen = next((i for i in range(used,len(a)) if a[i][j]),None)
        if chosen is None:
            continue
        a[used],a[chosen] = a[chosen],a[used]
        row_ids[used],row_ids[chosen] = row_ids[chosen],row_ids[used]
        scale = pow(a[used][j],-1,P)
        a[used] = [x*scale % P for x in a[used]]
        for i in range(used+1,len(a)):
            c = a[i][j]
            a[i] = [(x-c*y) % P for x,y in zip(a[i],a[used])]
        columns.append(j)
        used += 1
        if used == len(a):
            break
    return row_ids[:used],columns


def inverse_minor(matrix):
    n = len(matrix)
    a = [list(row)+[int(i==j) for j in range(n)] for i,row in enumerate(matrix)]
    determinant = 1
    for j in range(n):
        chosen = next(i for i in range(j,n) if a[i][j])
        if chosen != j:
            a[j],a[chosen] = a[chosen],a[j]
            determinant = -determinant % P
        determinant = determinant*a[j][j] % P
        scale = pow(a[j][j],-1,P)
        a[j] = [x*scale % P for x in a[j]]
        for i in range(n):
            if i == j:
                continue
            c = a[i][j]
            a[i] = [(x-c*y) % P for x,y in zip(a[i],a[j])]
    assert determinant != 0
    return [row[n:] for row in a],determinant


def main():
    started,cpu = time.perf_counter(),time.process_time()
    assert sha((ROOT/'PROTOCOL.md').read_bytes()) == PROTOCOL
    assert sha((ROOT/'SOURCES.json').read_bytes()) == SOURCES
    seal = json.loads((ROOT/'FROZEN.json').read_text())
    assert seal['protocol_sha256'] == PROTOCOL and seal['sources_sha256'] == SOURCES and seal['fixed_prime'] == P
    for item in json.loads((ROOT/'SOURCES.json').read_text())['files']:
        raw = (ROOT/item['path']).read_bytes()
        assert len(raw) == item['bytes'] and sha(raw) == item['sha256']
    decoded = gzip.decompress((ROOT/'TRAINED_MODEL.json.gz').read_bytes())
    assert len(decoded) == 384440 and sha(decoded) == MODEL
    model = json.loads(decoded)
    assert model['head_dimensions'] == [85,48,4] and model['public_dimensions'] == 43
    assert model['core']['kind'] == 'full_distribution_ctmc'
    w = model['network']['w1']
    assert len(w) == 48 and all(len(row) == 85 for row in w)
    assert len(model['network']['b1']) == 48 and len(model['network']['w2']) == 4
    exponent = 31
    assert all(exponent % d for d in range(2,math.isqrt(exponent)+1))
    ll = [4]
    for _ in range(exponent-2):
        ll.append((ll[-1]**2-2) % P)
    assert P == 2**exponent-1 and ll[-1] == 0
    mass = [[F(value) for value in row[43:76]] for row in w]
    bank = [[F(value) for value in row[76:85]] for row in w]
    blocks = {'C_simplex':[[row[j]-row[32] for j in range(32)]+b for row,b in zip(mass,bank)],
              'N_full_mass':[row+b for row,b in zip(mass,bank)],'W_bank':bank}
    certificates = {'prime':P,'prime_exponent':exponent,'lucas_lehmer_sequence':ll,'blocks':{}}
    summary = {}
    for name,exact in blocks.items():
        modular = [[reduced(x) for x in row] for row in exact]
        rows,cols = pivots(modular)
        minor = [[modular[i][j] for j in cols] for i in rows]
        inv,determinant = inverse_minor(minor)
        full = len(cols) == len(exact[0])
        certificates['blocks'][name] = {'shape':[len(exact),len(exact[0])],
            'rank_mod_p':len(cols),'full_column_rank_certified':full,'row_indices':rows,
            'column_indices':cols,'minor_mod_p':minor,'inverse_minor_mod_p':inv,'determinant_mod_p':determinant}
        floating = np.array(exact,dtype=float)
        singular = np.linalg.svd(floating,compute_uv=False)
        rounding = max(abs(F(float(x))-x) for row in exact for x in row)
        summary[name] = {'shape':[len(exact),len(exact[0])],'rank_mod_p':len(cols),
            'full_rational_column_rank_certified':full,'status':'certified' if full else 'unresolved',
            'determinant_mod_p':determinant,'singular_values_f64':singular.tolist(),
            'condition_number_f64_diagnostic':float(singular[0]/singular[-1]),
            'maximum_exact_to_f64_entry_rounding':float(rounding)}
    certificate_file = write('RANK_CERTIFICATES.json',certificates)
    result = {'schema':'fit53-fixed-encoder-parameter-rank-v1','protocol_sha256':PROTOCOL,
        'sources_sha256':SOURCES,'model_sha256':MODEL,'source_sha256':sha(Path(__file__).read_bytes()),
        'prime':P,'prime_lucas_lehmer_pass':True,'blocks':summary,'certificate_file':certificate_file,
        'calls':{'model_forward':0,'training':0,'owner':0,'new_observations':0,'blind_reads':0},
        'wall_seconds':time.perf_counter()-started,'cpu_seconds':time.process_time()-cpu,
        'scope':'fixed public vector; original weights; exact rational preactivation and real tanh; not F64 saturation or linear-Q expressivity'}
    write('RANK_RESULTS.json',result)
    print(json.dumps({name:{k:r[k] for k in ('shape','rank_mod_p','status','determinant_mod_p','condition_number_f64_diagnostic')}
                      for name,r in summary.items()},indent=2))
    print('wall_seconds',result['wall_seconds'])


if __name__ == '__main__':
    main()
