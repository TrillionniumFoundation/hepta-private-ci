"""Prospective writer transfer. Freeze this program before fetching optdigits.tra.

Dataset: UCI Optical Recognition of Handwritten Digits, Alpaydin & Kaynak.
Mirror: barisesmer/C4.5@23a384703ade654794c16d9f56a39223d8caa281 data/optdigits/
Use their 3823 training rows ONLY as an unfit, writer-disjoint second evaluation.
"""
import argparse
from hashlib import sha1,sha256
import json
import os
from pathlib import Path
import numpy as np
from sklearn.datasets import load_digits
import ink
import ink_alt
import field_edit
import forward
from perception import predict

BLOBS=('188f5d214829554b61c9ac3ed529fca918f7c910','d70c84c9916ddf9b8b9f220a9177a6fc119fada7')


def check(path,expected):
    raw=path.read_bytes()
    if sha1(b'blob %d\0'%len(raw)+raw).hexdigest()!=expected:
        raise ValueError('wrong fixture')


def experiment(root,child,source,output):
    new,previous=[source/('optdigits.'+suffix) for suffix in ('tra','tes')]
    check(new,BLOBS[0])
    check(previous,BLOBS[1])
    mirror=np.loadtxt(previous,delimiter=',',dtype='u1')
    known=load_digits()
    if not (np.array_equal(mirror[:,:64],known.data) and np.array_equal(mirror[:,64],known.target)):
        raise ValueError('unexpected first cohort')
    x=np.loadtxt(new,delimiter=',',usecols=range(64),dtype='u1')
    if x.shape!=(3823,64) or x.max()>16:
        raise ValueError('unexpected second cohort')
    old_pixels=set(row.tobytes() for row in mirror[:,:64])
    overlap=sum(row.tobytes() in old_pixels for row in x)
    images=x.reshape(-1,8,8).astype(float)/16
    # Per-call bound. Neither cohort nor labels participate in the weights.
    results=[predict(root,'0.1B',images[i:i+512],child) for i in range(0,len(images),512)]
    full,control=(np.concatenate(parts) for parts in zip(*results))
    old=ink.cheap(ink.features(images))
    w=ink_alt.weights()
    vec=ink_alt.features(images)
    vec[:,:64]=0
    edge=field_edit.pool(vec,w)
    models={'parent_formula':old,'spatial_control':control,'child_dense':full,'edges':edge}
    pred={k:v.argmax(1) for k,v in models.items()}
    gap=np.diff(np.sort(full,axis=1)[:,-2:],axis=1).ravel()
    accept=(pred['child_dense']==pred['edges'])&(gap>=.08)
    output.mkdir(parents=True,exist_ok=False)
    path=output/'blind.json'
    with path.open('x') as f:
        json.dump(dict(predictions={k:v.tolist() for k,v in pred.items()},
                       accept=np.flatnonzero(accept).tolist()),f,separators=(',',':'))
        f.flush()
        os.fsync(f.fileno())
    blind=sha256(path.read_bytes()).hexdigest()
    y=np.loadtxt(new,delimiter=',',usecols=(64,),dtype='u1')
    if y.shape!=(3823,) or y.max()>9:
        raise ValueError('wrong truth domain')
    truthful=pred['child_dense']==y
    out=dict(blind_sha256=blind,runner_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
        image_u8_sha256=sha256(x.tobytes()).hexdigest(),mirror_test_equals_sklearn=True,
        exact_pixel_overlap_rows=overlap,primary='child_dense',n=len(y),
        scores={k:forward.score(v,y) for k,v in pred.items()},
        vs_parent=dict(won=int((truthful & (pred['parent_formula']!=y)).sum()),
                      lost=int((~truthful & (pred['parent_formula']==y)).sum())),
        different_from_spatial_control=int((pred['child_dense']!=pred['spatial_control']).sum()),
        selective=dict(agreement='child_dense==edges',min_margin=.08,accepted=int(accept.sum()),
                       correct=int((accept&truthful).sum()),errors=int((accept&~truthful).sum())))
    (output/'transfer.json').write_text(json.dumps(out,indent=1)+'\n')
    print({k:v['correct'] for k,v in out['scores'].items()},out['selective'],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for n in ('root','child','source','output'):
        p.add_argument(n,type=Path)
    a=p.parse_args()
    experiment(a.root,a.child,a.source,a.output)
