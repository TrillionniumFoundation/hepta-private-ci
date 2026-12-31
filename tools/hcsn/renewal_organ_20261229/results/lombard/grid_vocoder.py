"""Explicit aggregate filter weights above an analytic source. No playback, cloned pitch or BP."""
import numpy as np
import grid_voice as g
import wave,io
from grid_envelope import K,M,FILTERS,EDGES,RATE,N,FREQ

def interp(rows,t):
    return np.stack([np.interp(t,(np.arange(K)+.5)/K,x)for x in rows.T],axis=1)
def edited(w,i,style=0,*,strength=1.,mix=1.,engine=None):
    if w.shape!=(4,K,M+1)or not np.isfinite(w).all():raise ValueError('field')
    if not(0<=mix<=1 and 0<=strength<=2):raise ValueError('scale')
    track=g.controls(i,style,engine=engine)
    if mix==0:return g.render(track,style)
    _,_,ticks,op,cl=g.STYLES[style]
    f0=track[:,-1]*g.LIMIT[-1]/g.Q
    n=ticks*g.HOP
    hop=80
    clock=np.arange(0,n+hop,hop)
    # Interpolate 16-tick control and a class-independent carrier in log power.
    avg=w.mean(0)
    grid=avg+strength*(w[i]-avg)
    a=interp(grid,clock/n)
    logp=a[:,:M]
    v=np.clip((a[:,M]-.08)/.48,.06,.96)
    # g._source() is centred with g.NFFT//2 samples of lead on its F0 clock.
    pulse=g._source(f0,op,cl,n+g.NFFT)[(g.NFFT-N)//2:][:n+N]
    noise=np.random.Generator(np.random.PCG64(18124+style)).normal(size=n+N)
    window=np.sqrt(np.hanning(N))
    def frames(x):
        return np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x,N)[::hop]*window,axis=1)
    def unit(z):
        return z/np.sqrt(1e-20+np.mean(abs(z)**2,axis=1,keepdims=True))
    excite=unit(frames(pulse))*np.sqrt(v[:,None])+unit(frames(noise))*np.sqrt(1-v[:,None])
    def expand(x):return np.array([np.interp(FREQ,EDGES[1:-1],r)for r in x])
    # Band energy matching. Stop after one feed-forward gain calculation.
    baseline=(abs(excite)**2)@FILTERS.T
    gain=np.exp(.5*expand(logp-np.log(np.maximum(baseline,1e-6))))
    z=gain*excite
    z[:,0]=0.
    blocks=np.fft.irfft(z,n=N)*window
    out=np.zeros(n+N)
    for start,h in zip(clock,blocks):out[start:start+N]+=h
    y=out[N//2:N//2+n]
    fade=np.sin(np.linspace(0.,np.pi/2,160))**2
    y[:160]*=fade;y[-160:]*=fade[::-1]
    def rms(x):return x/max(1.e-15,np.sqrt(np.mean(x**2)))
    y=mix*rms(y)+(1.-mix)*rms(g.render(track,style).astype(float))
    assert np.isfinite(y).all() and np.max(abs(y))>0.
    return np.rint(26500.*y/np.max(abs(y))).astype('<i2')
def encode(x):
    if x.dtype!=np.dtype('<i2')or x.ndim!=1:raise ValueError('pcm')
    b=io.BytesIO()
    with wave.open(b,'wb')as f:
        f.setparams((1,2,16000,len(x),'NONE','not compressed'));f.writeframes(x.tobytes())
    return b.getvalue()
def decode(data):
    with wave.open(io.BytesIO(data),'rb')as f:
        if f.getparams()[:3]!=(1,2,16000)or f.getcomptype()!='NONE':raise ValueError('wav')
        n=f.getnframes();s=f.readframes(n)
        if not 1600<=n<=32000 or len(s)!=2*n:raise ValueError('size')
    return np.frombuffer(s,dtype='<i2')
