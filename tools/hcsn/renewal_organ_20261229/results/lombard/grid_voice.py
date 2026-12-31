"""Four isolated English words, hand-authored vocal tract. CPU and NumPy only.

wav(i) returns a plain RIFF/WAVE. pcm(i) returns a one dimensional '<i2' array.
An optional HIA positive_affine_carry_q38 engine replaces parameter recurrence.
No recordings, stored waveforms, pretrained voices or acoustic labels are used.
"""
import io,wave
import numpy as np

RATE,HOP,NFFT=16000,80,1024
Q,S=1<<24,1<<38
WORDS=('blue','green','red','white')
# pitch (Hz), tract frequency multiplier, duration in 5 ms ticks, open/return fractions
STYLES=((126.,1.,80,.51,.149),(174.,1.092,73,.53,.165),
        (100.,.948,87,.49,.135),(146.,1.036,78,.54,.178))

# Four formants, voiced gain, front noise, noise centre and width, nasal and
# lateral antiresonance weights, breath gain, formant bandwidth factor.
def _p(a,b,c,v=1.,d=3490,air=0.,mid=3500,band=1850,n=0.,l=0.,breath=.022,width=1.):
    return (a,b,c,d,v,air,mid,band,n,l,breath,width)

PHONE={
 'quiet':_p(285,1480,2400,0.,breath=0.),
 # voiced bilabial closure, low diffuse burst, lateral and rounded long vowel
 'lip':_p(240,850,2080,.115,n=.72,breath=.004),
 'b':_p(255,980,2310,.14,air=.245,mid=1190,band=930,breath=.05,width=1.45),
 'bl':_p(340,1190,2650,.41,l=.55,breath=.055),
 'l':_p(390,1230,2800,.68,l=.94),
 'lu':_p(350,1380,2470,.87,l=.28),
 'u':_p(316,1120,2280,1.,d=3320),
 'uw':_p(290,993,2240,.84,d=3290),
 'uf':_p(263,898,2190,.39,d=3260,breath=.036),
 # velar closure, burst, rhotic, tense front vowel and nasal ending
 'vel':_p(255,1870,2210,.12,n=.69,breath=.003),
 'g':_p(275,1960,2210,.19,air=.285,mid=2240,band=720,breath=.069,width=1.42),
 'gr':_p(320,1480,1820,.37,breath=.066),
 'r':_p(397,1220,1570,.59,d=3380),
 'ri':_p(354,1720,2100,.83),
 'ee':_p(287,2350,3060,.98,d=3670),
 'in':_p(310,2170,2910,.78,n=.38),
 'nn':_p(273,1650,2520,.52,n=.93),
 'nf':_p(254,1600,2470,.19,n=.98,breath=.008),
 # rhotic onset, open-mid front vowel, voiced alveolar closure and burst
 'ro':_p(360,1120,1480,.36,d=3320),
 're':_p(465,1500,2040,.78),
 'eh':_p(589,1775,2540,1.),
 'ed':_p(505,1780,2570,.85),
 'dn':_p(294,1765,2540,.21,n=.65,breath=.007),
 'd':_p(276,1780,2550,.10,air=.235,mid=4250,band=1860,breath=.035,width=1.45),
 # labial-velar approximant, rising diphthong, closure, alveolar aspiration
 'w':_p(259,715,2190,.39,d=3300),
 'wa':_p(435,898,2310,.72),
 'aa':_p(749,1235,2530,1.),
 'ay':_p(620,1550,2540,.96),
 'iy':_p(394,2100,2690,.82),
 'it':_p(358,1960,2640,.48,breath=.046),
 'closed':_p(279,1800,2550,0.,breath=0.),
 't':_p(297,1780,2550,0.,air=.47,mid=4820,band=1620,breath=.053,width=1.55),
 'hh':_p(320,1790,2560,0.,air=.093,mid=4530,band=2030,breath=.095,width=1.9),
}
# Labels select articulatory trajectories, not audio. All programs total 80 ticks.
SCORES=(
 (('quiet',2),('lip',5),('b',2),('bl',3),('l',10),('lu',6),('u',25),('uw',15),('uf',7),('quiet',5)),
 (('quiet',2),('vel',4),('g',2),('gr',3),('r',9),('ri',5),('ee',26),('in',7),('nn',13),('nf',5),('quiet',4)),
 (('quiet',2),('ro',5),('r',10),('re',6),('eh',29),('ed',6),('dn',10),('d',2),('quiet',10)),
 (('quiet',2),('w',10),('wa',6),('aa',15),('ay',8),('iy',11),('it',4),('closed',12),('t',2),('hh',5),('quiet',5)))
