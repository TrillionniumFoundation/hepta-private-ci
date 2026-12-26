"""Four independent input types coupled by a common quality regime and target specification."""
import os
for var in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[var]="1"
from itertools import product
from pathlib import Path
from functools import lru_cache
import subprocess,json,sys,hashlib
import numpy as np
from language import WORDS

VOICES=("slt","rms","awb","kal16")
SCENES=np.array(list(product(range(4),repeat=4)))
TEST=(SCENES.sum(1)%4==0)
TR=SCENES[~TEST]
TE=SCENES[TEST]
COUNT=np.array([list(w.ljust(5,"_")) for w in WORDS[0]])
GX,GY=np.meshgrid(np.arange(24)-11.5,np.arange(24)-11.5)
XX,YY=np.meshgrid(np.arange(14)-6.5,np.arange(14)-6.5)


def flite(text,voice):
    import re
    if not re.fullmatch(r"[a-zA-Z .,?!-]+",text) or voice not in VOICES+("kal",):
        raise ValueError("unrecognized speech text or voice")
    # Use a file so punctuation never becomes filter syntax.
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as tmp:
        (Path(tmp)/"line.txt").write_text(text)
        p=subprocess.run(["ffmpeg","-v","error","-threads","1","-filter_threads","1","-f","lavfi","-i",
                  f"flite=textfile=line.txt:voice={voice}","-ac","1","-ar","16000","-f","s16le","-"],
                  capture_output=True,check=True,cwd=tmp)
    return np.frombuffer(p.stdout,"<i2")


@lru_cache(None)
def word(voice,digit):
    a=flite(WORDS[1][digit],voice).astype(float)/32768
    ids=np.flatnonzero(np.abs(a)>.013*np.max(abs(a)))
    wave=a[ids[0]:ids[-1]+1]
    return wave/np.sqrt(np.mean(wave**2))


def scene_mask(k,x,y):
    if k==0:
        return x*x+y*y<=1.
    if k==1:
        return np.maximum(abs(x),abs(y))<.91
    if k==2:
        return (y<=.90)&(y>=1.8*abs(x)-1.20)
    theta=np.arctan2(y,x)+np.pi/2
    return x*x+y*y<(.8+.29*np.cos(5*theta))**2


def observation(y,seed,shift=False):
    rng=np.random.default_rng(int(seed))
    # Shared burst plus idiosyncratic perturbations. The raw encoders never receive these values.
    state=rng.choice(3,p=[.2,.45,.35] if shift else [.40,.41,.19])
    t,a,i,v=np.clip(rng.normal(.18+.29*state,.26,4),.025,1.10)
    count=np.tile(COUNT[y[0]],(3,1))
    mask=rng.random(count.shape)<.10+.67*t
    alt=COUNT[rng.integers(0,4,count.shape),np.arange(5)]
    count[mask]=alt[mask]
    text=" ".join("".join(r) for r in count)
    voice="kal" if shift else VOICES[rng.integers(4)]
    speech=word(voice,int(y[1]))
    # Random duration and nonlinear time warp, zero-mean background and coloration.
    u=np.linspace(0,1,rng.integers(5856,7350))
    stretch=u+rng.normal(0.,.022)*np.sin(2*np.pi*u)
    s=np.interp(stretch,np.linspace(0,1,len(speech)),speech)
    s=s+rng.uniform(-.28,.3)*np.roll(s,1)+rng.normal(0,.06+.70*a,len(s))
    audio=np.zeros(8192)
    j=rng.integers(0,8192-len(s))
    audio[j:j+len(s)]=s
    audio=np.rint(30000*audio/np.max(abs(audio))).astype("<i2")
    dx,dy=rng.uniform(-1.8,1.8,2)
    rad=rng.uniform(6.8,9.4)
    im=scene_mask(y[2],(GX-dx)/rad,(GY-dy)/rad).astype(float)
    image=np.rint(255*(.16+.66*im+rng.normal(0,.08+.27*i,im.shape)).clip(0.,1.)).astype("u1")
    direction=np.array([(-1,0),(1,0),(0,-1),(0,1)])[y[3]]
    loc=rng.uniform(-1.5,1.5,2)+np.linspace(-3.6,3.6,12)[:,None]*direction
    loc+=rng.normal(0.,.15+.85*v,(12,2))
    raw=np.exp(-.38*((XX-loc[:,0,None,None])**2+(YY-loc[:,1,None,None])**2))
    frames=np.rint((.82*raw+rng.normal(.08,.07+.23*v,raw.shape)).clip(0.,1.)*255).astype("u1")
    return text,audio,image,frames


