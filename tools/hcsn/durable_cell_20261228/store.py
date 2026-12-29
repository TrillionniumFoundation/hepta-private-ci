"""Single-host immutable generations and receipts. A trusted driver supplies pins."""
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import tempfile

import numpy as np


def check(ok,message):
    if not ok:
        raise ValueError(message)


def path(root,kind,index):
    if kind not in ('version','use') or type(index)!=int or index<0:
        raise ValueError('unknown record')
    return Path(root)/f'{kind}-{index:03d}.npz'


def publish(root,kind,index,arrays):
    # Write, flush and close privately before making the object visible by hard link.
    target = path(root,kind,index)
    with tempfile.NamedTemporaryFile(dir=root,delete=False) as f:
        tmp = Path(f.name)
        try:
            if any(np.asarray(v).dtype.hasobject for v in arrays.values()):
                raise TypeError('only flat numeric/text arrays')
            np.savez(f,**arrays)
            f.flush()
            os.fsync(f.fileno())
            f.close()
            digest = sha256(tmp.read_bytes()).hexdigest()
            os.link(tmp,target)
            fd = os.open(root,os.O_RDONLY|os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
            return digest
        finally:
            tmp.unlink(missing_ok=True)


def read(root,kind,index,pin,source):
    data = path(root,kind,index).read_bytes()
    check(sha256(data).hexdigest()==pin,'receipt mismatch')
    with np.load(BytesIO(data),allow_pickle=False) as z:
        arrays = {k:z[k] for k in z.files}
    check(int(arrays['index'])==index and str(arrays['source'])==source,'wrong source or cursor')
    return arrays


def consume(root,index,pin,source):
    old = read(root,'version',index,pin,source)
    check(not path(root,'version',index+1).exists(),'stale version')
    h = old['history'][:,-1]
    w,b = old['row'],old['offset']
    check(h.shape==w.shape and b.shape==(len(h),),'shape')
    scores = np.sum(h*w,axis=-1)+b
    chosen = np.where(old['selected'],scores,old['parent_read'])
    check(np.isfinite(chosen).all() and np.isfinite(scores).all(),'bad read')
    return publish(root,'use',index,dict(index=index,source=source,version=pin,
                   scores=scores,chosen=chosen,active=old['active'],selected=old['selected']))
