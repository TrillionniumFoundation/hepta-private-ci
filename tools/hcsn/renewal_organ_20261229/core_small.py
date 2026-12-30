"""Dependency slice of frozen PERC. CPU NumPy, no torch or parent-generation code."""
import json,sys,base64,zlib,io,os,time
from pathlib import Path
from fractions import Fraction
from hashlib import sha256
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
HERE=Path(__file__).resolve().parent
PINS={"1":[498830,"86af4446dc9f24ee6f3cd2b11d04d03afc7ab6f3fce5aa46120179ca4623d374"],"01":[321898,"4872825985a8b8f6c78bca7f2a46357137350fddbf19a7043e4fb062180cb635"],"05":[436327,"a2863b7afebdf4f8e733bf6e149762c307b6893dccd9e51452d3f60ee4ef31b4"]}
SIZES={'0.1B':'01','0.5B':'05','1B':'1'}
ARM=('parent','spectral','first','last')
def check(ok,what):
    if not ok:raise ValueError(what)
def digest(b):return sha256(b).hexdigest()
def unpack(file,size):
    n,pin=PINS[SIZES[size]]
    check(file.stat().st_size==n,'length')
    data=file.read_bytes()
    check(digest(data)==pin,'bundle')
    obj=json.loads(data)
    check(obj['schema']=='hepta.joint.split.replacement.v1' and obj['base']['size']==size,'schema')
    groups={}
    for k,item in obj['replacements'].items():
        check(0<item['bytes']<140000000,'extent')
        raw=zlib.decompress(base64.b64decode(item['data'],validate=True))
        check(len(raw)==item['bytes'] and digest(raw)==item['raw_sha256'],'patch')
        with np.load(io.BytesIO(raw),allow_pickle=False) as f:
            arr={name:f[name] for name in f.files}
        check(all(v.dtype==np.dtype('<f4') and np.isfinite(v).all() for v in arr.values()),'F32')
        groups[k]=arr
        if k=='child':check(digest(raw)==obj['base']['body'],'body')
    check(set(groups)=={'child',*('page_'+k for k in ARM)},'branches')
    return obj['base'],groups

def _constants():
    d1=Fraction(5,9); d2=(1+4*d1)/9; s=Fraction(2,3)
    r=(3*d2-s*d1)/(3-s); j=2*(d2-r); k=1+2*(1-d2)
    w=3*j/5; u=(j+6*w)/5; b=(k/2+u-w)/3; a=k/4-b-u
    return float(a/b),float(u/b),float(w/b)
CALL_A,CALL_U,CALL_W=_constants()
CHANNEL_BIAS=.825
BOUNDARY_RATE=.75


CODES=np.array([[1 if (i>>j)&1 else -1 for j in range(3)] for i in range(8)],dtype=float)
SPECS={'0.1B':(1024,24),'0.5B':(2048,30),'1B':(2560,38)}
N=184
def stream(z,cal):
    check(z.ndim==2 and z.shape[1]==184 and len(z)>0 and np.isfinite(z).all(),'input')
    seq=np.zeros((len(z),18,32))
    for c,lo,hi,width,col,start,clk in [('v',0,64,8,0,0,23),('a',64,184,15,8,9,26)]:
        q=seq[:,start:start+8]
        u=z[:,lo:hi].reshape(-1,8,width)*.5
        u-=u**3*np.array(cal[c]['cubic'])[None,:,None]
        r=(u*u).sum(-1)
        check(r.max()<=1,'domain')
        q[:,:,col:col+width]=u
        q[:,:,clk:clk+3]=CODES
        q[:,:,29]=1.
        q[:,:,30]=np.sqrt(1-r)
    return seq.astype('<f4')
