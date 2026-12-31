"""Explicit time-varying tract and source weights conditioned on the projection's phones."""
import numpy as np
from projection import Bank,RATE

# Changes to F1..F4 (Hz), voiced and turbulent pressure (thousandths), frication center and width.
SHIFT={
  1:(-60,10,0,0,55,50,200,400),
  2:(0,0,0,0,0,40,180,190),
  3:(0,0,0,0,0,-35,-200,200),
  4:(0,0,0,0,0,5,-280,240),
  5:(-15,20,0,0,10,20,-150,50),
  6:(0,0,0,0,0,55,300,200),
  7:(0,0,0,0,0,15,350,110),
  8:(0,0,0,0,0,35,-200,100),
  9:(-20,-55,0,0,5,0,0,0),
  10:(-55,-45,10,0,140,0,0,0),
  11:(-10,285,245,0,-20,0,0,0),
  12:(0,60,20,0,0,0,0,0),
  13:(20,-20,-10,0,0,0,0,0),
  14:(30,-90,40,0,0,0,0,0),
  15:(-15,20,-30,0,0,0,0,0),
  16:(-25,60,60,0,0,0,0,0),
  18:(-60,50,0,0,0,0,0,0),
  19:(30,45,20,0,0,0,0,0),
  21:(-10,155,20,0,0,0,0,0),
  22:(0,0,0,0,50,60,280,150)
}
# Per projected word, multiply the original phone durations by these percentages.
TIME={
  0:(103,69,75,86,85,76),
  1:(94,93,86),
  2:(87,93,85),
  3:(87,96,91),
  4:(95,80,95),
  5:(101,100,90,120),
  6:(110,80,113,87,100),
  7:(102,81,90,55,96),
  8:(71,68,90,94,56),
  9:(73,124,118,214),
  10:(98,69,82,90,94,66),
  12:(74,71,80,84,54),
  13:(95,68,80,104,102,101,144)
}


def profiles(bank,move):
    table=bank.ph.copy()
    if move:
        for k,row in SHIFT.items():
            t=np.array(row,dtype='f8')
            t[4:6]*=.001
            table[k]+=t
    return table


def curve(seq,ph,blend,rate):
    # Interpolate pressure over short onsets, shape over longer vowel glides.
    n=np.cumsum([0]+[round(t*16/rate) for k,t in seq])
    knots=[]
    for i,(k,_) in enumerate(seq):
        row=ph[k]
        dur=n[i+1]-n[i]
        a=0 if k in (0,23) else min(.45*dur,16*blend)
        g=min(.35*dur,150 if k not in (6,7,22) else 48)
        knots.append((n[i]+a,n[i+1]-a,n[i]+g,n[i+1]-g,k))
    at=np.arange(n[-1])
    d=np.array(knots)
    fgrid=d[:,:2].reshape(-1)
    ggrid=d[:,2:4].reshape(-1)
    ks=np.repeat(d[:,-1].astype(int),2)
    freq=[]
    for col in range(4):
        # Suppress transitions through a fictitious neutral resonance during silence.
        use=~np.isin(ks,[0,23])
        freq.append(np.interp(at,fgrid[use],ph[ks[use],col]))
    amp=[np.interp(at,ggrid,ph[ks,col]) for col in [4,5]]
    air=[np.interp(at,ggrid,ph[ks,col]) for col in [6,7]]
    nasal=np.interp(at,ggrid,(ks==11).astype('f8'))
    return np.stack(freq+amp+air+[nasal],axis=1)


