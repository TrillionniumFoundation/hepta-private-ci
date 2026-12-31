"""Closed negative panel. No recordings, model-dependent search, words or commands."""
import numpy as np
SR=16000
SEED=3970214409187
COUNT=16
KINDS=('zero','offset','underflow','too_short','brief','white','pink','vent','pure','sweep',
       'clicks','rattle','clipped','chords','melody','two_tones','bands','bells','scatter','reed','reed_reverse')


def normalized(y,peak):
    return y*(peak/(1.e-12+np.max(abs(y))))


def tone(t,f):
    return np.sin(2*np.pi*t*f)


def train(t,centers,widths):
    return sum(np.exp(-((t-c)/d)**2)for c,d in zip(centers,widths))


def clip(kind,k):
    # reed_reverse is deliberately paired with reed, never counted as independent evidence.
    key='reed'if kind=='reed_reverse'else kind
    rng=np.random.Generator(np.random.PCG64(SEED+1000*KINDS.index(key)+k))
    u=rng.uniform
    duration=u(1.65,3.55)
    if kind=='too_short':duration=u(.08,.39)
    if kind=='brief':duration=u(.55,1.18)
    n=int(duration*SR)
    t=np.arange(n)/SR
    mix=rng.standard_normal(n)
    phase=u(0,1)
    hz=u(90,400)
    peak=u(.05,.95)
    if kind=='zero':return np.zeros(n)
    if kind=='offset':return np.full(n,u(.05,.85))
    if kind=='underflow':return normalized(mix,1.e-5)
    if kind in ('too_short','brief','white'):return normalized(mix,peak)
    if kind=='pink':
        y=np.fft.irfft(np.fft.rfft(mix)/np.sqrt(35+np.fft.rfftfreq(n,1/SR)),n=n)
    elif kind=='vent':
        y=normalized(np.convolve(mix,np.hanning(32),mode='same'),.3)+tone(t,60)+.3*tone(t,120)
    elif kind=='pure':y=tone(t,hz)
    elif kind=='sweep':y=tone(t,hz+t*u(500,1700))
    elif kind=='clipped':return np.clip(mix*2.+.7*tone(t,hz),-1,1)
    elif kind in ('clicks','rattle'):
        centers=np.linspace(.12,duration-.1,12 if kind=='clicks'else 60)
        y=mix*train(t,centers,u(.0005,.006,len(centers)))
    elif kind in ('chords','melody','two_tones','bands','bells','scatter','reed','reed_reverse'):
        y=np.zeros(n)
        total=int(rng.integers(7,16))
        borders=np.linspace(.04,duration-.04,total+1)
        for j,(lo,hi)in enumerate(zip(borders,borders[1:])):
            cut=(t>=lo)&(t<hi)
            s=t[cut]-lo
            f=hz*2**(int(rng.integers(-3,12))/12)
            env=np.minimum(1.,s/.012)*np.minimum(1.,(hi-lo-s)/.025)
            env*=u(.2,1.)*np.exp(-s*u(1,7))
            if kind=='chords':
                a=tone(s,f)+.65*tone(s,1.26*f)+.5*tone(s,1.498*f)
            elif kind=='melody':
                a=sum(tone(s*(1+.005*tone(s,5)),f*z)/z for z in range(1,9))
            elif kind=='two_tones':
                a=tone(s,u(430,970))+.75*tone(s,u(1120,1720))
            elif kind=='bands':
                a=mix[cut]
                if j%3:a=normalized(np.convolve(a,np.hanning(13),mode='same'),1.)
            elif kind=='bells':
                a=sum(tone(s,f*rate)*np.exp(-s*rate)/np.sqrt(rate)for rate in (1.,2.35,3.7,6.25,9.13))
            elif kind=='scatter':
                a=np.sign(tone(s,f))*tone(s,u(730,1920)) if j%2 else mix[cut]*.3
            else:
                # Instrumental resonances and shaker. Random glides and independent frequency envelopes.
                root=u(100,235)
                center=u(350,1200)
                color=u(1300,2800)
                h=s*(1+u(-.4,.4)*s)
                a=np.zeros(len(s))
                for i in range(1,25):
                    w=.15/i+np.exp(-((i*root-center)/220)**2)+.45*np.exp(-((i*root-color)/320)**2)
                    a+=w*tone(h,i*root)
                a+=u(.004,.035)*mix[cut]
                if j%4==1:a=mix[cut]*u(.08,.33)
            y[cut]=env*a
        if kind=='reed_reverse':y=y[::-1]
    else:raise ValueError(kind)
    return normalized(y,peak)