def step(b,r,pre):
    # The extracted time rows vanish. All 368 + 810 relevant rates use dt=0.525.
    dt=np.float32(.525)
    x=np.float32(.825)-pre
    y=x.clip(min=0)
    z=np.exp(-y)
    zz=z*z
    gap=-np.expm1(-y)
    call=(gap*gap*(CALL_A*(2+z)+CALL_U*(3+2*z+zz))+CALL_W*(y*zz*zz-gap)).clip(0,1)
    put=((1+3*y)*np.exp(-3*y)).clip(0,1)
    hit=np.where(x>=0,(.625+.5*y)*zz,1-.375*np.exp(2*x.clip(max=0))).clip(0,1)
    lam=.5+hit
    eq=.5/lam
    steady=(3*call+9*put+4*eq*hit)/16
    db=np.exp(-.75*dt);da=np.exp(-lam*dt)
    gap=(lam-.75)*dt
    near=abs(gap)<1e-4
    tail=np.where(gap>=0,db,da)*(-np.expm1(-abs(gap))/np.where(near,1,abs(gap)))
    integral=dt*np.where(near,db*(1+gap*(-.5+gap*(1/6-gap/24))),tail)
    g=.75*.25*hit*integral
    rb=-np.expm1(-.75*dt)*steady-g*eq
    ra=-np.expm1(-lam*dt)*eq
    return (db*b+g*r+rb).astype('<f4'),(da*r+ra).astype('<f4')

class Slice:
    def __init__(self,file,size):
        base,x=unpack(file,size)
        m=x['child']
        width,layers=SPECS[size]
        self.width=width
        self.scale=np.float32(layers**-.5)
        self.cal=base['calibration']
        self.size=size
        self.base=base['assigned']
        self.parent=base['body']
        def zero(a):check(not np.count_nonzero(a),'nonzero dependency')
        def top(name,n,j=None):
            raw=m[name]
            zero(raw[n:])
            if j is None:return raw[:n].copy()
            zero(raw[:n,j:])
            return raw[:n,:j].copy()
        self.p=top('input_projection.weight',32,32)
        check(m['blocks.0.out.weight'].shape==(width,width),'width')
        self.w=top('blocks.0.drive.weight',368,32)
        self.b=top('blocks.0.drive.bias',368)
        for j in ('0.time','0.gate','1.time','1.drive'):
            zero(m['blocks.'+j+'.weight'])
            if j!='1.drive':zero(m['blocks.'+j+'.bias'])
        self.out=top('blocks.0.out.weight',185,368)
        self.ob=top('blocks.0.out.bias',185)
        self.v=top('blocks.1.gate.weight',810,185)
        zero(m['blocks.1.gate.bias'])
        self.vb=top('blocks.1.drive.bias',810)
        self.h=top('blocks.1.out.weight',195,810)
        zero(self.h[:185])
        self.h=self.h[185:].copy()
        zero(m['blocks.1.out.bias'])
        for j in range(2,layers):
            for k in ('weight','bias'):
                t=m['blocks.%d.out.%s'%(j,k)]
                check(len(t)>=195,'protected')
                zero(t)
        self.pages={}
        for name in ARM:
            page=x['page_'+name]
            zero(page['w'][:,195:])
            self.pages[name]=(page['w'][:,:195].copy(),page['b'].copy())
        self.bytes=sum(q.nbytes for q in vars(self).values() if isinstance(q,np.ndarray))+sum(a.nbytes+b.nbytes for a,b in self.pages.values())

    def normalized(self,a):
        return a/np.sqrt(np.sum(a*a,axis=-1,keepdims=True)/self.width+np.float32(1e-6))

    def forward(self,z):
        seq=stream(z,self.cal)
        x=self.normalized(seq@self.p.T)
        drive=x@self.w.T+self.b
        b=r=np.full((len(z),368),.5,dtype='<f4')
        u=v=np.full(810,.5,dtype='<f4')
        for j in range(18):
            b,r=step(b,r,drive[:,j])
            if j<=8:u,v=step(u,v,self.vb)
            if j not in (8,17):continue
            check(not seq[:,j].any(),'blank read')
            h=(((6*(b-.375))*.5)@self.out.T+self.ob)*self.scale
            if j==8:
                gate=1/(1+np.exp(-(self.normalized(h)@self.v.T)))
                pose=(gate*(6*(u-.375)))@self.h.T*self.scale
                result=np.column_stack((h,pose))
            else:result[:,64:N]=h[:,64:N]
        check(np.isfinite(result).all() and result.dtype==np.dtype('<f4'),'field')
        return result
    def observe(self,h):
        scores={k:h@w.T+b for k,(w,b) in self.pages.items()}
        return scores
def decisions(s):
    return {k:v.reshape(-1,2,10).argmax(-1).astype('<i8') for k,v in s.items()}
def stamp(d):
    return digest(b''.join(d[k].astype('<i8').tobytes() for k in ARM))
