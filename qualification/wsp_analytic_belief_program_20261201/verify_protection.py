"""Independent finite-field rank verification from original checkpoint/H words."""
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np


def determinant_mod(rows, prime):
    a=[list(row) for row in rows]
    determinant=1
    for column in range(len(a)):
        pivot=next((r for r in range(column,len(a)) if a[r][column]%prime),None)
        assert pivot is not None
        if pivot != column:
            a[column],a[pivot]=a[pivot],a[column]
            determinant=-determinant
        value=a[column][column]%prime
        determinant=determinant*value%prime
        inverse=pow(value,-1,prime)
        for row in range(column+1,len(a)):
            factor=a[row][column]*inverse%prime
            for j in range(column,len(a)):
                a[row][j]=(a[row][j]-factor*a[column][j])%prime
    return determinant%prime


def run(candidates,confirmation,diagnostic):
    start=time.process_time()
    model=json.loads(gzip.decompress((candidates/'KEEP.MODEL.json.gz').read_bytes()))
    original_b=np.r_[model['network']['w2'][3],model['network']['b2'][3]]
    witness=np.load(diagnostic/'PROTECTION_WITNESS.private.npz',allow_pickle=False)
    proof=json.loads((diagnostic/'PROTECTION_CERTIFICATE.private.json').read_text())
    assert np.array_equal(original_b,witness['old_B49'])
    all_contexts=list(witness['protected_contexts'])+[witness['wrong_context']]
    originals={}
    for world,state in all_contexts:
        world,state=int(world),int(state)
        if world not in originals:
            with np.load(confirmation/f'world_{world:03}'/'arrays.private.npz',allow_pickle=False) as a:
                hidden=a['hidden'].copy()
            with np.load(diagnostic/f'world_{world:03}.source.private.npz',allow_pickle=False) as a:
                source=a['inputs'][:,83].copy()
            originals[world]=(hidden,source)
    protected=[]
    for k,(world,state) in enumerate(witness['protected_contexts']):
        h,p=originals[int(world)];h=h[int(state)];p=p[int(state)]
        assert np.array_equal(h,witness['protected_hidden'][k]) and p==witness['protected_probability'][k]
        exact=sum((F(float(w))*F(float(v)) for w,v in zip(original_b,h)),F(0))
        assert abs(p-.5)>2.**-20 and abs(exact)>F(1,2**20)
        assert (p>.5)==(exact>0)
        words=[F(float(v)) for v in h]
        den=max(v.denominator for v in words)
        assert str(den)==proof['row_scaling_denominators'][k]
        protected.append([v.numerator*(den//v.denominator) for v in words])
    prime=2147483647
    residue=determinant_mod(protected,prime)
    assert residue != 0 and int(proof['scaled_determinant'])%prime==residue
    world,state=map(int,witness['wrong_context'])
    h,p=originals[world];h=h[state];p=p[state]
    assert np.array_equal(h,witness['wrong_hidden']) and p==float(witness['wrong_probability'])
    logit=sum((F(float(w))*F(float(v)) for w,v in zip(original_b,h)),F(0))
    assert abs(logit)>F(1,2**20) and abs(p-.5)>2.**-20 and (p>.5)!=(logit>0)
    assert str(logit.numerator)==proof['wrong_exact_logit']['numerator']
    assert str(logit.denominator)==proof['wrong_exact_logit']['denominator']
    result={'status':'INDEPENDENT_PROTECTED_SPAN_CONTRADICTION_VERIFIED','protected_states':49,'contradicting_states':1,
        'prime':prime,'nonzero_determinant_residue':residue,'exact_rank':49,'full_precision_scope':'mathematical affine logit and sigmoid, fixed H49',
        'independent_bareiss_or_solver_calls':0,'original_worlds_reloaded':len(originals),'cpu_seconds':time.process_time()-start}
    (diagnostic/'INDEPENDENT_PROTECTION_VERIFICATION.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))


if __name__=='__main__':
    run(*(Path(x) for x in sys.argv[1:]))
