"""Bind both consumers to one actual response image, exercise disjoint scopes."""
from pathlib import Path
import sys,json
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from material import J,h,base,append,TAIL,Budget,Readout
from verify import facts,control,arith,token_check
from panels import d,predict
from confluence_budget.budget import extra
S=json.loads((D/'SHIFT.json').read_bytes())
def load(raw):
    if type(raw)!=bytes or h(raw)!=S['target']:raise ValueError('invalid physical response')
    a=np.frombuffer(raw,'u1').reshape(24,1024,28)
    if a.max()>1:raise ValueError('invalid bit')
    percept=Budget(a)
    tasks=Readout(base(a).tobytes(),S['previous'])
    if h(append(tasks.array).tobytes())!=percept.digest:raise ValueError('inverse mismatch')
    return tasks,percept
def main(work):
    root=work/'confluence'
    raw=(root/'augmented.u8').read_bytes()
    model,percept=load(raw)
    scores=(root/'augmented.f32').read_bytes()
    assert h(scores)==S['dense']
    logits=np.frombuffer(scores,'<f4').reshape(32,1024,28)
    assert abs(logits[:24]).min()>.90 and abs(logits[24:]).max()<.01
    assert (logits[:24]>0).astype('u1').tobytes()==raw
    assert model.array.tobytes()==(root/'child.u8').read_bytes()
    history=json.loads((J/'PANELS.json').read_bytes())
    refs=json.loads((J/'CHECK.json').read_bytes())
    assert token_check(model)==refs['language'] and arith(model)==refs['numeric']
    assert json.loads(json.dumps(facts(model,1)))==history['facts']
    assert json.loads(json.dumps(control(model)))==refs['control']
    _,_,groups=d.inputs(work)
    prediction=predict(model,groups)
    counts={}
    for key,v in prediction.items():
        assert d.h(d.pack(v))==history['effects'][key]['streams'][1]
        counts[key]=len(v)
    denied=0
    for i in range(24):
        for j in [0,383,649,1023]:
            a=bytearray(raw);a[(i*1024+j)*28+7]^=1
            try:load(bytes(a))
            except ValueError:denied+=1
    assert denied==96
    missing=[]
    for version in ['child.u8','decoded.u8']:
        try:load((root/version).read_bytes())
        except ValueError:missing.append(version)
    assert len(missing)==2
    return dict(committed=percept.digest,base=model.digest,retained=counts,negative_bit_flips=denied,
        rejected_versions=missing,groups=['bilingual','intent','numerical','control','facts'],
        total_edits=sum(p['physical'] for p in json.loads((D/'GROWN.json').read_bytes())['patches'].values()))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    print(json.dumps(main(Path(sys.argv[1])),indent=1,sort_keys=True))