def encode(packet,j,detail):
    a=packet[j]
    if j==0:
        words=a.split()
        return np.mean([np.mean(COUNT==np.array(list(w)),axis=1) for w in words[:3 if detail else 1]],0)
    if j==1:
        raw=a.astype(float)/32768.
        if not detail:
            # Very low-cost summary of one central patch.
            return np.log(.01+abs(np.fft.rfft(raw[3840:4352]))[:224].reshape(8,28).mean(1))
        frames=np.lib.stride_tricks.sliding_window_view(raw,512)[::128][:60]
        z=abs(np.fft.rfft(frames*np.hanning(512),axis=1))[:,:224]
        u=np.log(.03+z.reshape(10,6,28,8).mean((1,3)))
        return (u-u.mean()).ravel()
    if j==2:
        shape=(a.astype(float)/255)>.5
        if not detail:
            return shape[2::6,2::6].astype(float).ravel()
        yy,xx=np.where(shape)
        x0,y0=int(round(xx.mean())) if len(xx) else 12,int(round(yy.mean())) if len(yy) else 12
        aligned=np.roll(shape,(12-y0,12-x0),axis=(0,1))
        return aligned.reshape(12,2,12,2).mean((1,3)).ravel()
    # Initial view uses three early frames. Recompute reads the same available clip.
    z=np.maximum(0,a[:12 if detail else 3].astype(float)/255.-.38)**2
    norm=z.sum((1,2))+.0001
    pos=np.stack([(z*g).sum((1,2))/norm for g in (XX,YY)],1)
    return np.linspace(-1,1,len(z))@pos/len(z)


def dataset(split):
    seed,reps,test,shift={"fit":(100,16,False,False),"policy":(200,20,False,False),
               "dev":(300,5,False,False),"test":(400,16,True,False),
               "shift":(500,16,True,True)}[split]
    truth=np.tile(TE if test else TR,(reps,1))
    seeds=seed*100000+np.arange(len(truth))
    features=[[[] for i in range(4)] for t in (0,1)]
    for y,s in zip(truth,seeds,strict=True):
        raw=observation(y,s,shift)
        for t in (0,1):
            for i in range(4):
                features[t][i].append(encode(raw,i,t))
    return truth,[[np.stack(x) for x in bank] for bank in features],seeds


def fit(x,y,penalty=.1):
    loc=x.mean(0)
    spread=x.std(0).clip(.0001)
    z=(x-loc)/spread
    gram=z.T@z
    gram.flat[::len(gram)+1]+=len(x)*penalty
    b=y.mean(0)
    return loc,spread,np.linalg.solve(gram,z.T@(y-b)),b


def read(params,x):
    center,scale,w,b=params
    return (x-center)/scale@w+b


def encoders(train):
    y,x,_=train
    return [[fit(x[t][j],np.eye(4)[y[:,j]],.16) for j in range(4)] for t in range(2)]


def scores(data,models):
    y,x,_=data
    s=np.array([[read(models[t][j],x[t][j]) for j in range(4)] for t in range(2)])
    return s.transpose(2,0,1,3)


if __name__=="__main__":
    from time import monotonic
    start=monotonic()
    models=encoders(dataset("fit"))
    dev=dataset("dev")
    print("dev",(scores(dev,models).argmax(-1)==dev[0][:,None]).mean(0),monotonic()-start)
