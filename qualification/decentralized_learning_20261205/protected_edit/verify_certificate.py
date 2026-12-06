"""Independent integer verifier, using Bareiss rather than modular elimination."""
from pathlib import Path
import hashlib
import json
import time
import numpy as np

p=Path(__file__).resolve().parent
start=time.perf_counter()
c=json.loads((p/'certificate.json').read_text())
feature_path=p/c['feature_artifact']
assert hashlib.sha256(feature_path.read_bytes()).hexdigest()==c['feature_artifact_sha256']

def bareiss(a):
    a=[list(row) for row in a]
    previous,sign=1,1
    for k in range(len(a)-1):
        pivot=next((i for i in range(k,len(a)) if a[i][k]),None)
        if pivot is None:
            return 0
        if pivot!=k:
            a[k],a[pivot]=a[pivot],a[k]
            sign=-sign
        current=a[k][k]
        for i in range(k+1,len(a)):
            for j in range(k+1,len(a)):
                numerator=a[i][j]*current-a[i][k]*a[k][j]
                quotient,remainder=divmod(numerator,previous)
                assert remainder==0, 'Bareiss non-exact division'
                a[i][j]=quotient
            a[i][k]=0
        previous=current
    return sign*a[-1][-1]

verified=[]
with np.load(feature_path,allow_pickle=False) as matrices:
    for r in c['records']:
        k=matrices[r['matrix_key']]
        assert k.shape==(64,25) and k.dtype==np.float32 and np.isfinite(k).all()
        assert hashlib.sha256(k.tobytes(order='C')).hexdigest()==r['matrix_c_order_fp32_sha256']
        ids=r['selected_rows_zero_based']
        assert len(ids)==25 and len(set(ids))==25 and all(0<=i<64 for i in ids)
        integer_rows=[]
        for i,shift in zip(ids,r['selected_row_denominator_exponents'],strict=True):
            ratios=[float(v).as_integer_ratio() for v in k[i]]
            assert 1<<shift==max(d for _,d in ratios)
            integer_rows.append([n*((1<<shift)//d) for n,d in ratios])
        determinant=bareiss(integer_rows)
        assert determinant != 0
        assert determinant % c['modulus'] == r['determinant_mod_prime'] != 0
        verified.append({'matrix_key':r['matrix_key'],'determinant_integer':str(determinant),
                         'determinant_mod_prime':determinant%c['modulus'],'exact_column_rank':25})
result={'verified_certificates':len(verified),'method':'Python integer Bareiss exact determinant',
        'certificate_sha256':hashlib.sha256((p/'certificate.json').read_bytes()).hexdigest(),
        'records':verified,'wall_seconds':time.perf_counter()-start}
(p/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'verified_certificates':len(verified),'all_integer_determinants_nonzero':True,'wall_seconds':result['wall_seconds']},indent=2))
