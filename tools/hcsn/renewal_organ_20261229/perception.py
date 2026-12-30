"""Consume a persisted PERC child. Verify the parent, preserve the parent head."""
from pathlib import Path
import numpy as np
import json
import batched
import field_edit as fe
import forge
import ink
import ink_alt

EXPECTED = 'e8f415c9fe5c5ad8dbbbdca45458267fbdf5c2a5cba630a694d2b804c79fa3f3'


def predict(root,size,images,child):
    folder=Path(root)/size
    manifest=folder/'manifest.json'
    m=json.loads(manifest.read_text())
    if m['source']!=forge.pin() or m['preset']!=size:
        raise ValueError('wrong parent')
    def read(n):
        p=folder/(n+'.npy')
        if forge.sha(p)!=m['tensors'][n]['sha256']:
            raise ValueError('parent tensor mismatch')
        return np.load(p,allow_pickle=False)
    cfg=forge.program.config_for(size)
    proj=read('input_projection.weight')
    with np.load(child,allow_pickle=False) as z:
        if z['generation'].item()!=1 or z['parent'].item()!=forge.sha(manifest):
            raise ValueError('wrong parent identity or generation')
        bank=z['field']
        decoder=z['decoder']
    if bank.shape!=(8640,320) or bank.dtype!='<f4' or fe.sha(bank)!=EXPECTED:
        raise ValueError('wrong field')
    if not np.array_equal(decoder,64./cfg.width*proj.T):
        raise ValueError('decoder mismatch')
    x=batched.linear(ink.features(images),proj,read('input_projection.bias'))
    for i in range(cfg.layers):
        w={s+'.'+t:read(f'blocks.{i}.{s}.{t}') for s in ('drive','time','gate','out')
           for t in ('weight','bias')}
        x=batched.layer(x,w,cfg)
    frames=(x.reshape(-1,cfg.width)@decoder.T).reshape(-1,64)
    vec=ink_alt.features(np.asarray(images,dtype=np.float64))
    scores=fe.pool(np.concatenate((np.float32(np.sqrt(.60))*frames,vec[:,64:]),axis=1),bank)
    return scores,fe.pool(vec,bank)
