"""Read bank 34 from the reconstructed F32 matrix and exercise old and new consumers."""
import sys,json
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E),str(E/'joint_distribution')]
from codec import pack,unpack,require,digest,SPLIT,HEADER,SIZE,TOTAL
from run import project,K
from quantity_symbolic import Solver,image
from quantity_algebra.program import Reader

def load_prior(work):
    obj=K.load('10')
    b=obj[1]
    a=np.fromfile(work/'binding/algebra_image.u8','u1').reshape(b.shape)
    require(K.sha(a)=='94a2a33a87c8054a5abaf275fe1793935839efa4fcc9cebb9159bcf575f500cc','algebra base')
    a[33]=np.fromfile(work/'expiry/robust_dense.u8','u1').reshape(b[33].shape)
    require(K.sha(a)=='b963173ec2ae87ab3bbd2a82aed8bf367cf4ee38ee0691e14e4010bf9b60e73d','base')
    b[:]=a
    return obj

def freeze(path,data):
    if not path.exists():
        with path.open('xb') as f:f.write(data)
    require(path.read_bytes()==data,'different file '+path.name)

def test(obj,output=None):
    _,b,*_=obj
    parent=K.sha(b)
    old=b[34].copy()
    payload=bytes(image())
    b[34]=pack(old,payload)
    matrix,score=project(obj,None,34)
    field=(score>0).astype('u1')
    require(np.array_equal(field,b[34]),'materialized signs')
    old_read,new_read=unpack(field)
    require(np.array_equal(old_read,old) and new_read==payload,'different view')
    count=int(Reader(old_read).live.sum())
    require(count==89 and Solver(new_read).answer('解方程3x+2=17')=='5','readers')
    if output:
        output.mkdir(exist_ok=True,parents=True)
        freeze(output/'symbolic.bin',new_read)
        freeze(output/'symbolic34.f32',matrix.tobytes())
        freeze(output/'symbolic34.u8',field.tobytes())
        freeze(output/'legacy34.u8',old_read.tobytes())
    n=HEADER.unpack_from(np.packbits(field,bitorder='little').tobytes())[3]+HEADER.size
    tests=[0,39,66,95,96,127,n*8-1,n*8,SPLIT*8-1,SPLIT*8,SPLIT*8+8488,
           SPLIT*8+8489,(SPLIT+SIZE)*8,TOTAL*8-1]
    for pos in tests:
        mutant=field.copy()
        mutant.flat[pos]^=1
        try:unpack(mutant)
        except ValueError:continue
        raise ValueError('changed record accepted')
    final=K.sha(b)
    b[34]=old_read
    require(K.sha(b)==parent,'rollback')
    b[34]=field
    return dict(parent=parent,image=final,rollback=parent,field=K.sha(field),matrix=K.sha(matrix),
                elements=int(matrix.size),minimum=float(abs(score).min()),valid=len(score),
                old=K.sha(old_read),programs=count,extra=digest(new_read),old_bytes=n,
                extra_bytes=SIZE,reserved_bytes=TOTAL-n-SIZE,mutation_rejections=len(tests),
                changed_bits=int((old!=field).sum()),bit_errors=0)
if __name__=='__main__':
    w=Path(sys.argv[1])
    print(json.dumps(test(load_prior(w),w/'binding'),indent=1,sort_keys=True))
