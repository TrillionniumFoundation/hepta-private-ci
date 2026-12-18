"""Derive same Q147 action task without reading the LP proposal weights."""
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
import time
import numpy as np

ROOT=Path(__file__).resolve().parent
PRIMARY=ROOT.parents[1]/'wsp_q147_compiler_20261204'
def sha(b):return hashlib.sha256(b).hexdigest()
def floor_word(x):
    value=float(x)
    assert math.isfinite(value)
    if F(value)>x:value=math.nextafter(value,-math.inf)
    assert F(value)<=x
    return value

def main():
    started=time.perf_counter()
    assert not (ROOT/'TRAINING_INPUT.npz').exists()
    plan_raw=(PRIMARY/'PLAN.json').read_bytes()
    assert sha(plan_raw)=='cd16cfc34e1cd1de74aaa0f25210911aca797d581bdeba7decd263b9c62eb419'
    plan=json.loads(plan_raw)
    pin=plan['inputs']['belief_candidate'];source=Path(pin['path']).read_bytes()
    assert len(source)==pin['bytes'] and sha(source)==pin['sha256']
    model=json.loads(source)
    original=np.array([v for a in range(3)for v in model['network']['w2'][a]+[model['network']['b2'][a]]],dtype=np.float64)
    raw=(PRIMARY/'output/CONSTRAINTS.json.gz').read_bytes();constraints=json.loads(gzip.decompress(raw))
    assert constraints['action_count']==651
    assert len(constraints['rows'])==len(constraints['final_rhs'])==len(constraints['internal_rhs'])==946
    A=np.zeros((651,147),dtype=np.float64)
    for i,row in enumerate(constraints['rows'][:651]):
        for col,value in row.items():
            j=int(col);assert 0<=j<147
            exact=F(value);word=float(exact)
            assert math.isfinite(word) and F(word)==exact
            A[i,j]=word
    b=np.array([floor_word(F(v))for v in constraints['internal_rhs'][:651]],dtype=np.float64)
    final=np.array(constraints['final_rhs'][:651])
    for f,i in zip(final,constraints['internal_rhs'][:651]):assert F(str(f))-F(i)==F(1,2**20)
    np.savez_compressed(ROOT/'TRAINING_INPUT.npz',A=A,b=b,original_head=original,final_rhs=final)
    result={'schema':'hepta.fit53-q147-gradient-input-binding.v1',
        'primary_plan_sha256':sha(plan_raw),'source_constraint_archive_sha256':sha(raw),
        'fixed_b49_source_sha256':sha(source),'lp_candidate_weights_read':False,
        'input_sha256':sha((ROOT/'TRAINING_INPUT.npz').read_bytes()),
        'input_bytes':(ROOT/'TRAINING_INPUT.npz').stat().st_size,
        'action_constraints':651,'coordinates':147,'gradient_updates':0,
        'preparation_seconds':time.perf_counter()-started}
    (ROOT/'INPUT_BINDING.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(result,sort_keys=True))

if __name__=='__main__':main()
