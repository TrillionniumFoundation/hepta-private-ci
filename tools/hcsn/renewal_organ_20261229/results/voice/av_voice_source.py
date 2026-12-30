"""Closed English source-filter experiment. No samples, speech engines, model
weights, calibration tokens or recognizers are imported by this generator."""
import io,wave
import numpy as np
RATE=16000
HOP=80
NFFT=512
S=1<<38
Q=1<<24
# Oral/nasal targets [F1,F2,F3 Hz, voicing, front air, air centre Hz, air
# bandwidth Hz, nasal zero, source breath, pitch multiplier, vowel damping].
# The fixed 5 ms state update is the only knot interpolation mechanism.
def unit(f1,f2,f3,v=1.,air=0.,centre=3900.,width=1300.,nose=0.,h=.025,b=1.):
    return (f1,f2,f3,v,air,centre,width,nose,h,b)
UNITS={
    'ee':unit(285,2310,3010),'ih':unit(425,1990,2580,.91),
    'eh':unit(560,1820,2510),'ae':unit(720,1700,2480),
    'ey':unit(460,1990,2670),'aa':unit(765,1240,2470),
    'ah':unit(650,1220,2370),'oh':unit(465,870,2440),
    'aw':unit(560,925,2490),'uu':unit(320,940,2230,.86),
    'uh':unit(475,1120,2420,.89),'sch':unit(475,1510,2490,.61),
    'er':unit(485,1330,1660,.97),'r':unit(385,1190,1510,.71),
    'w':unit(255,695,2140,.54),'l':unit(390,1090,2780,.68),
    'n':unit(260,1640,2420,.48,nose=.9,b=1.2),
    'ng':unit(265,2070,2640,.44,nose=.95,b=1.2),
    'z':unit(315,1790,2650,.26,.21,5550,1600,b=1.3),
    's':unit(300,1830,2760,0,.37,5740,1450,h=.004),
    'sh':unit(330,1670,2400,0,.42,3080,950,h=.004),
    'th':unit(330,1530,2420,0,.15,3950,2700,h=.015),
    'f':unit(290,1100,2220,0,.14,5450,2600,h=.011),
    'v':unit(290,1050,2230,.31,.112,4370,2480,b=1.3),
    't':unit(300,1750,2620,0,.47,4660,1750,h=.03),
    'k':unit(300,1770,2220,0,.39,2230,850,h=.035),
    'p':unit(250,975,2160,0,.28,1620,1270,h=.03),
    'b':unit(270,960,2240,.24,.145,1330,1000),
    'd':unit(270,1780,2500,.26,.26,4040,1710),
    'g':unit(275,1800,2260,.24,.17,2230,910),
    'asp':unit(420,1420,2470,0,.075,3710,2100,h=.23,b=2.0),
    'cl':unit(255,1430,2320,0,h=.0),
    'lip':unit(245,830,2160,.16,h=.0,nose=.65),
    'den':unit(255,1700,2530,.14,h=.0,nose=.65),
    'vel':unit(245,1900,2220,.13,h=.0,nose=.65),
}
# Each term is a manually written target and its occupancy in milliseconds.
DIGITS=(
 'z95 ih50 ee93 r80 oh124 uu60',
 'w78 ah152 n114',
 'cl18 t16 asp42 uh33 uu218',
 'th98 r87 ih35 ee193',
 'f105 aw143 oh48 r106',
 'f92 aa138 ey34 ih95 v84',
 's103 ih130 cl55 k18 s123',
 's102 eh127 v63 sch71 n92',
 'eh42 ey118 ih74 cl80 t16 asp38',
 'n78 aa119 ey37 ih75 n109')
ITEMS=(
 'cl18 t15 asp39 ee158 cl30 sh116 er208 cl67 t16 asp28',
 'cl17 t16 asp30 r64 aa94 uh63 z70 er110 z76',
 'cl21 p13 asp43 uh122 l71 oh120 uu42 v59 er143',
 'den32 d16 r66 eh149 s134',
 'cl27 k18 asp40 oh126 uu66 cl72 t14 asp28',
 's99 ae139 n69 den41 d16 sch67 l108',
 'sh124 er222 cl72 t16 asp31',
 's100 n55 ee163 cl52 k17 asp28 er144',
 'lip35 b15 ae207 vel62 g26',
 'ae132 ng75 cl37 k14 sch52 l74 cl36 lip31 b15 uu190 cl68 t19 asp28')
STYLES=((123.,1.,1.),(158.,1.065,1.10),(101.,.955,.92))
LIMIT=np.array([1200,3400,4100,1.5,1,7400,3500,1,1,3,300.])
KEEP=(.65,.66,.63,.34,.21,.28,.28,.48,.26,.46,.67)
COEFF=tuple((j,11+j,S-round(S*k),round(S*k),0)for j,k in enumerate(KEEP))+((0,0,0,0,0),)*9

