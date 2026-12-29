"""Use a private candidate on later inputs from the same port. Never install a head."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from scipy.special import log_softmax

from session import Family,split,check,digest,SIZES


def score(path,expected,data):
    check(path.is_file() and path.stat().st_size<=8000000,'archive')
    blob=path.read_bytes()
    check(hashlib.sha256(blob).hexdigest()==expected,'candidate digest')
    from io import BytesIO
    with np.load(BytesIO(blob),allow_pickle=False) as src:
        check(set(src.files)=={'head','parent','keys','size','editor'},'archive fields')
        size=str(src['size'])
        check(size in SIZES,'size')
        f=Family(None,size)
        w=src['head']
        a=src['editor']
        check(str(src['parent'])==digest(f.parents['M1']) and str(src['keys'])==digest(f.h),
              'profile mismatch')
        check(w.dtype==a.dtype==np.float32 and w.shape==f.parents['M1'].shape and
              a.shape==(7,w.shape[1]) and np.isfinite(w).all() and np.isfinite(a).all(),'head')
    rows=split(data)
    x,y=f.view(rows),f.observe(rows)
    stats={}
    for k,v in [('parent',f.parents['M1']),('candidate',w)]:
        p=log_softmax((f.h@v.T)[1:].astype('d'),axis=1)
        check(np.isfinite(p).all(),'nonfinite')
        stats[k]=dict(nll=float(-p[x,y].mean()),hits=int((p.argmax(axis=1)[x]==y).sum()))
    return dict(size=size,targets=len(x),scores=stats,head=digest(w),automatic_adoption=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('path',type=Path)
    cli.add_argument('expected')
    cli.add_argument('input',type=Path)
    args=cli.parse_args()
    with args.input.open('rb') as src:
        data=src.read(65538)
    print(json.dumps(score(args.path,args.expected,data),indent=2,allow_nan=False))
