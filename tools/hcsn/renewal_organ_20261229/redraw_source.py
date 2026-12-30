"""Recreate the frozen per-class sensor scores without reading UCI labels."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from perception import predict
from unseen import check, BLOBS

BASE=Path(__file__).resolve().parent


def extract(root,field,source,output):
    x=source/'optdigits.tra'
    check(x,BLOBS[0])
    a=np.loadtxt(x,delimiter=',',usecols=range(64),dtype='u1')
    tr=json.loads((BASE/'results/transfer.json').read_text())
    frozen=(BASE/'results/blind.json').read_bytes()
    if sha256(a.tobytes()).hexdigest()!=tr['image_u8_sha256'] or sha256(frozen).hexdigest()!=tr['blind_sha256']:
        raise ValueError('source identity')
    images=a.reshape(-1,8,8).astype(float)/16
    parts=[predict(root,'0.1B',images[i:i+512],field) for i in range(0,len(images),512)]
    scores={k:np.concatenate(v) for k,v in zip(('child_dense','spatial_control'),zip(*parts),strict=True)}
    for k,v in scores.items():
        if not np.isfinite(v).all() or v.argmax(1).tolist()!=json.loads(frozen)['predictions'][k]:
            raise ValueError('prediction change')
    with output.open('xb') as f:
        np.savez(f,**scores)
    print({k:sha256(v.tobytes()).hexdigest() for k,v in scores.items()})


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for n in ('root','field','source','output'):
        p.add_argument(n,type=Path)
    extract(**vars(p.parse_args()))
