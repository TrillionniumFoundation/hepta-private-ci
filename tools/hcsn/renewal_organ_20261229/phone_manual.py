"""Five vowel landmarks and eight articulation cues. Direct weights, 8 kHz."""
import numpy as np

# IPA-inspired resonances in Hz. The transitions are written explicitly.
FORMANTS={
    'ee':(290,2320,3010),'ih':(425,1990,2600),'eh':(595,1820,2510),
    'ei':(470,2040,2650),'aa':(760,1320,2510),'ah':(640,1190,2400),
    'ao':(510,890,2440),'oh':(435,925,2380),'oo':(330,1060,2270),
    'rr':(435,1320,1680),'nn':(270,1450,2500),'ww':(295,780,2240),
    'uh':(465,1280,2440),'er':(490,1450,1830)}
TRACKS=[
    ('ee','ih','er','oh','oo'), # zero
    ('ww','ah','ah','ah','nn'), # one
    ('uh','oo','oo','oo','oo'), # two
    ('rr','rr','ih','ee','ee'), # three
    ('ao','ao','ao','oh','rr'), # four
    ('aa','aa','aa','ei','ih'), # five
    ('ih','ih','ih','ih','ih'), # six
    ('eh','eh','eh','uh','nn'), # seven
    ('eh','ei','ei','ih','ee'), # eight
    ('nn','aa','aa','ei','nn')] # nine

# onset air, tail air, mid air, low-energy onset, final low vowel resonance,
# start low resonance, energy valley, length relative to .5 seconds.
TARGETS=np.array([
 [.56,.03,.05,.48,.46,.22,.42,1.00],
 [.05,.05,.03,.17,.82,.72,.10,.69],
 [.53,.05,.02,.34,.44,.42,.06,.62],
 [.38,.03,.02,.34,.28,.45,.06,.73],
 [.31,.04,.02,.30,.36,.37,.05,.77],
 [.32,.20,.02,.25,.21,.20,.05,.83],
 [.89,.87,.02,.60,.24,.27,.06,.90],
 [.88,.02,.17,.57,.76,.19,.53,1.02],
 [.02,.44,.03,.04,.23,.23,.04,.60],
 [.04,.04,.02,.18,.81,.70,.24,.80]])
STRENGTH=np.array([2.3,2.3,.9,.95,1.4,1.1,1.2,1.6])
# In each frame the pre-emphasized signal is reduced to 20 triangular bands.
HZ=np.arange(257)*8000/512
BINS=np.geomspace(1+65/700,1+3950/700,22)*700-700
LEVELS=BINS[1:-1]
FILTER=np.maximum(0,np.minimum((HZ[None]-BINS[:-2,None])/(LEVELS-BINS[:-2])[:,None],
    (BINS[2:,None]-HZ[None])/(BINS[2:]-LEVELS)[:,None]))
FILTER/=FILTER.sum(axis=1,keepdims=True)
WINDOW=np.hanning(200)

def unit(x):
    v=x-x.mean(-1,keepdims=True)
    return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-10)

def envelope(key,stretch):
    # A smoothed all-pole envelope, corrected for glottal tilt and pre-emphasis.
    centers=stretch*np.array(FORMANTS[key])
    freq=HZ[None]
    w=2*np.pi*freq/8000
    radius=np.exp(-np.pi*np.array([190,280,380])[:,None]/8000)
    peak=2*np.pi*centers[:,None]/8000
    s=np.exp(-1j*w)
    terms=1-2*radius*np.cos(peak)*s+radius**2*s*s
    power=1/np.prod(np.abs(terms)**2,axis=0)
    power/=1+(HZ/3000)**2
    if key=='nn':power*=1+9*np.exp(-((HZ-230)/225)**2)
    return unit(np.log(FILTER@power + 1e-5))

def rows():
    values=np.zeros((10,120))
    for i,track in enumerate(TRACKS):
        for j,vowel in enumerate(track):
            bank=[envelope(vowel,f) for f in (.94,1.04,1.15)]
            values[i,20*j:20*(j+1)]=unit(np.mean(bank,axis=0))*[1.3,1.7,1.7,1.6,1.3][j]
    q=TARGETS*STRENGTH
    values[:,100:108]=2*q
    return values,-np.square(q).sum(axis=1)

def observation(x):
    # Length comes only from nonzero samples. Pending frames and exact zero padding are silent.
    if x.ndim!=1 or len(x)<1 or not np.isfinite(x).all():raise ValueError('waveform')
    at=np.flatnonzero(x!=0)
    if not len(at):return np.zeros(120)
    x=x[:at[-1]+1]
    x=x-np.mean(x)
    u=np.lib.stride_tricks.sliding_window_view(np.pad(x,(100,100)),200)[::48]
    spec=np.abs(np.fft.rfft(u*WINDOW,n=512,axis=1))**2
    spec/=max(float(spec.sum(axis=1).max()),1e-24)
    e=np.sqrt(spec.sum(axis=1))
    def energy(lo,hi):return np.sqrt(spec[:,(HZ>=lo)&(HZ<hi)].sum(axis=1))
    bass=energy(95,430)
    voice=energy(95,1350)
    air=energy(2200,4040)
    raw_air=air/np.maximum(e,.002)
    voiced=voice*np.sqrt(np.maximum(1-raw_air**2,0))
    weight=voiced**.72*(voiced>.085*max(voiced.max(),1e-10))
    if weight.sum()==0:return np.zeros(120)
    pos=(np.cumsum(weight)-.5*weight)/weight.sum()
    frame=np.arange(len(e))
    start,end=np.flatnonzero(weight>0)[[0,-1]]
    active=(e>.037)|(air>.013)
    left,right=np.flatnonzero(active)[[0,-1]]
    response=np.square(abs(1-.96*np.exp(-2j*np.pi*HZ/8000)))
    bands=(spec*response)@FILTER.T
    # The small frame-relative floor limits the influence of a spectral null.
    shape=unit(np.log(bands+.004*bands.max(1,keepdims=True)+1e-14))
    def anchor(q):
        return weight*np.exp(-np.square((pos-q)/.128))
    def average(x,w):
        return np.dot(w,x)/max(w.sum(),1e-12)
    v=np.zeros(120)
    for j,q in enumerate((.07,.27,.50,.73,.93)):
        v[j*20:j*20+20]=unit(average(shape,anchor(q)))
    def air_score(zone):
        s=np.minimum(1,raw_air/0.66)*np.minimum(1,air/.040)
        a=np.sort(np.where(zone,s,0.))
        return a[-5:].sum()/5
    on=air_score((pos<.12)&(frame<start+10))
    tail=air_score((pos>.86)&(frame>end-10))
    mid=air_score((pos>.25)&(pos<.75))
    relative=np.clip((start-left)/18.,0,1)
    def low(q):return average((bass/np.maximum(e,.015))**2,anchor(q))
    body=(pos>.25)&(pos<.75)
    valley=0 if body.sum()<4 else np.clip(1-np.quantile(voice[body],.14)/max(voice.max(),1e-10),0,1)
    duration=min((right-left+1)*.012,1.60)
    v[100:108]=np.array([on,tail,mid,relative,low(.95),low(.05),valley,duration])*STRENGTH
    return v