def filter_frames(track,source,air,bandwidth,tilt,loss,nose):
    # 32 ms raised cosine overlap-add, 4 ms hop. The excitation is continuous.
    n=len(track)
    fft=512
    hop=64
    ix=np.arange(0,n,hop)
    center=track[ix]
    freq=np.fft.rfftfreq(fft,1/RATE)[None,:]
    angle=2*np.pi/RATE
    win=np.hanning(fft)
    def frames(values):
        return np.lib.stride_tricks.sliding_window_view(np.pad(values,fft//2),fft)[ix]
    def stft(x):
        return np.fft.rfft(frames(x)*win)
    poles=np.ones((len(ix),freq.shape[1]))
    for k,w in enumerate(list(bandwidth)+[410]):
        cf=center[:,k,None] if k<4 else 4440.
        r=np.exp(-np.pi*w/RATE)
        plus=(1-r)**2+4*r*np.sin(.5*angle*(freq+cf))**2
        minus=(1-r)**2+4*r*np.sin(.5*angle*(freq-cf))**2
        poles*=np.power(plus*minus,-.5*loss)
    poles*=np.power(1+(freq/630)**2,-.5*tilt)
    poles*=1-center[:,8,None]*(.91*np.exp(-.5*((freq-1060)/510)**2))
    if nose:
        # Nasal murmur, antiresonance and weak high resonances.
        poles*=1-center[:,8,None]*nose*(1-.012-.988*np.exp(-.5*((freq-247)/130)**2))
    poles[:,0]=0
    p=np.exp(-.5*((freq-center[:,6,None])/center[:,7,None])**2)
    p*=np.minimum(1,freq/1450)
    response=[]
    for X in (stft(source)*poles,stft(air)*p):
        v=np.fft.irfft(X)
        v/=np.maximum(np.sqrt(np.mean(v**2,axis=1,keepdims=True)),1e-10)
        out=np.zeros(n+fft)
        for start,row in zip(ix,v):
            out[start:start+fft]+=row*win
        response.append(out[fft//2:fft//2+n]/(fft/hop*np.mean(win**2)**.5))
    return response


class Synth:
    def __init__(self,page,*,move=True,stretch=True,pace=1.,gap=58,base=0,
                 loss=.85,tilt=.65,blend=31,stress=1.,breath=.027,fric=1.,lift=0.,nose=0.):
        self.bank=Bank(page)
        self.ph=profiles(self.bank,move)
        self.nose=nose
        self.time=TIME.copy()
        self.stretch=stretch
        self.pace,self.gap,self.base=pace,gap,base
        self.loss,self.tilt,self.blend,self.stress=loss,tilt,blend,stress
        self.breath,self.fric,self.lift=breath,fric,lift

    def steps(self,ids):
        b=self.bank
        seq=[(0,b.edge+20)]
        for j,i in enumerate(ids):
            if j:
                seq.append((0,self.gap*(1.5 if j==1 else 1)))
            row=b.steps[i]
            weights=self.time.get(i) if self.stretch else None
            for t,(k,n) in enumerate(row):
                if weights:
                    n=n*weights[t]/100
                    if i==9 and t==3:k=11  # /n/, not a stop closure.
                seq.append((k,n))
        seq.append((0,b.edge+20))
        return seq

    def render(self,ids):
        b=self.bank
        seq=self.steps(ids)
        track=curve(seq,self.ph,self.blend,self.pace)
        n=len(track)
        t=np.arange(n)/RATE
        u=np.arange(n)/n
        f,peak,fall=b.pitch
        accent=0
        s=0
        for k,d in seq:
            if k in (12,14,15,16,18,19,20,21):
                where=(s+d*.35)*.001/self.pace
                accent=accent+(peak*.61)*np.exp(-.5*((t-where)/.081)**2)
            s+=d
        pitch=f+self.base+self.stress*(accent+fall*u+1.4*np.sin(2*np.pi*4.7*t))
        rng=np.random.default_rng(b.seed)
        phase=np.cumsum(pitch*(1+rng.normal(0,.004,n))/RATE)
        cycle=np.where(np.diff(phase%1)<0)[0]+1
        part=(phase[cycle]%1)*RATE/pitch[cycle]
        source=np.zeros(n)
        source[cycle]=1-part
        source[cycle-1]=part
        source+=rng.normal(0,self.breath*.08,n)
        tone,noise=filter_frames(track,source,rng.standard_normal(n),
                                 b.width,self.tilt,self.loss,self.nose)
        y=tone*track[:,4]+self.fric*noise*track[:,5]
        y+=self.lift*np.diff(y,prepend=0)
        y=np.tanh(y*.43)
        y=np.pad(y*b.level/np.max(np.abs(y)),(3200,3840))
        e=np.random.default_rng(b.dither).standard_normal(len(y))
        return np.rint(y+b.floor*e.clip(-b.clip,b.clip)).clip(-32768,32767).astype('<i2')

    def __call__(self,line):
        return self.render([self.bank.words.index(w) for w in line.split()])
