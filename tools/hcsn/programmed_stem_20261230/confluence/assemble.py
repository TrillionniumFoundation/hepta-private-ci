"""One address-coded 24-block stream, 28 raw readouts, full upstream storage format."""
import sys,math,json,tempfile
from pathlib import Path
from dataclasses import replace,asdict
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fields import D,ROLES,bank,bits,h,pack,make,K,N,M,L,W,C
from tier_intent.compile import sources
ETA=2.**-12
BETA=14.
S=slice(32,32+C)
TAGS=(2*bits(np.arange(32),5).astype('i2')-1).astype('<f4')
def inputs(ids):
    ids=np.asarray(ids)
    assert np.issubdtype(ids.dtype,np.integer) and ids.ndim==1 and ids.min()>=0 and ids.max()<32*K
    x=np.zeros((len(ids),32),'<f4');q=np.zeros_like(x)
    x[np.arange(len(ids)),ids%K//M]=1
    q[:,12:17]=TAGS[ids//K]
    q[:,20:27]=bank.CODES[ids%M]
    return np.vstack((x,q))
def planes(t):
    a,v=bank.compiler(W,L,N,'local')
    z=(t.astype('f8')*2-1).reshape(N,M,C).transpose(2,0,1)
    return np.ascontiguousarray((a@z)*(ETA/float(bank.G[0])),dtype='<f4').reshape(C,K)
def build_block(i,t):
    src,_,_,time,_=bank.compile_layout(W,L,N)
    drive=np.zeros((W,W),'<f4');drive[:,:N]=src[:,:N]
    gate=np.zeros_like(drive)
    rms=math.sqrt(12/W+1e-6)
    gate[:,12:17]=BETA*TAGS[i].astype(float)*rms
    gate[:,20:27]=np.tile(bank.CODES,(N,1))*math.log(bank.C)*rms
    bias=np.full(W,-(bank.P-1)*math.log(bank.C)-5*BETA,'<f4')
    out=np.zeros((32+C,W),'<f4')
    out[S]=planes(t)
    return {'drive.weight':drive,'drive.bias':np.zeros(W,'<f4'),
        'time.weight':np.zeros_like(drive),'time.bias':time,
        'gate.weight':gate,'gate.bias':bias,'out.weight':out,'out.bias':np.zeros(W,'<f4')}
def materialize(prog,store,raw,path):
    assert tuple(prog.FAMILIES)==ROLES
    base=prog.DirectProgram('0.1B')
    assert (base.config.width,base.config.layers)==(W,L)
    t=make(raw)
    assert h(t.tobytes())==json.loads((D/'FIELDS.json').read_bytes())['target']
    current=None;buf={}
    original={s.name:s for s in base.specs}
    changed={};covered={}
    def fill(spec,offset,n):
        nonlocal current,buf
        name=spec.name
        old=base.fill(original[name],offset,n)
        key,rest=name.split('.',1)
        if key=='blocks':
            layer,kind=rest.split('.',1)
            i=int(layer)
            if current!=i:
                buf=build_block(i,t[i])
                current=i
            matrix=buf[kind]
        elif key=='input_projection':
            matrix=np.eye(W,32,dtype='<f4') if rest=='weight' else np.zeros(W,'<f4')
        else:
            family,kind=rest.split('.')
            row=4*ROLES.index(family)
            matrix=np.eye(4,W,32+row,dtype='<f4')/ETA if kind=='weight' else np.zeros(4,'<f4')
        y=matrix.reshape(-1)[offset:offset+n]
        changed[key]=changed.get(key,0)+int(np.count_nonzero(old[:len(y)].view('u4')!=y.view('u4')))
        covered[key]=covered.get(key,0)+len(y)
        old[:len(y)]=y
        return old
    specs=[replace(s,assignment='tagged_hcsn_joint_01_v1') for s in base.specs]
    meta=dict(schema='hepta.research.tagged.01.v1',config=asdict(base.config),order=list(ROLES),
        source=base.compiler_hash,version=h(Path(__file__).read_bytes()),fields=h((D/'fields.py').read_bytes()),
        target=h(t.tobytes()),dtype='f32',eta=ETA,beta=BETA,gpu=False,authority='DENY_ALL')
    manifest=store.write_checkpoint(path,specs,fill,metadata=meta,max_chunk_bytes=8<<20)
    return dict(size='0.1B',counts=manifest['counts'],changed=changed,overwritten=covered,
       tensors=len(specs),metadata=meta,manifest=h((path/'manifest.json').read_bytes()),
       payloads=h(pack([[y['name'],y['payload_sha256']] for y in manifest['tensors']])))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    repo,raw,path=map(Path,sys.argv[1:])
    with tempfile.TemporaryDirectory() as td:
        prog,store=sources(repo,Path(td))
        print(json.dumps(materialize(prog,store,raw,path),indent=1,sort_keys=True))
