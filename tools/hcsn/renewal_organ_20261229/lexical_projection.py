"""Position-sensitive event code for the same PERC numerical carrier."""
import sys,json,struct,math,base64
from pathlib import Path
from hashlib import sha256
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import mq_synapse as syn
from core_small import step,check,SPECS
def digest(b):return sha256(b).hexdigest()
def generate(layers):
    # All-off reference cancels the state at the last clock.
    ref=syn.pulses().astype('f8')
    a=[0.]*41
    for j in range(2):
        for k in range(6):
            a[j*10+k]=(1<<(6*j+k))*math.sqrt(layers)/(ref[j]-ref[4])
    a[-1]=-math.fsum(a[:-1])
    return np.asarray(a,dtype='<f4')
def pack():
    out={}
    for k,(m,n)in SPECS.items():
        raw=generate(n).tobytes()
        out[k]=dict(layers=n,width=m,f32=base64.b64encode(raw).decode(),sha=digest(raw))
    return (json.dumps(out,sort_keys=True,indent=1)+'\n').encode()
def load(path,size):
    table=json.loads(path.read_bytes())[size]
    raw=base64.b64decode(table['f32'],validate=True)
    check(digest(raw)==table['sha'] and len(raw)==164,'parameter file')
    return np.frombuffer(raw,dtype='<f4').copy()
def masks():
    x=np.arange(4096)
    return np.stack([x%64,x//64,0*x,0*x],1)
def emit(path,size):
    w,l=SPECS[size]
    vals=load(path,size)
    check(vals.tobytes()==generate(l).tobytes(),'readout')
    role=syn.rows(w,l)
    inp=syn.seq(masks())*np.float32(math.sqrt(w)/8)
    norm=np.sqrt((inp*inp).sum(-1,keepdims=True)/w+np.float32(1e-6))
    drive=inp/norm@role['drive.weight'][:,:32].T+role['drive.bias']
    gate=inp/norm@role['gate.weight'][:,:32].T+role['gate.bias']
    check((gate>100).all(),'gates')
    def run(reset):
        b=r=np.full((len(inp),41),.5,dtype='f4')
        for j in range(5):
            if j and reset:b=r=np.full_like(b,.5)
            b,r=step(b,r,drive[:,j])
        return (6*(b-.375)@vals)*np.float32(l**-.5)
    out,erased=run(False),run(True)
    code=np.rint(out).astype('<u2')
    delta=np.abs(out-np.arange(4096))
    check(np.isfinite(out).all()and np.max(delta)<.25,'lexeme separation')
    forget=np.rint(erased).astype('<i8')
    d=dict(size=size,all=4096,max_error=float(delta.max()),distinct=len(set(map(int,code))),
        equal=int((code==np.arange(4096)).sum()),sha=digest(code.tobytes()),
        reset_equal=int((forget==np.arange(4096)).sum()),reset_unique=len(set(map(int,forget))),
        changed_if_swapped=int((code.reshape(64,64)!=code.reshape(64,64).T).sum()))
    return code,forget,d
if __name__=='__main__':
    p=Path(sys.argv[1])
    b=pack()
    if not p.exists():
        with p.open('xb')as f:f.write(b)
    check(p.read_bytes()==b,'id')
    print(json.dumps(dict(source=digest(Path(__file__).read_bytes()),weights=digest(b),
              checks=[emit(p,k)[2]for k in SPECS]),sort_keys=True,indent=1))
