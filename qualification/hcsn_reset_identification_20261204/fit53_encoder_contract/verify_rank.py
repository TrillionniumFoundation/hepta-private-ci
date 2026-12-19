"""Independent stdlib-only prime and modular-minor checker; no neural forward."""
import gzip
import hashlib
import json
import math
from pathlib import Path
import time

root = Path(__file__).resolve().parent
started,cpu = time.perf_counter(),time.process_time()
prime = 2147483647
sha = lambda raw: hashlib.sha256(raw).hexdigest()
assert sha((root/'PROTOCOL.md').read_bytes()) == 'cc30dc1373698b702e3c77ca1b6162c35788767c82d374ba444172111214bfca'
assert sha((root/'SOURCES.json').read_bytes()) == '7bad5db3f93c5584be15795be4ff497522c878b089a8c1a6037cc6f1d0758755'
seal = json.loads((root/'FROZEN.json').read_text())
assert seal['before_numeric_rank'] and seal['fixed_prime'] == prime
for entry in json.loads((root/'SOURCES.json').read_text())['files']:
    raw = (root/entry['path']).read_bytes()
    assert len(raw) == entry['bytes'] and sha(raw) == entry['sha256']
    assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest() == entry['git_blob_sha1']
decoded = gzip.decompress((root/'TRAINED_MODEL.json.gz').read_bytes())
assert len(decoded) == 384440 and sha(decoded) == '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
assert all(prime % divisor != 0 for divisor in range(2,math.isqrt(prime)+1))
assert all(31 % divisor != 0 for divisor in range(2,math.isqrt(31)+1))
model = json.loads(decoded)
assert model['head_dimensions'] == [85,48,4] and model['public_dimensions'] == 43
w = model['network']['w1']
assert len(w) == 48 and all(len(row) == 85 for row in w)
mapped = []
for row in w:
    values = []
    for word in row[43:85]:
        numerator,denominator = word.as_integer_ratio()
        assert denominator > 0 and denominator & (denominator-1) == 0
        values.append(numerator*pow(denominator,-1,prime) % prime)
    mapped.append(values)
blocks = {'N_full_mass':mapped,
          'C_simplex':[[(row[j]-row[32]) % prime for j in range(32)]+row[33:42] for row in mapped],
          'W_bank':[row[33:42] for row in mapped]}
result = json.loads((root/'RANK_RESULTS.json').read_text())
assert sha((root/'rank_audit.py').read_bytes()) == result['source_sha256']
cert_raw = (root/'RANK_CERTIFICATES.json').read_bytes()
assert sha(cert_raw) == result['certificate_file']['sha256']
certificates = json.loads(cert_raw)
assert certificates['prime'] == result['prime'] == prime
checks = {}
for name,matrix in blocks.items():
    proof = certificates['blocks'][name]
    rows,cols = proof['row_indices'],proof['column_indices']
    assert len(set(rows)) == len(rows) and len(set(cols)) == len(cols)
    minor = [[matrix[i][j] for j in cols] for i in rows]
    assert minor == proof['minor_mod_p']
    inv = proof['inverse_minor_mod_p']
    size = len(minor)
    assert len(inv) == size and all(len(row) == size for row in inv)
    for i in range(size):
        for j in range(size):
            assert sum(minor[i][k]*inv[k][j] for k in range(size)) % prime == int(i==j)
    a = [row.copy() for row in minor]
    determinant = 1
    for column in range(size):
        chosen = next(i for i in range(size-1,column-1,-1) if a[i][column])
        if chosen != column:
            a[column],a[chosen] = a[chosen],a[column]
            determinant = -determinant
        pivot = a[column][column]
        determinant = determinant*pivot % prime
        for i in range(column+1,size):
            factor = a[i][column]*pow(pivot,-1,prime) % prime
            for j in range(column,size):
                a[i][j] = (a[i][j]-factor*a[column][j]) % prime
    assert determinant == proof['determinant_mod_p'] != 0
    assert size == proof['rank_mod_p'] == result['blocks'][name]['rank_mod_p']
    full = size == len(matrix[0])
    assert full == proof['full_column_rank_certified'] == result['blocks'][name]['full_rational_column_rank_certified']
    checks[name] = {'minor_inverse_exact_mod_p':True,'minor_determinant_recomputed':determinant,
                    'rational_rank_lower_bound':size,'full_column_rank_certified':full}
verification = {'schema':'fit53-encoder-independent-modular-check-v1','all_checks_pass':True,
    'prime_trial_division_up_to':math.isqrt(prime),'prime_trial_division_pass':True,
    'producer_imported':False,'numpy_or_scipy_used':False,'model_forward_calls':0,
    'checks':checks,'verify_sha256':sha(Path(__file__).read_bytes()),
    'wall_seconds':time.perf_counter()-started,'cpu_seconds':time.process_time()-cpu}
(root/'RANK_VERIFICATION.json').write_text(json.dumps(verification,indent=2)+'\n')
print(json.dumps(verification,indent=2))
