"""Encode the physical 28-row head as one little-endian F32 tensor."""
import hashlib,json,struct
from pathlib import Path
import numpy as np
import sys

HERE=Path(__file__).resolve().parent
STEM=HERE.parent/'causal_stem_20261229'
sys.path.insert(0,str(STEM))
from infer import verified_model
from stem import check,digest
NAME='hepta.cell.head'


def encode(head):
    check(head.dtype==np.dtype('<f4') and head.ndim==2 and head.shape[0]==28 and
          np.isfinite(head).all(),'head')
    data=head.tobytes()
    info={NAME:dict(dtype='F32',shape=list(head.shape),data_offsets=[0,len(data)])}
    h=json.dumps(info,separators=(',',':')).encode()
    h+=b' '*(-len(h)%8)
    return struct.pack('<Q',len(h))+h+data


def sha(b):
    return hashlib.sha256(b).hexdigest()


def write(parent,model):
    b=encode(model.head)
    d=parent/(model.preset+'.safetensors')
    with d.open('xb') as f:f.write(b)
    check(d.read_bytes()==b,'disk')
    return dict(size=model.preset,weights=digest(model.head),sha256=sha(b),nbytes=len(b))


if __name__=='__main__':
    out=Path(sys.argv[1])
    out.mkdir(exist_ok=False)
    for size in ['0.1B','0.5B','1B']:
        print(json.dumps(write(out,verified_model(size))))
