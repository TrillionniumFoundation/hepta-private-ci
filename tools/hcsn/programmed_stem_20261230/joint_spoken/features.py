"""Fixed acoustic fields. No utterance numbers or speaker information enter the score path."""
from pathlib import Path
from waveform import pcm,need,pin
import sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'joint_hearing'))
import acoustic
import image

IMAGE='cba842bfdda5118b9791e83689dc19081d17585a083d084f108d116762173ce8'
BANK='88d6489bd9f8b3d28b21fd2eeb33145ce3a2cb91507e0d5163748b210e272923'
Q=2**24


class Reference:
    def __init__(self,page):
        b=Path(page).read_bytes()
        need(pin(b)==IMAGE)
        _,w,labels=image.restore(page)
        need(pin(w.tobytes())==BANK and np.array_equal(labels,np.arange(40)%10))
        bits=image.logical(np.frombuffer(b,'u1').reshape(image.SHAPE))[:24*1024*28]
        self.tau=image.Budget(bits.reshape(24,1024,28)).tau[2]/(Q*Q)
        self.w=w.astype('i8')
        self.labels=labels

    def kernel(self,query):
        z=(query.astype('i8')@self.w.T)/(Q*Q)
        groups=np.column_stack([z[:,self.labels==j].max(1) for j in range(10)])
        return np.exp(5*(z-1)),groups

    def prior(self,signals,backend='f64'):
        q=acoustic.old_window([w[:4096] for w in signals],backend)
        keys,s=self.kernel(q)
        return keys,s,q


def simple(u):
    return u/np.maximum(1.e-9,np.linalg.norm(u,axis=1,keepdims=True))


def pool(a,n=8):
    f=np.arange(len(a))
    t=np.linspace(0,len(a),n+1)[:,None]
    w=np.maximum(0,np.minimum(f+1,t[1:])-np.maximum(f,t[:-1]))
    return (w/w.sum(1,keepdims=True))@a


def filters(scale):
    # Triangles evenly spaced in mel. Sampling the spectrum above or below nominal bands
    # approximates changes in vocal tract length without synthesizing a new voice.
    f=np.arange(129)*8000/256
    breakpoints=(700*np.expm1(np.linspace(np.log1p(50/700),np.log1p(3750/700),34))*scale)
    f=f[:,None]
    b=breakpoints
    w=np.maximum(0,np.minimum((f-b[:-2])/(b[1:-1]-b[:-2]),(b[2:]-f)/(b[2:]-b[1:-1])))
    return w/np.maximum(1,w.sum(0,keepdims=True))


BANKS=[filters(v) for v in (.91,1.,1.09)]
COS=np.cos((np.arange(32)[:,None]+.5)*np.arange(1,16)*np.pi/32)*.25
WINDOW=np.hanning(200)


def describe(w):
    z=w.astype('f8')/32768
    z-=z.mean()
    z=np.pad(z,(0,(-(len(z)-200))%80))
    def frame(v):return np.lib.stride_tricks.sliding_window_view(v,200)[::80]
    power=(frame(z)**2).mean(1)
    floor=np.percentile(power,8)
    peak=power.max()
    active=np.flatnonzero(power>=max(min(2*floor,.08*peak),.0008*peak))
    need(len(active)>0)
    sel=slice(max(0,active[0]-2),active[-1]+3)
    z[1:]-=.95*z[:-1].copy()
    spec=np.abs(np.fft.rfft(frame(z)*WINDOW,n=256))**2
    loge=np.log(np.maximum(power[sel]/peak,1.e-5))
    out=[]
    for bank in BANKS:
        bands=spec@bank
        floor=np.percentile(bands,8,axis=0)
        p=np.maximum(bands-.80*floor,0)[sel]
        logp=np.log(np.maximum(p/max(1.e-9,p.max()),1.e-5))
        cep=logp@COS
        h=np.column_stack((cep/10,1+loge/5))
        h-=.70*h.mean(0,keepdims=True)
        h[:,-1]*=.5
        h=pool(h).clip(-1.6,1.6)
        spectral=logp-logp.mean(1,keepdims=True)
        spectral-=.85*spectral.mean(0,keepdims=True)
        grid=pool(spectral).reshape(8,16,2).mean(2)
        out.append(np.stack([h,grid]))
    return np.stack(out),float(peak/max(1.e-10,np.percentile(power,8)))


def fields(ref,waves):
    keys,old,raw=ref.prior(waves)
    rows,contrast=zip(*(describe(w) for w in waves))
    a=np.array(rows)
    n=len(waves)
    seq=a[:,:,0].reshape(-1,8,16)
    grid=simple(a[:,:,1].reshape(-1,128))
    h=acoustic.q24(acoustic.field(seq))
    similarity,aligned=ref.kernel(h)
    drive=simple(seq.reshape(-1,128))
    def frames(x):return x.reshape(n,3,-1)
    return dict(old=old,prior=keys,signed=frames(h/Q),mel=frames(grid),acoustic=frames(drive),
                taps=frames(similarity),aligned=frames(aligned),contrast=np.array(contrast))
