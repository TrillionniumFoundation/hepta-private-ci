"""Four chronological signed coordinate words to independent Q8 movement ports."""
from pathlib import Path
import sys,os,math,json,base64,hashlib
os.environ['OPENBLAS_NUM_THREADS']='1'
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
import numpy as np
import mq_synapse as syn
from core_small import step,SPECS
NAMES=('anchor','relative','middle','middle_shift','free','second','absolute','half','extended')
# Q7 base, optional second anchor, signed displacement, original source.
OPS=((2,0,0,0),(2,0,2,0),(1,1,0,0),(1,1,2,0),(0,0,2,2),(0,2,2,0),(0,0,2,0),(2,0,1,0),(2,0,3,0))
BIT=np.array([1<<i for i in range(9)]+[-512],dtype='i8')
def check(x,msg):
    if not x:raise ValueError(msg)
def digest(b):return hashlib.sha256(b).hexdigest()
def matrix(depth):
    gap=syn.pulses().astype('f8')
    scales=np.sqrt(float(depth))/(gap[:4]-gap[-1])
    raw=(np.array(OPS,dtype='f8')[:,:,None]*BIT*scales[None,:,None]).reshape(-1,40)
    return np.column_stack([raw,-raw.sum(1)]).astype('<f4')
def state(words,width,depth,forget=False):
    p=syn.rows(width,depth)
    q=syn.seq(words)
    x=q*np.float32(math.sqrt(width)/8)
    x/=np.sqrt((x*x).sum(-1,keepdims=True)/width+np.float32(1e-6))
    a=x@p['drive.weight'][:,:32].T+p['drive.bias']
    g=x@p['gate.weight'][:,:32].T+p['gate.bias']
    check((g>110).all()and not p['time.weight'].any()and not p['time.bias'].any(),'gate')
    b=r=np.full((len(words),41),.5,'f4')
    for j in range(5):
        if forget:b=r=np.full_like(b,.5)
        b,r=step(b,r,a[:,j])
    return 6*(b-.375)
def signed(q):
    return (q+512)%1024-512
def truth(u):
    return signed(u)@np.asarray(OPS,dtype='i8').T
def canonical(data):
    return (json.dumps(data,sort_keys=True,indent=1)+'\n').encode()
def freeze():
    o=dict(order=NAMES,ops=OPS,unit='inputs_Q7_outputs_Q8',ports={})
    for scale,(w,d)in SPECS.items():
        data=matrix(d).tobytes()
        o['ports'][scale]=dict(width=w,depth=d,sha=digest(data),f32=base64.b64encode(data).decode('ascii'))
    return canonical(o)
def recover(path,scale):
    q=path.read_bytes()
    check(q==freeze(),'bank')
    p=json.loads(q)['ports'][scale]
    b=base64.b64decode(p['f32'],validate=True)
    check(digest(b)==p['sha'],'coefficients')
    return np.frombuffer(b,'<f4').reshape(len(OPS),41)
def native_scan(u,scale,weights,forget=False):
    w,d=SPECS[scale];a=state(u,w,d,forget)
    return (a@weights.T)*np.float32(d**-.5)
def inspect(path):
    # Independent one-bit perturbations, then all 4x1024 word combinations in isolation.
    # A padded bit never fires unless both its own clock and own data are positive.
    out={}
    basis=np.zeros((41,4),dtype='i8')
    for j in range(40):basis[j+1,j//10]=1<<(j%10)
    probes=np.zeros((4096,4),dtype='i8')
    for j in range(4):probes[1024*j:1024*j+1024,j]=np.arange(1024)
    rng=np.random.default_rng(90437)
    rngs=np.vstack([rng.integers(0,1024,size=(32768,4)),np.array(list(__import__('itertools').product([0,1,511,512,513,1023],repeat=4)))])
    for scale,(w,d)in SPECS.items():
        f=recover(path,scale)
        values=state(basis,w,d)
        dv=values[1:]-values[0]
        check(np.count_nonzero(dv)==40 and np.all(np.diag(dv)!=0),'orthogonal')
        # Use exact dyadic products of the observed FP32 state, readout weights and depth factor.
        from fractions import Fraction as F
        convert=lambda x:F.from_float(float(x))
        damp=convert(np.float32(d**-.5))
        u=F(1,1<<24);gamma=100*u/(1-100*u)
        reports=[]
        for h,weights in enumerate(f):
            x=[convert(a)for a in weights]
            base=sum(a*convert(b)for a,b in zip(x,values[0]))*damp
            offset=[x[j]*(convert(values[j+1,j])-convert(values[0,j]))*damp-int(BIT[j%10])*OPS[h][j//10]for j in range(40)]
            upper=base+sum(v for v in offset if v>=0);lower=base+sum(v for v in offset if v<0)
            exact=max(abs(lower),abs(upper))
            # sum of largest possible individual product magnitudes
            size=sum(abs(x[j])*max(abs(convert(v))for v in values[:,j]) for j in range(41))*damp
            worst=exact+size*gamma
            check(worst<F(1,2),'whole cube margin')
            reports.append(dict(name=NAMES[h],bound=float(worst),exact=float(exact),sumabs=float(size)))
        z=state(probes,w,d)
        test=(z@f.T)*np.float32(d**-.5)
        check(np.array_equal(np.rint(test),truth(probes)),'individual')
        m=np.vstack([native_scan(q,scale,f)for q in np.array_split(rngs,9)])
        check(np.array_equal(np.rint(m),truth(rngs)),'joint')
        erased=native_scan(probes,scale,f,True)
        check(not np.rint(erased).any(),'without memory')
        out[scale]=dict(depth=d,width=w,tests=len(rngs),isolated=len(probes),
            maxerr=float(abs(m-truth(rngs)).max()),bound=reports,
            erased_changes=int(np.count_nonzero(truth(probes))),erased_peak=float(np.abs(erased).max()),
            signature=digest(np.rint(m).astype('<i2').tobytes()))
    return dict(scales=out,source=digest(Path(__file__).read_bytes()),weights=digest(path.read_bytes()))
if __name__=='__main__':
    path=HERE/'world_coords.json'
    if sys.argv[1:]==['--write']:path.open('xb').write(freeze())
    print(canonical(inspect(path)).decode(),end='')
