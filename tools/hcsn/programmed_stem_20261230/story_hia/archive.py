"""Read-only extraction of a bounded active slice from verified physical archives."""
from pathlib import Path
import json
import sys
import numpy as np
from compose import ROOT, SHAPE

TIER=ROOT.parent/'story_tier'
MATH=ROOT.parent/'story_math'
sys.path[:0]=[str(ROOT.parent),str(TIER),str(MATH)]
from tier_intent.compile import sources, digest
from stem_capacity import bank
from split import pack

SIZES={'10':'1B','05':'0.5B','01':'0.1B'}


def archive(prog,store,base,tag):
    record=json.loads((TIER/f'WRITE_{tag}.json').read_text())
    size=record['size']
    assert size==SIZES[tag]
    path=base/size
    assert digest((path/'manifest.json').read_bytes())==record['manifest']
    layers,d=record['shape']
    values=np.zeros(SHAPE,dtype='<f4')
    slices=0
    selected=set()
    offset=32
    with store.CheckpointReader(path,cache_chunks=2) as reader:
        meta=reader.manifest['metadata']
        assert meta['order']==list(prog.FAMILIES) and meta['eta']==2**-12
        assert meta['weights']==record['planes'] and reader.manifest['counts']==record['counts']
        assert record['payloads']==digest(pack([[x['name'],x['payload_sha256']] for x in reader.manifest['tensors']]))
        cfg=meta['config']
        assert [cfg['layers'],cfg['width']]==[layers,d]
        assert cfg['initial_ready']==cfg['initial_boundary']==.5
        assert cfg['rms_eps']==1e-6 and cfg['dt_min']==.05 and cfg['dt_max']==1
        def get(key,start,count):
            nonlocal slices
            array=reader.read_slice(key,start,count)
            selected.add(key);slices+=count
            return array
        assert np.array_equal(get('input_projection.weight',0,d*32).reshape(d,32),np.eye(d,32))
        assert not get('input_projection.bias',0,d).any()
        blocks=1+int(d<1408)
        for b in range(layers):
            name=f'blocks.{b}.'
            # The 23 protected output coordinates must never receive an inactive update.
            if b>=blocks:
                assert not get(name+'out.weight',offset*d,23*d).any()
                assert not get(name+'out.bias',offset,23).any()
                continue
            first=b*(d//128)
            end=min(11,first+d//128)
            k=(end-first)*128
            A,H,bias,tau,_=bank.compile_layout(d,layers,end-first)
            drive=get(name+'drive.weight',0,k*d).reshape(k,d)
            assert np.array_equal(drive[:,first:end],A[:,:end-first])
            assert not drive[:,:first].any() and not drive[:,end:].any()
            assert not get(name+'drive.bias',0,k).any()
            gate=get(name+'gate.weight',0,k*d).reshape(k,d)
            assert np.array_equal(gate[:,:27],H) and not gate[:,27:].any()
            assert np.array_equal(get(name+'gate.bias',0,k),bias)
            assert not get(name+'time.weight',0,k*d).any()
            assert np.array_equal(get(name+'time.bias',0,k),tau)
            if b==0 and blocks>1:
                full=get(name+'out.weight',0,d*d).reshape(d,d)
                assert not full[:offset].any() and not full[offset+23:].any()
                assert not get(name+'out.bias',0,d).any()
                out=full[offset:offset+23]
            else:
                out=get(name+'out.weight',offset*d,23*d).reshape(23,d)
                assert not get(name+'out.bias',offset,23).any()
            assert not out[:,k:].any()
            values[:,first:end]=out[:,:k].reshape(23,end-first,128)
        # The head's power-of-two scale is absorbed by the raw-coefficient quantizer.
        for j,key in enumerate(meta['order']):
            rows=min(4,23-4*j)
            if rows<=0:break
            h=get("heads."+key+".weight",0,rows*d).reshape(rows,d)
            expected=np.zeros_like(h)
            expected[np.arange(rows),offset+4*j+np.arange(rows)]=4096
            assert np.array_equal(h,expected)
            assert not get("heads."+key+".bias",0,rows).any()
    assert np.isfinite(values).all() and np.max(np.abs(values))<.5
    assert not values[5:,10].any()
    U,G,scale=bank.factors(d,layers,2,np.float64)
    hi,lo=[round(a*scale*2**22) for a in U[0]]
    stats=dict(manifest=record['manifest'],scalars=record['counts']['materialized_scalars'],
               payload_bytes=record['counts']['physical_bytes'],tensors=record['tensors'],
               sliced_tensors=len(selected),sliced_scalars=slices,physical_plane_sha=digest(values.tobytes()),
               active_blocks=blocks,Q22=[hi,lo],normalization="fold_first_event_norm")
    return stats,values
