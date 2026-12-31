"""Write a differentiated V2 checkpoint. No examples or labels are inputs."""
import math,json,shutil,sys,subprocess,tempfile
from dataclasses import asdict,replace
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent),str(D.parent/'story_math')]
from tier_intent.compile import sources,digest,require,PINS
from stem_capacity import bank
from predict import deploy
from split import pack

N,F,P,R=11,128,23,32
ETA=2.**-12
S=slice(R,R+P)
SIZES=('0.1B','0.5B','1B')
def planes():
    b=subprocess.check_output(['node','--input-type=module','-e',
        "import {makeArithmetic} from './arithmetic.js';process.stdout.write(Buffer.from(makeArithmetic().weights().buffer))"],
        cwd=D.parent/'arithmetic_cell')
    require(sys.byteorder=='little' and digest(b)=='0be0ce6d4cfa0cfb6242db5cc5ed469f65275ec991c52a401752f198b542548d')
    w=np.zeros((P,N,F),'<f4')
    w[:5]=deploy()['guard']
    w[5:,:10]=np.frombuffer(b,dtype='<f4').reshape(18,10,128)
    return w

def edition(prog,core,w):
    d,L=core.config.width,core.config.layers
    split=d<N*F
    blocks=1+int(split)
    edits={}
    def put(name,row,x):
        assert name not in edits
        arr=np.ascontiguousarray(x,'<f4')
        edits[name]=row*(arr.shape[1] if arr.ndim==2 else 1),arr.ravel()
    lift=np.eye(d,32,dtype='<f4')
    put('input_projection.weight',0,lift)
    for i in range(L):
        key='blocks.'+str(i)+'.'
        clear=split and i==0
        start=0 if clear else R
        rows=d if clear else P
        out=np.zeros((rows,d),'<f4')
        if i<blocks:
            a=i*(d//F)
            b=min(N,a+d//F)
            k=(b-a)*F
            A,H,bias,time,_=bank.compile_layout(d,L,b-a)
            drive=np.zeros((k,d),'<f4')
            drive[:,a:b]=A[:,:b-a]
            gate=np.zeros_like(drive)
            gate[:,:27]=H
            put(key+'drive.weight',0,drive)
            put(key+'drive.bias',0,np.zeros(k))
            put(key+'time.weight',0,np.zeros_like(drive))
            put(key+'time.bias',0,time)
            put(key+'gate.weight',0,gate)
            put(key+'gate.bias',0,bias)
            out[R-start:R-start+P,:k]=np.float32(ETA*math.sqrt(L/30))*w[:,a:b,:].reshape(P,k)
        put(key+'out.weight',start,out)
        put(key+'out.bias',start,np.zeros(rows))
    for i,name in enumerate(prog.FAMILIES):
        r=min(4,P-4*i)
        if r<=0:break
        mat=np.zeros((r,d),'<f4')
        mat[np.arange(r),R+i*4+np.arange(r)]=1/ETA
        put('heads.'+name+'.weight',0,mat)
        put('heads.'+name+'.bias',0,np.zeros(r))
    return edits

def write(prog,store,size,path):
    core=prog.DirectProgram(size)
    w=planes()
    edits=edition(prog,core,w)
    specs={v.name:v for v in core.specs}
    assert set(edits)<=set(specs) and size in SIZES
    total=sum(v.numel for v in core.specs)
    require(shutil.disk_usage(path.parent).free>4*total+(512<<20))
    changed={};assigned={}
    def fill(spec,offset,count):
        key=spec.name
        old=core.fill(specs[key],offset,count)
        if key in edits:
            lo,x=edits[key]
            a=max(lo,offset)
            b=min(lo+len(x),offset+count)
            if b>a:
                new=x[a-lo:b-lo]
                buf=old[a-offset:b-offset]
                changed[key]=changed.get(key,0)+int(np.count_nonzero(buf.view('u4')!=new.view('u4')))
                assigned[key]=assigned.get(key,0)+len(new)
                buf[:]=new
        return old
    specs_out=[replace(v,assignment='joint_story_v1') if v.name in edits else v for v in core.specs]
    meta=dict(schema='hepta.research.joint_story_v1',size=size,source=PINS['head'],
            origin=prog.CURRENT_PROFILE,compiler=core.compiler_hash,writer=digest(Path(__file__).read_bytes()),
            config=asdict(core.config),activation='research_only',gpu=False,training=False,
            weights=digest(w.tobytes()),eta=ETA,order=list(prog.FAMILIES),
            used='stop/add/diff/mul/div, bits LE add[5] sub[5] mul[8], remaining 5 unsupported')
    m=store.write_checkpoint(path,specs_out,fill,metadata=meta,max_chunk_bytes=8<<20)
    assert assigned=={k:len(x) for k,(_,x) in edits.items()}
    by={}
    for k,n in changed.items():
        site=k.split('.')[2] if k.startswith('blocks.') else k.split('.')[0]
        by[site]=by.get(site,0)+n
    return dict(size=size,shape=[core.config.layers,core.config.width],counts=m['counts'],
        tensors=len(specs),edited_tensors=len(edits),overwritten=sum(assigned.values()),
        changed=sum(changed.values()),by_site=by,planes=meta['weights'],
        manifest=digest((path/'manifest.json').read_bytes()),
        payloads=digest(pack([[t['name'],t['payload_sha256']] for t in m['tensors']])))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    repo,size,output=sys.argv[1:]
    with tempfile.TemporaryDirectory() as td:
        prog,store=sources(repo,Path(td))
        print(json.dumps(write(prog,store,size,Path(output)),sort_keys=True,indent=1))
