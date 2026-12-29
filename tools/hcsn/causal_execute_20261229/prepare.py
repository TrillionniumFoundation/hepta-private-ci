"""Build independent input/score checks for a Rust reader of dense FP32 weights."""
import argparse
import hashlib
import json
from pathlib import Path
import sys,tempfile
import numpy as np

HERE=Path(__file__).resolve().parent
STEM=HERE.parent/'causal_stem_20261229'
sys.path.insert(0,str(STEM))
from infer import verified_model
from native import Native
from stem import digest,Q,rest
from program import episodes


def test_input():
    x=episodes(662991,1,4)
    # Legal, exactly representable in Q24. Include both presence and absence.
    x=np.rint(x*32)/32
    x[0,:,0]=[1.,0.,-1.,.5]
    x[0,:,4]=[1.,0.,1.,1.]
    x[0,:,8]=[-1.,0.,.5,-.25]
    return x.astype('f')


def prepare(out):
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        kernel=Native(tmp)
        for size in ['0.1B','0.5B','1B']:
            model=verified_model(size)
            secondary=verified_model(size,'ci')
            manifest=json.loads((STEM/'results'/size/'manifest.json').read_bytes())
            x=test_input()
            keys,s=model.run(x,native=kernel)
            a,b=model.predict(keys),secondary.predict(keys)
            scores=np.concatenate((a[:,:2],b[:,2:]),axis=1).reshape(4,28)
            cold,_=model.run(x,native=kernel,reset_each=True)
            rows.append(dict(size=size,d=model.d,layers=model.layers,base=manifest['sha256'],
                    size_bytes=manifest['bytes'],tensors=[(r[0],r[2],r[3]) for r in manifest['tensors']],
                    original=digest(model.head),candidate=digest(secondary.head),
                    rest=[int(float(t)*Q) for t in rest()],
                    events=np.rint(x[0]*float(Q)).astype('i8').tolist(),
                    targets=scores.tolist(),unchanged=a.reshape(4,28).tolist(),
                    reset=model.predict(cold).reshape(4,28).tolist(),
                    hia_state=digest(s)))
    raw=json.dumps(dict(models=rows,reference=kernel.report),separators=(',',':'),allow_nan=False).encode()
    with out.open('xb') as f:f.write(raw)
    print(len(raw),hashlib.sha256(raw).hexdigest(),kernel.report)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    prepare(p.parse_args().out)
