"""Fresh independent evaluation of dense logits from raw pixels and selected patches."""
import sys,os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from pathlib import Path
import csv,hashlib,gzip,json
from collections import Counter,defaultdict
root=Path(__file__).resolve().parent
out=root/'results'

def verify(patches,models,data):
    seal=json.loads((out/'selection_seal.json').read_text())
    assert hashlib.sha256(patches.read_bytes()).hexdigest()==seal['patches']
    values=np.load(patches,allow_pickle=False)
    keys=json.loads((out/'revealed_keys.json').read_text())
    records=list(csv.DictReader((out/'outcomes.csv').open()))
    selected=list(csv.DictReader((out/'selected.csv').open()))
    maps={(z['id'],z['panel'],z['form'],z['normalized'],z['diagnostic']):z for z in records}
    rng=np.random.default_rng(202612131)
    n=0
    for ds in ['mnist','fashion']:
        meta=json.loads((data/'fab'/('harness_private' if ds=='mnist' else 'fashion_panel/private')/'manifest.json').read_text())
        with gzip.open(data/ds/'train-labels-idx1-ubyte.gz') as f:
            y=np.frombuffer(f.read(),np.uint8,offset=8)
        with gzip.open(data/ds/'train-images-idx3-ubyte.gz') as f:
            x=np.frombuffer(f.read(),np.uint8,offset=16).reshape(-1,784)
        train=np.array(meta['train_indices'])
        held=[rng.permutation(train[y[train]==k][-1000:]) for k in range(10)]
        ids=np.concatenate([u[300:] for u in held])
        assert (np.bincount(y[ids])==700).all()
        duty=Counter()
        for anon,obj in keys.items():
            if obj['ds']!=ds:continue
            # The RNG order for per-model aliases and shuffles was independent of weights.
            rng.bytes(10)
            rng.permutation(10)
            rng.permutation(32)
            rng.integers(-4,5,size=32)
            for _ in range(5):
                rng.permutation(200)
            rng.integers(0,10,size=5)
            with np.load(models/(obj['case']+'.npz'),allow_pickle=False) as z:
                a,b,w,d=[z[k].astype(float) for k in ['a','b','source','bias']]
            h=np.maximum((x[ids]/255.)@a.T+b,0)
            for j,e in enumerate(selected):
                if e['id']!=anon:continue
                key=(e['id'],e['panel'],e['form'],e['normalized'],e['diagnostic'])
                row=maps[key]
                delta=values[j]
                assert hashlib.sha256(delta.tobytes()).hexdigest()==row['patch']
                v=w.copy()
                if e['selected']:
                    v[obj['permutation'][int(e['predicted'])]]+=delta
                pred=(h@v.T+d).argmax(1)
                acc=100.*np.mean(y[ids]==pred)
                assert abs(acc-float(row['accuracy']))<1e-9
                n+=1
                duty[e['id']]+=1
        assert all(c==120 for c in duty.values())
    assert n==2520
    print('Independent dense evaluation verified all',n,'test accuracies.')

if __name__=='__main__':
    verify(*map(Path,sys.argv[1:]))
