"""Expand the frozen phrase field into actual F32 internal drive weights."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
from time import monotonic

import numpy as np

from ..direct_stem_20261227.program import dct_basis
from ..renewal_evidence_20261228.runtime import Reader

ALPHABET = np.array([-6.,-3.,0.,.5,1.,1.5,2.],dtype='<f4')
DRIVE = np.array([-1.,-.5,0.,.25,.5,.75,1.],dtype='<f4')*.4
SIZES = ['0.1B','0.5B','1B']


def build(models,target,size):
    from ..semantic_stem_20261228.fields import compile_field,digest
    start = monotonic()
    vocab,writes = compile_field()
    y = writes.sum(0)
    ix = np.searchsorted(ALPHABET,y)
    np.testing.assert_array_equal(ALPHABET[ix],y)
    out = target/size
    out.mkdir(parents=True,exist_ok=False)
    with Reader(models/size) as model:
        d = model.cfg.width
        c = dct_basis(d)
        keys = c[:,40:40+len(vocab)]
        if keys.shape[1]!=len(vocab):
            raise ValueError('insufficient address space')
        base = math.sqrt(.75*d)
        # Four write rows averaged over orthogonal keys. Their outer span
        # has dimension at most four before rounding each dense weight.
        factors = (DRIVE[ix].T.astype(float) @ keys.T/base).astype('<f4')
        projection_error = abs(factors.astype(float) @ keys*base - DRIVE[ix].T)
        leakage = abs(factors.astype(float) @ c[:,:40]*base)
        idx = np.arange(d)
        delta = factors[(idx//2)%4]*(1-2*(idx%2)).astype('<f4')[:,None]
        np.save(out/'factors.npy',factors,allow_pickle=False)
        files = []
        for layer in range(model.cfg.layers):
            block = f'blocks.{layer}.drive.weight'
            before = model.weight(block)
            after = before+delta
            if not np.isfinite(after).all():
                raise ArithmeticError('nonfinite weights')
            name = f'drive_{layer:02d}.npy'
            np.save(out/name,after,allow_pickle=False)
            files.append(dict(name=name,block=block,pre=digest(before),post=digest(after),
                              changed=int((before!=after).sum()),
                              max_rounding=float(abs((after-before)-delta).max())))
        meta = dict(schema='renewal.phrase-drive.v1',preset=size,parent=model.identity,width=d,
                    layers=model.cfg.layers,vocabulary=vocab,edited=files,
                    factors_sha256=digest(factors),lexicon_sha256=digest(y))
        payload = (json.dumps(meta,sort_keys=True,separators=(',',':'))+'\n').encode()
        (out/'body.json').write_bytes(payload)
        return dict(size=size,manifest=sha256(payload).hexdigest(),parent=model.identity,
                    rank=int(np.linalg.matrix_rank(factors)),keys=len(vocab),coefficients=int(y.size),
                    factor_count=factors.size,factors=digest(factors),
                    address_error=float(projection_error.max()),protected_error=float(leakage.max()),
                    changed=sum(p['changed'] for p in files),edited_sites=d*d*len(files),
                    actual_npy_bytes=sum((out/p['name']).stat().st_size for p in files),
                    seconds=monotonic()-start)


def restore(folder,models,output,pinned):
    """Re-materialize the real matrices from the pinned C-contiguous delta rows."""
    def digest(a):
        return sha256(np.ascontiguousarray(a,dtype="<f4").tobytes()).hexdigest()
    data = (folder/'body.json').read_bytes()
    if sha256(data).hexdigest()!=pinned:
        raise ValueError('unexpected manifest')
    m = json.loads(data)
    k = m['preset']
    if k not in SIZES:
        raise ValueError('unknown parent')
    f = np.load(folder/'factors.npy',allow_pickle=False)
    if f.dtype!=np.float32 or f.shape!=(4,m['width']) or digest(f)!=m['factors_sha256']:
        raise ValueError('wrong factors')
    out = output/k
    out.mkdir(parents=True,exist_ok=False)
    with Reader(models/k) as model:
        if m['parent']!=model.identity or len(m['edited'])!=model.cfg.layers:
            raise ValueError('wrong parent or incomplete update')
        idx = np.arange(model.cfg.width)
        for layer,rec in enumerate(m['edited']):
            name = f'drive_{layer:02d}.npy'
            block = f'blocks.{layer}.drive.weight'
            a = model.weight(block)
            if rec['name']!=name or rec['block']!=block or digest(a)!=rec['pre']:
                raise ValueError('unmatched matrix')
            a[::2] += f[(idx[::2]//2)%4]
            a[1::2] -= f[(idx[1::2]//2)%4]
            if digest(a)!=rec['post']:
                raise ValueError('restoration mismatch')
            np.save(out/name,a,allow_pickle=False)
    np.save(out/'factors.npy',f,allow_pickle=False)
    (out/'body.json').write_bytes(data)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('models',type=Path)
    parser.add_argument('destination',type=Path)
    parser.add_argument('sizes',nargs='+',choices=SIZES)
    parser.add_argument('--restore',type=Path)
    parser.add_argument('--pins',type=Path)
    a = parser.parse_args()
    for s in a.sizes:
        if a.restore:
            records = {r['size']:r['manifest'] for r in map(json.loads,a.pins.read_text().splitlines())}
            restore(a.restore/s,a.models,a.destination,records[s])
            print(s,'restored',flush=True)
        else:
            print(json.dumps(build(a.models,a.destination,s)),flush=True)
