"""English six-slot articulatory source. synth(y) returns a mono 16 kHz int16 vector."""
import io,wave
import numpy as np
from synth_words import STYLES
from synth_track import FS,HOP,plan,smooth
TWOPI=2.*np.pi
def tract(c,f,style):
    """Five stable resonators, mild radiation and upper spectral floor."""
    scale,tilt=STYLES[style][1::2]
    nasal=c[:,4:5]
    d=1.+.28*nasal
    z=np.exp((-1j*TWOPI/FS)*f)
    response=1.
    centers=(c[:,0:1],c[:,1:2],c[:,2:3],3560.*scale,4590.*scale)
    widths=(68.+.026*c[:,0:1],105.,146.,245.,329.)
    for center,width in zip(centers,widths):
        radius=np.exp((-np.pi/FS)*scale*width*d)
        v=2.*radius*np.cos((TWOPI/FS)*center)
        response=response*((1.-v+radius**2)/(1.-v*z+(radius*z)**2))
    amplitude=np.abs(response)
    # A broad oral peak compensates the high-frequency loss of back vowels.
    top=.90/(1.+((f-centers[2])/465.)**2)+.31/(1.+((f-centers[3])/530.)**2)
    shelf=(1.+(f/620.)**2)**(-tilt)
    notch=1.-.91*nasal/(1.+((f-880.)/540.)**2)
    roll=np.clip((7600.-f)/1100.,0.,1.)
    lip=f/np.sqrt(f*f+68.**2)
    return response*np.sqrt(1.+(top/amplitude)**2)*shelf*notch*roll*lip
def pulses(c,style):
    """Integrate glottal phase continuously, with time-varying complex partials."""
    t=len(c)-1
    frac=np.arange(HOP)/HOP
    f=c[:,9]
    k=np.arange(1,int(7600./f.min())+2)
    coeff=tract(c,f[:,None]*k[None,:],style)
    # Simple causal glottal tilt phase. Keep tract phases in the pressure field.
    coeff=coeff/(1.+1j*f[:,None]*k[None,:]/620.)**.21
    coeff=coeff*np.sqrt(2./np.sum(abs(coeff)**2,axis=1,keepdims=True))*c[:,3:4]
    p=(f[:-1,None]+(f[1:]-f[:-1])[:,None]*frac[None,:]).ravel()
    phase=np.cumsum(p/FS)
    root=np.exp((1j*TWOPI)*phase).reshape(-1,HOP)
    voice=np.empty((t,HOP))
    # Interpolate the complex harmonic envelopes across each control tick.
    for start in range(0,t,64):
        end=min(t,start+64)
        u=np.broadcast_to(root[start:end,:,None],(end-start,HOP,len(k)))
        harmonics=np.cumprod(u,axis=2)
        a=np.einsum('tk,tjk->tj',coeff[start:end],harmonics,optimize=False)
        b=np.einsum('tk,tjk->tj',coeff[start+1:end+1],harmonics,optimize=False)
        voice[start:end]=(a+(b-a)*frac).real
    return voice.ravel()
def turbulence(c,style,air):
    """Independent band-limited noise fields with deterministic air excitation."""
    n=len(c)-1
    width=HOP*6
    x=np.fft.rfftfreq(width,1./FS)[None,:]
    if air:
        h=np.abs(tract(c,x,style))**.72
        h=h*(x/(x+810.))*(1.+x/2900.)
        gain=c[:,5:6]
        seed=196817
    else:
        center=c[:,7:8]; spread=c[:,8:9]
        h=np.exp(-.5*((x-center)/spread)**2)+.08*np.exp(-.5*((x-4200.)/2100.)**2)
        h=h*(x/(x+1380.))*np.minimum(1.,(8000.-x)/580.)
        gain=c[:,6:7]
        seed=561829
    # A single excitation stream per source, no seed carries a word or slot label.
    samples=np.random.default_rng(seed).standard_normal(n*HOP+width)
    frames=np.lib.stride_tricks.sliding_window_view(samples,width)[::HOP]
    h=h/np.sqrt((2.*(h*h).sum(axis=1,keepdims=True))/width)
    field=np.fft.irfft(np.fft.rfft(frames)*h,n=width)
    hann=np.sin(np.pi*np.arange(width)/width)**2
    win=field*hann[None,:]*(2.*HOP/width)
    out=np.zeros(len(samples))
    for j in range(width//HOP):
        out[j*HOP:j*HOP+len(c)*HOP]+=win[:,j*HOP:(j+1)*HOP].ravel()
    gain=np.interp(np.arange(n*HOP)/HOP,np.arange(len(c)),gain[:,0])
    return out[width//2:width//2+n*HOP]*gain
def source(control,style):
    c=np.vstack((control,control[-1]))
    voiced=pulses(c,style)
    aspirate=turbulence(c,style,True)
    hiss=turbulence(c,style,False)
    return voiced,aspirate,hiss
def pcm(v):
    if v.ndim!=1 or not np.isfinite(v).all():raise ValueError('invalid wave')
    # Fixed headroom. No automatic per-word or per-sentence gain.
    return np.rint(30600.*np.tanh(.214*v)).astype('<i2')
def render(y,style=0,native=None):
    target,cuts=plan(y,style)
    control=smooth(target,native)
    a,b,d=source(control,style)
    return pcm(a+b+d),cuts
def synth(y):
    return render(y)[0]
def wav(y,style=0,native=None):
    u,_=render(y,style,native)
    f=io.BytesIO()
    with wave.open(f,'wb')as stream:
        stream.setnchannels(1);stream.setsampwidth(2);stream.setframerate(FS)
        stream.writeframes(u.tobytes())
    return f.getvalue()
