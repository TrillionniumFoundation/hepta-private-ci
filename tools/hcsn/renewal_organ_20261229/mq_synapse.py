"""Compile rank-cover features to a five-clock differential HCSN code."""
from pathlib import Path
from hashlib import sha256
import json,sys,math,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from core_small import step,check
COST=(1,2,4,8,16,-5,-8,4,1,-128)
BEGIN=368
END=BEGIN+41
TARGET=195
AMP=32
def seq(masks):
    masks=np.asarray(masks,dtype='i8')
    check(masks.ndim==2 and masks.shape[1]==4 and masks.min()>=0 and masks.max()<1024,'masks')
    z=np.zeros((len(masks),5,32),dtype='<f4')
    z[:,:,:14]=-1
    z[:,:4,:10]=2*((masks[:,:,None]>>np.arange(10))&1)-1
    for j in range(4):z[:,j,10+j]=1
    z[:,:,31]=1
    check(np.all((z*z).sum(-1)==15),'norm')
    return z

def pulses():
    # All-off reference and one pulse in each of the four positions.
    pre=np.full((5,5),-AMP,dtype='f4')
    for j in range(4):pre[j,j]=AMP
    b=r=np.full(5,.5,dtype='f4')
    for v in pre.T:b,r=step(b,r,v)
    response=6*(b-.375)
    delta=response[:4]-response[4]
    check(abs(delta).min()>.01,'pulse')
    return response

def rows(width,layers):
    inv=math.sqrt(15/64+1e-6)*8/math.sqrt(width)
    ref=pulses()
    dst=[0.]*41
    params={f'{name}.{part}':np.zeros((41,width) if part=='weight' else (41,),dtype='<f4')
            for name in ('drive','gate','time') for part in ('weight','bias')}
    params['gate.weight'][:,31]=256*inv
    params['gate.bias'][:]=-128
    params['drive.bias'][:]=-AMP
    for j in range(4):
        for k,value in enumerate(COST):
            i=10*j+k
            params['drive.weight'][i,k]=AMP*inv
            params['drive.weight'][i,10+j]=AMP*inv
            dst[i]=value*math.sqrt(layers)/float(ref[j]-ref[4])
    dst[-1]=-math.fsum(dst[:-1])
    params['output']=np.asarray(dst,dtype='<f4')
    return params

def fast(masks,width=1024,layers=24,no_gate=False,forget=False):
    w=rows(width,layers)
    z=seq(masks)
    x=z*np.float32(math.sqrt(width)/8)
    norm=np.sqrt((x*x).sum(-1,keepdims=True)/width+np.float32(1e-6))
    x=x/norm
    drive=x@w['drive.weight'][:,:32].T+w['drive.bias']
    gate=x@w['gate.weight'][:,:32].T+w['gate.bias']
    check((gate>100).all(),'role gate')
    b=r=np.full((len(z),41),.5,dtype='f4')
    for j in range(5):
        if forget:b=r=np.full_like(b,.5)
        b,r=step(b,r,drive[:,j])
    values=6*(b-.375)@w['output']*np.float32(layers**-.5)
    if no_gate:values[:]=0
    return values

def ideal(masks):
    z=np.asarray(masks,dtype='i8')
    return (((z[:,:,None]>>np.arange(10))&1)@np.asarray(COST)).sum(1)
def unit():
    rng=np.random.default_rng(1970)
    # Even incompatible masks that cannot be emitted by the parser are scored.
    basis=np.zeros((4096,4),dtype='i8')
    for k in range(4):basis[1024*k:1024*(k+1),k]=np.arange(1024)
    batch=np.concatenate([basis,rng.integers(0,1024,size=(4096,4))])
    records={}
    for width,layers in [(1024,24),(2048,30),(2560,38)]:
        v=fast(batch,width,layers)
        target=ideal(batch)
        records[width]=dict(peak=float(abs(v-target).max()),errors=int((np.rint(v)!=target).sum()),
           dropped=int((np.rint(fast(batch,width,layers,forget=True))!=target).sum()))
    return dict(taps=pulses().tolist(),n=len(batch),records=records)
if __name__=='__main__':print(json.dumps(unit(),sort_keys=True))
