"""Independent exact checker: explicit emissions and rational backward recursion."""
from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np

sys.set_int_max_str_digits(0)
root = Path(__file__).resolve().parent
started, cpu = time.perf_counter(), time.process_time()
digest = lambda raw: hashlib.sha256(raw).hexdigest()
protocol_sha = '67a2a7543b9091ce30c5c6fb2a9592079b9ee049999251e2cc7701b16f39eea7'
source_sha = '3da6bd8dece4dc55190965f2f8cbd9dd5d00cf4c661be27db7e10924e81fa903'
reference_sha = '776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7'
assert digest((root/'PROTOCOL.md').read_bytes()) == protocol_sha
assert digest((root/'SOURCES.json').read_bytes()) == source_sha
seal = json.loads((root/'FROZEN.json').read_text())
assert seal['protocol_sha256'] == protocol_sha and seal['sources_sha256'] == source_sha
for entry in json.loads((root/'SOURCES.json').read_text())['files']:
    raw = (root/entry['path']).read_bytes()
    assert len(raw) == entry['bytes'] and digest(raw) == entry['sha256']
    assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest() == entry['git_blob_sha1']
decoded = gzip.decompress((root/'ENVIRONMENT_REFERENCE.json.gz').read_bytes())
assert len(decoded) == 435016 and digest(decoded) == reference_sha
ref = json.loads(decoded)
result = json.loads((root/'RESULTS.json').read_text())
certificate_bytes = (root/'CERTIFICATES.json').read_bytes()
assert digest(certificate_bytes) == result['certificate_file']['sha256']
cert = json.loads(certificate_bytes)
assert digest((root/'study.py').read_bytes()) == result['study_sha256']
assert digest((root/'arrays.npz').read_bytes()) == result['arrays_sha256']
arrays = np.load(root/'arrays.npz')
assert ref['coordinates'] == [i/16 for i in range(-15,16)]+[-1.,1.]
positive = [int(x > 0) for x in ref['coordinates']]
assert positive[15] == 0 and positive[31:] == [0,1] and sum(positive) == 16


def normalized(matrix):
    answer = []
    for row in matrix:
        raw = [Fraction.from_float(x) for x in row]
        total = sum(raw)
        assert min(raw) >= 0 and total > 0
        values = [v/total for v in raw]
        assert sum(values) == 1
        answer.append(values)
    return answer


def expectation(row, values):
    return sum((a*b for a,b in zip(row,values)), Fraction(0))


operators = {(item['drive'],item['dt']):normalized(item['matrix']) for item in ref['tables']}
decoder = normalized(ref['confusion'])
keys = [(d,t) for t in (.25,.5) for d in (-1,0,1)]
assert set(operators) == {(d,t) for t in (.25,.5,.75,1.5) for d in (-1,0,1)}
endpoint = {key:[expectation(row,positive) for row in matrix] for key,matrix in operators.items()}
basis = [[Fraction(1)]*33]+[endpoint[key] for key in keys]
observation = []
failure = Fraction.from_float(.08)
for key in keys:
    for reliability in (.65,.85):
        rho = Fraction.from_float(reliability)
        noise = [[rho,1-rho],[1-rho,rho]]
        emissions = [[sum(noise[label][z]*decoder[z][y] for z in (0,1)) for y in (0,1)]
                     for label in positive]
        prob = [[sum(operators[key][i][j]*emissions[j][y] for j in range(33))
                 for i in range(33)] for y in (0,1)]
        observation.extend([[failure/12]*33]+[[(1-failure)*v/12 for v in row] for row in prob])
assert all(sum(row[i] for row in observation) == 1 for i in range(33))
assert min(min(row) for row in observation) >= 0
assert np.array_equal(np.array(observation,dtype=float),arrays['A'])
assert np.array_equal(np.array(basis,dtype=float),arrays['B'])
rows, cols = cert['basis_rows'], cert['basis_columns']
inv = [[Fraction(x) for x in row] for row in cert['inverse_minor']]
minor = [[basis[i][j] for j in cols] for i in rows]
for i in range(len(rows)):
    for j in range(len(rows)):
        assert sum(minor[i][k]*inv[k][j] for k in range(len(rows))) == int(i == j)
assert len(rows) == len(cols) == 7 == result['rank_B_exact']
assert Fraction(cert['minor_determinant']) != 0
expected_names = [f'table_d{d}_t{t}' for t in (.25,.5,.75,1.5) for d in (-1,0,1)]
expected_names += [f'deadline6_d{d}_t{t}' for d,t in keys]
assert [row['name'] for row in result['targets']] == expected_names
assert [row['name'] for row in cert['targets']] == expected_names
checked, min_gap = [], None
for number, (record, proof) in enumerate(zip(result['targets'],cert['targets'])):
    key = record['drive'], record['duration']
    r = endpoint[key]
    if record['kind'] == 'six_boundary_schedule':
        r = list(map(Fraction,positive))
        for _ in range(6):
            r = [expectation(row,r) for row in operators[key]]
    assert np.array_equal(np.array(r,dtype=float),arrays['targets'][number])
    assert proof['in_rowspan'] == record['in_rowspan']
    if proof['in_rowspan']:
        weights = list(map(Fraction,proof['row_coefficients']))
        assert all(sum(weights[k]*basis[rows[k]][j] for k in range(len(rows))) == r[j] for j in range(33))
    else:
        v = [Fraction(0)]*33
        for i,value in proof['sparse_null_vector']:
            v[i] = Fraction(value)
        assert sum(v) == 0 and all(expectation(row,v) == 0 for row in basis+observation)
        norm, eps = sum(abs(x) for x in v), Fraction(cert['epsilon'])
        plus = [(1-eps)*2*max(x,0)/norm+eps/33 for x in v]
        minus = [(1-eps)*2*max(-x,0)/norm+eps/33 for x in v]
        assert sum(plus) == sum(minus) == 1 and min(plus+minus) == eps/33 > 0
        assert all(expectation(row,plus) == expectation(row,minus) for row in observation)
        gap = expectation(r,plus)-expectation(r,minus)
        assert gap == Fraction(proof['task_gap']) > 0
        assert float(gap) == record['task_gap']
        assert float(expectation(r,plus)) == record['plus_expectation']
        assert float(expectation(r,minus)) == record['minus_expectation']
        assert np.array_equal(np.array(plus,dtype=float),arrays['p_plus'][number])
        assert np.array_equal(np.array(minus,dtype=float),arrays['p_minus'][number])
        min_gap = float(gap) if min_gap is None else min(min_gap,float(gap))
    checked.append({'name':record['name'],'exact_certificate_pass':True})
assert all(row['in_rowspan'] for row in result['targets'][:6])
verification = {'schema':'independent-fit53-read-observability-check-v1','all_checks_pass':True,
                'arithmetic':'exact Fraction; explicit two-stage emissions; direct rational six-step backward recursion',
                'producer_imported':False,'checked_targets':checked,'minimum_positive_certified_gap':min_gap,
                'verification_sha256':digest(Path(__file__).read_bytes()),
                'wall_seconds':time.perf_counter()-started,'cpu_seconds':time.process_time()-cpu,
                'scope':'normalized stored finite law only; no reachable TRAIN or sampling claim'}
(root/'VERIFICATION.json').write_text(json.dumps(verification,indent=2)+'\n')
print(json.dumps({k:verification[k] for k in ('all_checks_pass','minimum_positive_certified_gap','wall_seconds','cpu_seconds')},indent=2))