def knots(engine,seq,style):
    pitch,scale,speed=STYLES[style]
    goals=[]
    for part in (seq+' cl42').split():
        t=part.rstrip('0123456789')
        n=max(1,round(int(part[len(t):])/5/speed))
        z=list(UNITS[t]);z[:3]=[v*scale for v in z[:3]];z[5]*=scale
        goals.append(np.tile(z,(n,1)))
    targets=np.concatenate(goals)
    time=np.linspace(0,1,len(targets))
    # Accent and declination are content-independent.
    f0=pitch*(1.03+.12*np.sin(np.pi*time)-.245*time+.014*np.sin(12*np.pi*time))
    quantized=np.rint(np.column_stack([targets,f0])/LIMIT*Q).astype(np.int64)
    if not (0<=quantized.min()<=quantized.max()<=Q):raise ValueError('control domain')
    prev=[*quantized[0].tolist()];prev[3]=prev[4]=prev[8]=0
    carry=(0,)*20;out=[]
    for row in quantized:
        x=row.tolist()+list(prev)+[0]*10
        old=carry
        values,carry=engine.step(x,COEFF,carry)
        for j in range(11):
            # Independent exact integer identity for each HIA lane.
            a,b,u,v,_=COEFF[j]
            if divmod(u*x[a]+v*x[b]+old[j],S)!=(values[j],carry[j]):
                raise ArithmeticError('native carry mismatch')
        prev=values[:11];out.append(prev)
    return np.asarray(out)*LIMIT/Q

def voiced(u,style,mode):
    if mode not in ('direct','no_air','neutral','no_track'):raise ValueError('ablation')
    f1,f2,f3,g,air,centre,width,nose,h,b,pitch=u.T
    if mode=='no_air':air=np.zeros_like(air);h=np.zeros_like(h)
    if mode=='neutral':f1,f2,f3=[np.full_like(g,x)for x in (490.,1480.,2470.)]
    if mode=='no_track':pitch=np.full_like(pitch,STYLES[style][0])
    n=len(u);length=(n-1)*HOP+NFFT
    rng=np.random.default_rng(14857+style)
    step=np.arange(length)-NFFT//2
    hz=np.interp(step,np.arange(n)*HOP,pitch)
    phase=.1+np.cumsum(hz/RATE)
    pulse=np.zeros(length)
    ids=np.flatnonzero(np.diff(np.floor(phase))>0)
    frac=(np.ceil(phase[ids])-phase[ids])/(phase[ids+1]-phase[ids])
    pulse[ids]=1-frac;pulse[ids+1]=frac
    pulse=(pulse-hz/RATE)/np.sqrt(hz/RATE)
    white=rng.normal(size=length)
    window=np.hanning(NFFT)
    def stft(x):
        frames=np.lib.stride_tricks.sliding_window_view(x,NFFT)[::HOP]
        return np.fft.rfft(frames*np.sqrt(window),axis=1)
    f=np.fft.rfftfreq(NFFT,1/RATE)[None]
    z=np.exp(-2j*np.pi*f/RATE)
    response=1/(1+1j*f/1100)
    for form,bw in ((f1,78),(f2,98),(f3,155),(np.full_like(g,3500.),230),(np.full_like(g,4500.),325)):
        r=np.exp(-np.pi*bw*b[:,None]/RATE)
        response=response/(1-2*r*np.cos(2*np.pi*form[:,None]/RATE)*z+r*r*z*z)
    # A fixed nasal zero and attenuation of upper oral resonances.
    response*=1-nose[:,None]*(.75-.75*np.exp(-(f/420)**2)+.21*np.exp(-((f-930)/290)**2))
    response*=np.minimum(1,f/87)
    response/=np.sqrt(np.mean(np.abs(response)**2,axis=1,keepdims=True)+1.e-20)
    sibilance=np.exp(-.5*((f-centre[:,None])/width[:,None])**2)
    sibilance*=f/np.sqrt(f*f+1050**2)
    sibilance/=np.sqrt((sibilance**2).mean(axis=1,keepdims=True)+1.e-20)
    noise=stft(white)
    spectrum=response*(stft(pulse)*g[:,None]+noise*h[:,None])+sibilance*noise*air[:,None]
    windows=np.fft.irfft(spectrum,axis=1)*np.sqrt(window)
    y=np.zeros(length)
    for j,frame in enumerate(windows):y[j*HOP:j*HOP+NFFT]+=frame
    y=y[NFFT//2:NFFT//2+n*HOP]*(2*HOP/NFFT)
    ramp=np.sin(np.linspace(0,np.pi/2,160))**2
    y[:160]*=ramp;y[-160:]*=ramp[::-1]
    return y

def pcm(engine,index,style=0,mode='direct'):
    if type(index)!=int or not 0<=index<20 or style not in (0,1,2):raise ValueError('vocabulary')
    u=knots(engine,(DIGITS+ITEMS)[index],style)
    samples=voiced(u,style,mode)
    maximum=float(np.max(np.abs(samples)))
    if not (.01<maximum<100):raise ValueError('invalid synthesis')
    return np.rint(samples*(26500./maximum)).astype('<i2')

def pair(number,garment):
    return np.concatenate((np.zeros(1400,'<i2'),number,np.zeros(3600,'<i2'),garment,np.zeros(2300,'<i2')))

def wavebytes(words):
    stream=io.BytesIO()
    with wave.open(stream,'wb')as out:
        out.setnchannels(1);out.setsampwidth(2);out.setframerate(RATE)
        out.writeframes(words.astype('<i2').tobytes())
    return stream.getvalue()

def utterance(engine,category,quantity,style=0):
    if not all(type(x)==int and 0<=x<10 for x in (category,quantity)):raise ValueError('literal class')
    return wavebytes(pair(pcm(engine,quantity,style),pcm(engine,10+category,style)))