# Q24 control state and Q38 error feedback. Last lane is F0.
LIMIT=np.array((1300,3600,4200,4700,1.5,1.,7200,3700,1.,1.,1.,2.5,325.),float)
KEEP=(59,65,60,63,33,8,22,23,44,51,18,50,69)
ROWS=tuple((j,j+13,S-(k*S+50)//100,(k*S+50)//100,0)for j,k in enumerate(KEEP))+((0,0,0,0,0),)*7

def _check(i,style):
    if type(i) is not int or not 0<=i<=3:raise ValueError('literal code 0..3')
    if type(style) is not int or not 0<=style<=3:raise ValueError('literal style 0..3')

def targets(index,style=0):
    _check(index,style)
    pitch,shrink,n,_,_=STYLES[style]
    labels=[k for k,count in SCORES[index]for _ in range(count)]
    if len(labels)!=80:raise ValueError('duration')
    p=np.asarray([PHONE[labels[min(79,(2*j+1)*40//n)]]for j in range(n)])
    p[:,0:4]*=shrink
    p[:,6]*=shrink
    t=(np.arange(n)+.5)/n
    # Common intonation and small perturbations, independent of word.
    f0=pitch*(1.022+.133*np.sin(np.pi*t)-.248*t+.006*np.sin(41*t)+.003*np.sin(107*t))
    q=np.rint(Q*np.column_stack((p,f0))/LIMIT).astype(np.int64)
    if q.min()<0 or q.max()>Q:raise ValueError('invalid control')
    return q

def controls(index,style=0,*,engine=None):
    """Return n × 13 Q24 controls. The same input layout works on HIA v9."""
    q=targets(index,style)
    old=q[0].tolist()
    r=(0,)*20
    trace=[]
    for row in q.tolist():
        x=row+old+[0]*6
        if engine is None:
            pairs=[divmod(u*x[i]+v*x[j]+p,S)for (i,j,u,v,_),p in zip(ROWS,r)]
            y,r=zip(*pairs)
        else:
            y,r=engine.step(x,ROWS,r)
        old=list(y[:13])
        trace.append(old)
    return np.asarray(trace,dtype='<i8')

def _source(hz,opening,closing,size):
    # Continuous glottal flow, differentiated for lip radiation. Oversampling
    # softens the discontinuity at closure. No reference pulse is copied.
    t=np.arange(4*size)/4
    f=np.interp(t-NFFT//2,np.arange(len(hz))*HOP,hz)
    phase=(.16+np.cumsum(f/(4*RATE)))%1.
    flow=.5-.5*np.cos(np.pi*np.minimum(1.,phase/opening))
    flow*=np.cos(.5*np.pi*np.clip((phase-opening)/closing,0,1))
    pressure=np.diff(flow,prepend=flow[0])
    m=np.arange(-40,41)
    low=np.sinc(.225*m)*np.kaiser(len(m),8)
    return np.convolve(pressure,low/low.sum(),mode='same')[::4]

def render(track,style=0,mode='direct'):
    if mode not in ('direct','neutral','flat','no_air','no_voice'):raise ValueError('control')
    if type(style) is not int or not 0<=style<=3:raise ValueError('style')
    f0,scale,n,op,cl=STYLES[style]
    if track.shape!=(n,13) or track.min()<0 or track.max()>Q:raise ValueError('track')
    f1,f2,f3,f4,g,air,mid,band,nose,side,h,bw,hz=(track*LIMIT/Q).T
    if mode=='neutral':
        f1,f2,f3,f4=[np.full(n,v*scale)for v in (475,1480,2450,3470)]
        nose[:]=0;side[:]=0
    if mode=='flat':hz[:]=f0
    if mode=='no_air':air[:]=0;h[:]=0
    if mode=='no_voice':g[:]=0
    size=(n-1)*HOP+NFFT
    rng=np.random.Generator(np.random.PCG64(50087+style))
    pulse=_source(hz,op,cl,size)
    win=np.sqrt(np.hanning(NFFT))
    def stft(v):
        four=np.lib.stride_tricks.sliding_window_view(v,NFFT)[::HOP]
        return np.fft.rfft(four*win,axis=1)
    def normalize(z):
        return z/np.maximum(1e-12,np.sqrt(np.mean(abs(z)**2,axis=1,keepdims=True)))
    freq=np.fft.rfftfreq(NFFT,1/RATE)[None]
    z=np.exp(-2j*np.pi*freq/RATE)
    tract=(1+1j*freq/1370)*(freq/np.sqrt(freq**2+76**2))
    for pole,w in ((f1,81),(f2,102),(f3,153),(f4,231),(np.full(n,4510*scale),328)):
        r=np.exp(-np.pi*w*bw[:,None]/RATE)
        tract=tract/(1-2*r*np.cos(2*np.pi*pole[:,None]/RATE)*z+r*r*z*z)
    tract*=1-nose[:,None]*(.79*(1-np.exp(-(freq/436)**2))+.18*np.exp(-((freq-945)/271)**2))
    tract*=1-.73*side[:,None]*np.exp(-((freq-1750)/469)**2)
    burst=np.exp(-.5*((freq-mid[:,None])/band[:,None])**2)*freq/np.sqrt(freq**2+1050**2)
    voiced=normalize(stft(pulse)*tract)
    breath=normalize(stft(rng.standard_normal(size))*tract)
    front=normalize(stft(rng.standard_normal(size))*burst)
    spectrum=voiced*g[:,None]+breath*h[:,None]+front*air[:,None]
    # Smooth overlap of the complex filters at a 5 ms stride.
    windows=np.fft.irfft(spectrum,axis=1)*win
    y=np.zeros(size)
    for j,frame in enumerate(windows):y[j*HOP:j*HOP+NFFT]+=frame
    y=y[NFFT//2:NFFT//2+n*HOP]
    fade=np.sin(np.linspace(0,np.pi/2,180))**2
    y[:180]*=fade;y[-180:]*=fade[::-1]
    peak=float(np.max(abs(y)))
    if not np.isfinite(peak) or peak<1e-10:raise ValueError('silence')
    return np.rint(y*(26500./peak)).astype('<i2')

def pcm(index:int,style:int=0,*,mode='direct',engine=None):
    return render(controls(index,style,engine=engine),style,mode)

def wav(index:int,style:int=0,*,mode='direct',engine=None)->bytes:
    samples=pcm(index,style,mode=mode,engine=engine)
    buf=io.BytesIO()
    with wave.open(buf,'wb')as w:
        w.setnchannels(1);w.setframerate(RATE);w.setsampwidth(2)
        w.writeframes(samples.tobytes())
    return buf.getvalue()
