"""FP64 NumPy port of the pinned two-block state readout. Hand-filled parent."""
from fractions import Fraction as F
from pathlib import Path
from hashlib import sha256
import gzip,io
import numpy as np
ROOT=Path(__file__).resolve().parent
DIGITS_SHA='09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22'


def constants():
    d1=F(5,9)
    d2=(1+4*d1)/9
    s=F(2,3)
    r=(3*d2-s*d1)/(3-s)
    j=2*(d2-r)
    k=1+2*(1-d2)
    w=3*j/5
    u=(j+6*w)/5
    b=(k/2+u-w)/3
    a=k/4-b-u
    return tuple(map(float,(a/b,u/b,w/b)))


def sigmoid(z):return 1/(1+np.exp(-z))


def coeff(drive,clock):
    A,U,W=constants()
    dt=.05+.95*sigmoid(clock)
    x=.825-drive
    y=np.maximum(x,0.)
    z=np.exp(-y)
    zz=z*z
    gap=-np.expm1(-y)
    call=np.clip(gap**2*(A*(2+z)+U*(3+2*z+zz))+W*(y*zz*zz-gap),0,1)
    put=np.clip((1+3*y)*np.exp(-3*y),0,1)
    hit=np.clip(np.where(x>=0,(.625+.5*y)*zz,1-.375*np.exp(2*np.minimum(x,0))),0,1)
    lam=.5+hit
    eq=.5/lam
    steady=(3*call+9*put+4*eq*hit)/16
    db=np.exp(-.75*dt)
    da=np.exp(-lam*dt)
    g=(lam-.75)*dt
    near=np.abs(g)<1e-4
    tail=np.where(g>=0,db,da)*(-np.expm1(-np.abs(g))/np.where(near,1.,np.abs(g)))
    s=np.where(near,g,0.)
    integral=dt*np.where(near,db*(1+s*(-.5+s*(1/6-s/24))),tail)
    c=.75*.25*hit*integral
    rb=-np.expm1(-.75*dt)*steady-c*eq
    ra=-np.expm1(-lam*dt)*eq
    return db,c,rb,da,ra


def wave(kind):
    n=64
    idx=np.arange(n)
    lengths=4096-(idx*73)%1300
    t=np.arange(4096)%64
    base=np.cos(2*np.pi*2*t/64)
    if kind=='protected':base=np.sin(2*np.pi*2*t/64)
    if kind=='shift':base=np.cos(2*np.pi*3*t/64)
    scale=(.36+.24*(idx+.5*(kind=='hold'))/64)[:,None]
    raw=scale*base[None,:]+(.03+.01*(idx%4))[:,None]*np.sin(2*np.pi*4*t/64)
    pcm=np.rint(raw*32768)/32768
    return np.where(np.arange(4096)<lengths[:,None],pcm,0.),lengths


def digits():
    raw=(ROOT/'digits.csv.gz').read_bytes()
    if sha256(raw).hexdigest()!=DIGITS_SHA:raise ValueError('data identity')
    # Never load the class label.
    x=np.loadtxt(io.BytesIO(gzip.decompress(raw)),delimiter=',',usecols=range(64))
    if x.shape!=(1797,64) or not np.all((0<=x)&(x<=16)):raise ValueError('digits')
    x=x.reshape(-1,8,8)/16
    keys=(x[:,:,7].max(1)>0)
    a=np.arange(28)*8//28
    def view(z):
        image=z[:,a,:][:,:,a].reshape(len(z),-1)
        return image,np.full(len(z),784,dtype=np.int64)
    return dict(protected=view(x[~keys]),edit=view(x[keys][:64]),hold=view(x[keys][64:]))


def matrix(rows,cols,salt,denom):
    i,j=np.ogrid[:rows,:cols]
    return (((i+1)*(j+3)*17+i*11+13*j+salt)%31-15)/denom


def parameters(mode,outer=False):
    is_im=mode=='image'
    d=28 if is_im else 64
    out=784 if is_im else 4096
    # Sparse symmetric reference pair at layer 0. Input column 27 or 0 carries the key.
    proj=matrix(32,d,9,64)
    proj[:2]=0.
    proj[0,-1 if is_im else 0]=1.
    mats={'proj':proj}
    for layer in range(2):
        for k,tag in enumerate(('drive','time','gate','out')):
            m=matrix(32,32,layer*9+k,64 if tag!='out' else 128)
            b=matrix(1,32,layer*17+2*k,128)[0]
            if layer==0 and k<2:
                m[:2]=0.
                b[:2]=-.5 if k==0 else -2.5
                if k==0:m[0,0]=.5
            mats[str(layer)+tag]=(m,b)
    d1=matrix(64,128,3,128)
    d1[0,:]=0.
    d1[0,32:34]=(-2.,2.)
    b1=matrix(1,64,7,128)[0]
    b1[0]=0.
    # Parent has an empty final column. All other columns are hand-filled.
    w=matrix(out,64,23,4096)
    w[:,0]=0.
    b=np.full(out,-.2 if is_im else .01)
    if outer:b[:]=-.98 if is_im else .44
    mats.update(d1=d1,b1=b1,w=w,b=b)
    return mats


def hidden(mode,x,lengths,mats):
    data=x.reshape(-1,28,28) if mode=='image' else x.reshape(-1,64,64)
    x=data@mats['proj'].T
    last=np.full(len(x),27) if mode=='image' else (lengths-1)//64
    latent=[]
    for layer in range(2):
        def linear(v,tag):
            m,b=mats[str(layer)+tag]
            return v@m.T+b
        xn=x/np.sqrt(np.mean(x*x,axis=2,keepdims=True)+1e-6)
        db,g,rb,da,ra=coeff(linear(xn,'drive'),linear(xn,'time'))
        b=np.full((len(x),32),.5)
        ready=b.copy()
        bs,rs=[],[]
        for i in range(x.shape[1]):
            b,ready=(db[:,i]*b+g[:,i]*ready+rb[:,i],
                     da[:,i]*ready+ra[:,i])
            bs.append(b)
            rs.append(ready)
        bank=np.stack(bs,axis=1)
        latent.extend((bank[np.arange(len(x)),last],np.stack(rs,axis=1)[np.arange(len(x)),last]))
        if layer==0:x=x+2**(-.5)*linear(6*(bank-.375)*sigmoid(linear(xn,'gate')),'out')
    latent=np.concatenate(latent,axis=1)
    if not np.all((0<=latent)&(latent<=1)):raise ValueError('state')
    return np.tanh((2*latent-1)@mats['d1'].T+mats['b1'])


def encode(mode,x,lengths,mats):
    return np.vstack([hidden(mode,x[i:i+32],lengths[i:i+32],mats) for i in range(0,len(x),32)])
