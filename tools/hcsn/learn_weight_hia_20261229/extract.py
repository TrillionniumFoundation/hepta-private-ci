"""Verify all zero-history rows, optionally extract them without data or any third-party imports."""
from base64 import b64decode
from hashlib import sha256
from pathlib import Path
import argparse
import json
import math
import struct

OUT=Path(__file__).resolve().parents[3]/'research/hcsn_learn_weight_hia_20261229'
PINS={
    '0.1B':(1024,'b01550222376c48164828bad717df5d5cde0f7a10aa9defa58ac224c1c8a452f'),
    '0.5B':(2048,'8bc09c73f0fce9064625f88bb699a5444684c5978d96befedc398d12f040711e'),
    '1B':(2560,'ef5dac4218982b2fd9bfaa1e53460958a727ede50f468d16dcb9f86fa4276728')}
Q=1<<48


def require(ok,reason):
    if not ok:raise ValueError(reason)


def projection(n):
    rows=[]
    for i in range(n):
        v=[.125]
        for j in range(1,32):
            d=math.cos((math.pi/n)*(i+.5)*j)*math.sqrt(2./n) if ((2*i+1)*j)%(2*n)!=n else 0.
            v.append(d*(math.sqrt(n)/8))
        rows.append(struct.pack('<32f',*v))
    return b''.join(rows)


def validate(doc,comparisons,destination=None):
    require(set(doc['sizes'])==set(PINS) and not doc['history_used'] and not doc['full_checkpoint'],'scope')
    decoded={}
    proofs={}
    for size,(n,expected) in PINS.items():
        item=doc['sizes'][size]
        raw=b64decode(item['payload_b64'],validate=True)
        require(item['width']==n and len(raw)==item['bytes']==4*(n+1),'length')
        require(sha256(raw).hexdigest()==item['row']==comparisons[size]['initial_row'],'witness')
        weights=struct.unpack('<'+str(n+1)+'f',raw)
        require(weights[-1]==.5 and all(map(math.isfinite,weights)),'bias')
        U=projection(n)
        require(sha256(U).hexdigest()==expected,'projection')
        columns=zip(*struct.iter_unpack('<32f',U),strict=True)
        delta=[]
        for j,column in enumerate(columns):
            true=math.fsum(v*w for v,w in zip(column,weights[:-1],strict=True))
            ideal=(Q//12+int(j-4<Q%12))/(2*Q) if 4<=j<16 else 0.
            delta.append(abs(true-ideal))
        leakage=sum(delta[:4]+delta[16:])
        require(len(delta)==32 and math.fsum(delta)<1e-6,'linear prior')
        decoded[size]=raw
        proofs[size]=dict(projection=expected,row=item['row'],bytes=len(raw),
                          input_coefficient_l1=math.fsum(delta),outside_slots_l1=leakage,
                          max_slot_error=max(delta),prior_mass_error=sum(abs((Q//12+int(i<Q%12))/Q-1/12)
                                                                     for i in range(12)))
    if destination is not None:
        destination.mkdir(exist_ok=False,parents=True)
        for size,data in decoded.items():
            path=destination/(size+'.pred.f32')
            with path.open('xb') as f:require(f.write(data)==len(data),'write')
            require(path.read_bytes()==data,'readback')
    return dict(sizes=proofs,verified_initial_readout=True,network_evaluated=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--directory',type=Path)
    v=cli.parse_args()
    initial=json.loads((OUT/'NEUTRAL.json').read_bytes())
    observed=json.loads((OUT/'EXPORT.json').read_bytes())
    print(json.dumps(validate(initial,observed,v.directory),indent=2,sort_keys=True,allow_nan=False))
