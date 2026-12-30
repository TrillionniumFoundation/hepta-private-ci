"""Cross-language wire-format candidate for the two editable PERC tensors.

No binding is admitted, no production generation or operator is modified.
"""
import argparse
import hashlib
import json
from pathlib import Path
from struct import pack,unpack_from
import numpy as np

MAGIC=b'hepta.pft.parameter-shards.v1\0'
CAP=64*1024*1024
HERE=Path(__file__).resolve().parent
NAMES=('decoder','field')
FIELD_SHA='e8f415c9fe5c5ad8dbbbdca45458267fbdf5c2a5cba630a694d2b804c79fa3f3'


def digest(raw):
    return hashlib.sha256(raw).digest()


def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':')).encode()


def contract(size):
    if size not in ('0.1B','0.5B','1B'):
        raise ValueError('wrong size')
    raw=(HERE/'weights'/(size+'.json')).read_bytes()
    width=json.loads(raw)['tensors']['input_projection.bias']['count']
    parent=digest(raw)
    layouts=[dict(name=n,shape=shape,order='C',dtype='<f4') for n,shape in
             zip(NAMES,((32,width),(8640,320)),strict=True)]
    sources={name:digest((HERE/name).read_bytes()).hex() for name in
             ('ink.py','ink_alt.py','perception.py','field_edit.py','forward.py','batched.py')}
    graph=digest(canonical(dict(sources=sources,variant='frozen-renewal-PERC1',size=size)))
    return (parent,graph,digest(canonical(layouts))),layouts


def admit_format(header,layouts,payloads):
    total=sum(int(np.prod(layout['shape'])) for layout in layouts)
    if not 2<=len(layouts)<=16 or len(layouts)!=len(payloads) or not total:
        raise ValueError('layout')
    data=MAGIC+b''.join(header)+pack('>3Q',1,len(layouts),total)
    for i,(layout,payload) in enumerate(zip(layouts,payloads,strict=True)):
        n=int(np.prod(layout['shape']))
        if not 0<len(payload)==n*4<=CAP:
            raise ValueError('bytes')
        data+=pack('>4Q',i,n,len(payload),1)+digest(canonical(layout))+digest(payload)
    return data


def verify(size,wire,expected,payloads):
    if digest(wire)!=expected:
        raise ValueError('unrecognized manifest')
    h,layouts=contract(size)
    pos=len(MAGIC)
    if len(wire)!=pos+120+96*len(layouts) or not wire.startswith(MAGIC):
        raise ValueError('frame')
    if wire[pos:pos+96]!=b''.join(h):
        raise ValueError('prior')
    generation,owners,total=unpack_from('>3Q',wire,pos+96)
    if (generation,owners)!=(1,2) or len(payloads)!=owners:
        raise ValueError('lineage')
    pos+=120
    out={}
    for i,layout in enumerate(layouts):
        owner,n,count,tag=unpack_from('>4Q',wire,pos)
        if owner!=i or n!=np.prod(layout['shape']) or not 0<count==n*4<=CAP or tag!=1:
            raise ValueError('entry')
        b=payloads[i]
        if wire[pos+32:pos+64]!=digest(canonical(layout)):
            raise ValueError('schema')
        if len(b)!=count or wire[pos+64:pos+96]!=digest(b):
            raise ValueError('payload')
        arr=np.frombuffer(b,dtype='<f4').reshape(layout['shape'])
        if not np.isfinite(arr).all():
            raise ValueError('numeric domain')
        out[layout['name']]=arr
        pos+=96
    if sum(a.size for a in out.values())!=total:
        raise ValueError('parameter count')
    return out


def export(root,edits,size,dst):
    h,layouts=contract(size)
    with np.load(edits/(size+'.field.npz'),allow_pickle=False) as z:
        if z['generation'].item()!=1 or z['parent'].item()!=h[0].hex():
            raise ValueError('child linkage')
        payloads=[z[n].tobytes() for n in NAMES]
    w=root/size/'input_projection.weight.npy'
    manifest=(root/size/'manifest.json').read_bytes()
    if digest(manifest)!=h[0] or digest(w.read_bytes()).hex()!=json.loads(manifest)[
            'tensors']['input_projection.weight']['sha256']:
        raise ValueError('base')
    u=np.load(w,allow_pickle=False)
    if (64./len(u)*u.T).tobytes()!=payloads[0] or digest(payloads[1]).hex()!=FIELD_SHA:
        raise ValueError('unapproved field or decoder')
    wire=admit_format(h,layouts,payloads)
    target=dst/size
    target.mkdir(parents=True,exist_ok=False)
    paths=[target/f'owner-{i}.f32le' for i in range(2)]
    for path,b in zip(paths,payloads,strict=True):
        path.write_bytes(b)
    index=target/'shards.v1'
    index.write_bytes(wire)
    readback=verify(size,index.read_bytes(),digest(wire),[p.read_bytes() for p in paths])
    if [readback[n].tobytes() for n in NAMES]!=payloads:
        raise ArithmeticError('round trip')
    failures=0
    for b in (payloads[::-1],payloads[:1],[payloads[0]+b'0',payloads[1]],
              [payloads[0],payloads[1][:-1]], [bytes(len(payloads[0])),payloads[1]]):
        try:
            verify(size,wire,digest(wire),b)
        except ValueError:
            failures+=1
    # A modified manifest, even when the self-reported digest is recomputed,
    # must still satisfy externally selected parent, generation, and layout.
    for offset in (0,len(MAGIC),len(MAGIC)+64,len(MAGIC)+103,len(MAGIC)+111,
                   len(MAGIC)+119,len(MAGIC)+127,len(MAGIC)+151,len(MAGIC)+152,-1):
        bad=bytearray(wire)
        bad[offset]^=1
        try:
            verify(size,bytes(bad),digest(bad),payloads)
        except ValueError:
            failures+=1
    if failures!=15:
        raise ArithmeticError('missing refusal')
    return dict(size=size,parent=h[0].hex(),owners=2,generation=1,formats=layouts,
        parameters=sum(len(x)//4 for x in payloads),bytes_per_owner=list(map(len,payloads)),
        manifest_sha256=digest(wire).hex(),manifest_hex=wire.hex(),
        rejected=failures,production_admission=False)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for n in ('root','edits','dst'):
        p.add_argument(n,type=Path)
    a=p.parse_args()
    print(json.dumps([export(a.root,a.edits,n,a.dst) for n in ('0.1B','0.5B','1B')],indent=1))
