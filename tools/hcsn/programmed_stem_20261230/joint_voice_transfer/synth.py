"""Direct formant-source alternatives. No file lookup except the exported bit page."""
from copy import deepcopy
from pathlib import Path
from hashlib import sha256
import numpy as np
from scope import speech,organ

PAGE='95ac8810da8332ecb7cddb683e73d08b7bf8a1a1e4b8e4de828aef1c15df3cd6'
RATE=16000


def load_page(path):
    raw=Path(path).read_bytes()
    if sha256(raw).hexdigest()!=PAGE:
        raise ValueError('source')
    h=speech.open_page(np.frombuffer(raw,'u1').reshape(2560,28),25248)
    day=[(26,36),(14,144),(13,88)]
    h.phones.extend([day,day+[(1,88)]])
    h.words.extend(['day','days'])
    return h


def cascade(x,cfg,bend=0.,seed=408):
    """Evaluate damped poles on harmonic tracks every four milliseconds."""
    n=len(x)
    t=np.arange(n)/RATE
    anchor=np.arange(0,n,64)
    pitch,swing,tail=cfg['pitch_hz']
    f=pitch+swing*np.sin(np.pi*t*RATE/n)+tail*t*RATE/n
    f+=1.4*np.sin(2*np.pi*4.7*t)+bend
    f+=.35*np.sin(2*np.pi*22*t)
    phase=np.cumsum(f*2*np.pi/RATE)
    h=np.arange(1,81)[None,:]
    hz=f[anchor,None]*h
    w=2*np.pi/RATE
    def poles(center,width):
        r=np.exp(-np.pi*width/RATE)
        return ((1-r)**2+4*r*np.sin(.5*w*(hz-center))**2)*(
                (1-r)**2+4*r*np.sin(.5*w*(hz+center))**2)
    power=np.ones_like(hz)
    for center,width in zip(x[anchor,:4].T,(95,115,165,220)):
        power*=poles(center[:,None],width)
    power*=poles(4450.,400.)
    window=.5+.5*np.cos(np.clip((hz-5400)/1700,0,1)*np.pi)
    amp=window*power**(-.4)/(1+(hz/1200)**1.2)
    amp/=np.sqrt(.5*(amp*amp).sum(1,keepdims=True))
    # Linear interpolation in time; no tokenwise FFT or measured spectral envelopes.
    pos=np.arange(n)//64
    mix=(np.arange(n)%64/64)[:,None]
    y=amp[pos]*(1-mix)+amp[np.minimum(pos+1,len(amp)-1)]*mix
    return np.sum(y*np.sin(phase[:,None]*h),axis=1)


def tuned(h):
    cfg=h.cfg
    cfg.update(transition_ms=20,pitch_hz=(116,15,-17))
    p=cfg['phones']
    for index,row in {
        9:(275,660,2220,3290,.45),
        11:(270,1510,2550,3420,.36),
        13:(403,2050,2590,3400,.82),
        14:(480,1920,2590,3400,.93),
        16:(650,1230,2470,3350,.95),
        19:(570,895,2450,3350,.93),
        21:(330,1110,2390,3270,.89),
        24:(355,920,2680,3450,.46),
        25:(555,1770,2480,3440,.94),
    }.items():
        p[index][:5]=row
    p[8]=[552,1730,2480,3400,0.,.125,2000,1500]
    p[6]=[320,1820,2510,3600,0.,.20,4950,1750]
    p[26]=[360,1720,2700,3450,.21,.095,3980,1100]
    h.phones[1]=[(9,64),(16,140),(11,104)]
    h.phones[2]=[(6,28),(8,48),(21,188)]
    h.phones[5]=[(4,96),(18,116),(13,76),(5,68)]
    h.phones[8]=[(14,132),(13,72),(0,56),(6,16)]
    h.phones[9]=[(11,64),(18,104),(13,80),(11,76)]
    h.phones[10]=[(9,68),(14,116),(13,56),(0,64),(6,20)]
    h.phones[11]=[(8,72),(25,124),(24,96),(23,44),(26,28)]
    h.phones[12]=[(5,88),(19,88),(13,100),(23,36),(26,24)]
    h.phones[13]=[(26,32),(13,68),(11,68),(18,100),(13,84),(23,44),(26,24)]


class Engine:
    def __init__(self,h,kind):
        self.h=deepcopy(h)
        self.kind=kind
        self.words={}
        self.fast=kind!='page'
        self.filter=kind in ('poles','both')
        if kind in ('art','both'):
            tuned(self.h)
        if self.fast:
            self.h.phones=[[(i,max(8,4*round(.74*n/4))) for i,n in row] for row in self.h.phones]

    def token(self,k):
        if not self.filter:
            return self.h.utter(k)
        if k not in self.words:
            cfg=self.h.cfg
            pad=[(0,cfg['edge_ms'])]
            x=organ._trajectory(pad+self.h.phones[k]+pad,cfg)
            levels=organ._envelope(x[:,4:6],cfg)
            tone=cascade(x,cfg)
            air=organ._turbulence(x[:,6],x[:,7],cfg['seed'],RATE)
            y=tone*levels[:,0]+air*levels[:,1]
            size=cfg['edge_ms']*RATE//1000
            ramp=np.sin(np.linspace(0,np.pi/2,size))**2
            y[:size]*=ramp
            y[-size:]*=ramp[::-1]
            y=np.diff(y,prepend=0.)*.15+y
            self.words[k]=np.rint(y*(cfg['pcm_peak']/max(abs(y)))).astype('<i2')
        return self.words[k]

    def render(self,line):
        h=self.h
        ids=[h.words.index(k) for k in line.split()]
        start=h.before*h.step
        segments=[]
        for j,k in enumerate(ids):
            if j:
                start+=(16 if self.fast else ((h.word_gap if j==1 else h.gap)*40))*16
            part=self.token(k)
            segments.append((start,part))
            start+=len(part) if self.fast else ((len(part)+639)//640)*640
        raw=np.zeros(start+h.after*h.step)
        for t,part in segments:
            raw[t:t+len(part)]=part
        noise=np.random.default_rng(h.seed).normal(size=len(raw)).clip(-h.clip,h.clip)
        return np.rint(raw+h.floor*noise).clip(-32768,32767).astype('<i2')
