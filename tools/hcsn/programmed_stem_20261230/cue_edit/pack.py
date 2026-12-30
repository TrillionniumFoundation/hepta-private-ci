"""Materialize a sparse self-edit from authored templates only. Never read probes or tests."""
from pathlib import Path
from hashlib import sha256
import json,sys,struct,zlib,base64
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from selective_edit import design as D


def pack(weights):
    banks,profile=D.build(weights)
    D.require(sha256(D.encoded(profile)).hexdigest()=='dff526a41dd5a3692399e2e670a4e10cd6f6e95b199429973b4531aaa553b6ba','lock')
    parent=b''
    delta=b'HSCDEL01'
    for m,extra in zip(D.MODES,[18,11,0],strict=True):
        (w,y),(z,c)=banks[m]
        D.require(len(w)==40 and len(z)==40+extra and np.array_equal(w,z[:40]),'shape')
        D.require(np.array_equal(y,np.arange(40)%10) and np.array_equal(c[:40],y),'order')
        parent+=w.astype('<i4').tobytes()
        delta+=struct.pack('<IQ',extra,profile['modes'][m]['threshold'])
        delta+=c[40:].astype('u1').tobytes()+z[40:].astype('<i4').tobytes()
    D.require(sha256(parent).hexdigest()=='9ed739d908da806c021146b0e6eff25644555d5ca663f5b27ef481e04b884ab5','parent')
    return delta


if __name__=='__main__':
    raw=pack(Path(sys.argv[1]))
    print(len(raw),sha256(raw).hexdigest(),file=sys.stderr)
    print(base64.b64encode(zlib.compress(raw,9)).decode())
