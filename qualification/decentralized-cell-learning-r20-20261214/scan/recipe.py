"""A compact recipe for a shared float32 parent. The optional affine arm needs its selected channel words."""
from sparse import *
import struct
VERSION=b'SC20F32A'
def pack(parent,model,row):
    body=struct.pack('<BBf',row['k'],row['h'],row['bias'])
    return VERSION+bytes.fromhex(canonical(parent))+bytes.fromhex(canonical(model))+body

def unpack(parent,wire):
    if len(wire)!=78 or wire[:8]!=VERSION or wire[8:40].hex()!=canonical(parent):raise ValueError('parent or version mismatch')
    k,h,b=struct.unpack('<BBf',wire[72:78])
    if k not in ELEVELS or h not in HLEVELS or not np.isfinite(b):raise ValueError('unknown recipe')
    q=edited(parent,k,h,b)
    if canonical(q)!=wire[40:72].hex():raise ValueError('result differs')
    return q

def encode_omp(parent,info):
    # The embedding order is implicit for k=80. Store output coordinates and exact assigned values.
    ids=info['channels']
    raw=struct.pack('<BBf',80,len(ids),info['bias'])
    for j,w in zip(ids,info['edited_weights']):raw+=struct.pack('<Bf',j,w)
    return b'SC20F32B'+bytes.fromhex(canonical(parent))+bytes.fromhex(info['model'])+raw

def decode_omp(parent,wire):
    if len(wire)<78 or wire[:8]!=b'SC20F32B' or wire[8:40].hex()!=canonical(parent):raise ValueError('bad edit')
    k,n,b=struct.unpack('<BBf',wire[72:78])
    if k!=80 or n>64 or len(wire)!=78+5*n or not np.isfinite(b):raise ValueError('bad dimensions')
    z=edited(parent,k,0,b)
    seen=set()
    for j,w in struct.iter_unpack('<Bf',wire[78:]):
        if j>=128 or j in seen or not np.isfinite(w):raise ValueError('invalid channel')
        seen.add(j)
        z[HEAD][3,j]=w
    if canonical(z)!=wire[40:72].hex():raise ValueError('model differs')
    return z

def validate(parent):
    source=json.loads((ROOT/'sparse.json').read_text())
    targets=json.loads((ROOT/'evaluation.json').read_text())['table']
    compact={}
    for key in ('picks','basic_picks'):
        for cap,r in source[key].items():
            label=f'{key}_{cap}'
            m=apply(parent,r)
            raw=pack(parent,m,r)
            expected=targets[label]['model']
            assert canonical(unpack(parent,raw))==expected
            try:unpack(parent,raw[:15]+bytes([raw[15]^1])+raw[16:])
            except ValueError:pass
            else:raise RuntimeError('parent mismatch')
            compact[label]=raw.hex()
    sets=json.loads((ROOT/'projection.json').read_text())['arms']
    for label,value in sets.items():
        raw=encode_omp(parent,value)
        model=decode_omp(parent,raw)
        assert canonical(model)==value['model'] and support(parent,model)==value['weight_count']
        compact[label]=raw.hex()
    return compact

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    args=options()
    parent,*_=load(args.archive,args.index)
    out=validate(parent)
    if args.verify:
        assert out==json.loads((ROOT/'recipes.json').read_text())
        print('verified exact edit receipts')
    else:print(json.dumps(out,indent=2,sort_keys=True))
