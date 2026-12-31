"""Two immutable editions. Only the build side imports the field authors."""
from pathlib import Path
from hashlib import sha256
import sys,json,zlib,base64
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'joint_patch')]
from six import restore,append,freeze
from run import K,project
BANKS=[29,33,34,35,36,37]
SIX='ac728d640c26ed25dda753589e9028dc2b61f43300c2fd2c35b9f179e404a6d0'
NEXT='8d4ae78cf0c71efde6c64584836b9052b45fb30300dc68820ecc94e9cc7e4858'
def encode(a):
    return base64.b64encode(zlib.compress(np.packbits(a,bitorder='little').tobytes(),9))+b'\n'

def build(path,output):
    obj,_=restore()
    r=append(obj)
    b=obj[1]
    parent=K.load('10')[1]
    changed=np.flatnonzero(np.any(parent!=b,axis=(1,2))).tolist()
    assert changed==BANKS and K.sha(b)==SIX
    output.mkdir(parents=True,exist_ok=True)
    data=encode(b[BANKS])
    freeze(output/'parent.b64',data)
    report=dict(tier='10',seed=K.MANIFEST['10'],base=K.sha(parent),banks=BANKS,
                parent=SIX,linked=NEXT,encoded=K.sha(data),encoded_bytes=len(data),
                matrices={},external_actions=0)
    for layer in BANKS:
        matrix,score=project(obj,None,layer)
        assert np.array_equal(score>0,b[layer])
        report['matrices'][str(layer)]=K.sha(matrix)
    old=b[34].copy()
    raw=np.fromfile(path/'learned34.u8','u1').reshape(2560,28)
    assert K.sha(raw)=='c200aa21c2c134d9e8201533d8b943f54c99472929affca039bf8a63be26d817'
    b[34]=raw
    assert K.sha(b)==NEXT
    diff=np.flatnonzero(old!=raw)
    assert len(diff)==116 and diff.min()>=44336 and diff.max()<50336
    matrix,score=project(obj,None,34)
    assert matrix.tobytes()==(path/'learned34.f32').read_bytes() and np.array_equal(score>0,raw)
    patch=encode(raw.ravel()[44336:50336])
    freeze(output/'next.b64',patch)
    report.update(changed=len(diff),replacement=K.sha(matrix),delta=K.sha(patch),delta_bytes=len(patch))
    freeze(output/'MODEL.json',(json.dumps(report,sort_keys=True,indent=1)+'\n').encode())
    return report

if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    print(json.dumps(build(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=1))
