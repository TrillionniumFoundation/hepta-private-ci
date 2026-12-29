"""Generate label-free initial PRED rows from declared widths and the fixed HIA programs."""
from base64 import b64encode
import argparse
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from packer import Native,LANES,GRID,Q,state_masses,sha,check,np
from transport import PINS,row

# These identities are checks after synthesis. They contain no source coefficient values.
PROJECTIONS={
    1024:'11d37542d32c3d95b412887e3997553d53af56d2d8259f947d64f688a1073017',
    2048:'18af31114b990917128d4fa54d4deaadac84bb8cba295df5d7a6f4bc161c35e6',
    2560:'4918a67f93051d698041735a1f8d2f8537027180feb93ef1f8bde300b2df55a7'}


def initial(program,width):
    # Use the analytical DCT-II direction formula directly. No model files are read.
    x=np.arange(width)
    j=np.arange(4,16)[:,None]
    basis=np.cos((math.pi/width)*(x+.5)*j)*math.sqrt(2./width)
    basis[((2*x+1)*j)%(2*width)==width]=0
    L=math.sqrt(width)/8
    U=np.ascontiguousarray(L*basis.T,dtype='<f4')
    identity=sha(U.tobytes())
    check(identity==PROJECTIONS[width],'input projection synthesis')
    uc=np.ascontiguousarray(np.rint(U.astype(float)/(2*L*L)*GRID),dtype='<i8')
    dc=np.zeros((width,12),dtype='<i8')
    floor,remainder=divmod(Q,12)
    balanced=tuple(floor+int(i<remainder) for i in range(12))
    check(balanced==row([1.]*12)[0],'initial tie convention')
    mass=np.tile(np.asarray(balanced,dtype='<u8'),(LANES,1))
    extra,signs=state_masses(np.zeros((3,LANES,8)))
    # A zero state correction has zero signed coordinates for every output direction.
    # The bridge has fixed batch dimensions. Every lane encodes the same prior exactly.
    words,_=program.materialize(uc,dc,mass,extra,signs)
    data=words[0,0].tobytes()
    check(all(v.tobytes()==data for v in words.reshape(-1,width+1)),'unique row')
    check(words[0,0,-1]==.5 and np.isfinite(words).all(),'header')
    return data,identity


def build(repo,destination=None):
    sys.path.insert(0,str(repo.resolve()))
    sizes={}
    if destination is not None:destination.mkdir(exist_ok=False,parents=True)
    with TemporaryDirectory() as d:
        program=Native(repo,Path(d))
        for name,(n,layers,parent) in PINS.items():
            data,identity=initial(program,n)
            if destination is not None:
                path=destination/(name+'.pred.f32')
                with path.open('xb') as f:check(f.write(data)==len(data),'write')
                check(path.read_bytes()==data,'reread')
            sizes[name]=dict(size=name,width=n,layers=layers,compatible_first_parent=parent,
                             input_projection_slice=identity,num_values=n+1,bytes=len(data),
                             row=sha(data),payload_b64=b64encode(data).decode('ascii'))
        return dict(sizes=sizes,packer=program.artifact,mixture=program.api.rinfo,
                    dtype='<f4',layout='heads.PRED.weight[0,:] followed by heads.PRED.bias[0]',
                    feature_layout='encoded slots 4 through 15 contain twice each forecast minus one',
                    history_used=False,original_model_files_read=False,trained=False,full_checkpoint=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('repo',type=Path)
    cli.add_argument('--physical-dir',type=Path)
    a=cli.parse_args()
    print(json.dumps(build(a.repo,a.physical_dir),indent=2,sort_keys=True,allow_nan=False))
