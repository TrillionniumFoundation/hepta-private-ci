"""Fixed hand phonetics probe. Input only PCM. Never imported by the synthesizer."""
import numpy as np

def formants(x):
    # Autocorrelation linear prediction, 8kHz, order ten. Ignore broad roots.
    x=x[1:]-.97*x[:-1]
    x=x*np.hamming(len(x))
    q=np.correlate(x,x,mode='full')[len(x)-1:len(x)+10]
    if q[0]<1.e-12:return None
    q/=q[0]; q[0]+=1e-5
    a=np.linalg.solve(q[np.abs(np.arange(10)[:,None]-np.arange(10))],q[1:])
    r=np.roots(np.r_[1.,-a])
    hz=np.angle(r)*8000/(2*np.pi)
    bw=-np.log(np.maximum(1e-12,abs(r)))*8000/np.pi
    v=np.sort(hz[(bw>0)&(bw<600)&(hz>=160)&(hz<3650)])
    if len(v)>=2:return v[:2]

def diagnose(samples):
    x=np.asarray(samples,dtype='f8').ravel()
    if len(x)<1024 or not np.isfinite(x).all() or np.max(abs(x))<1.e-10:return -1,None
    x/=np.max(abs(x))
    t=np.arange(-32,33)
    lp=np.sinc(.45*t)*np.hanning(len(t));lp/=lp.sum()
    y=np.convolve(x,lp,mode='same')[::2]
    def center(lo,hi):
        f=[]
        for m in np.rint(np.linspace(lo,hi,9)*len(y)).astype(int):
            w=y[m-120:m+120]
            if np.sqrt(w@w/len(w))<.025:continue
            z=formants(w)
            if z is not None:f.append(z)
        if len(f)<4:return None
        return np.median(f,axis=0)
    on,off=center(.30,.43),center(.55,.67)
    if on is None or off is None:return -1,None
    # /aI/ falls in F1 and rises in F2; /ɛ/ remains open. /i/ and /u/ split by F2.
    first,second=(on+off)/2
    if on[0]>480 and on[0]-off[0]>120 and off[1]-on[1]>230:v=3
    elif first>=465 and second>1375:v=2
    elif first<465 and second>=1800:v=1
    elif first<465 and second<1450:v=0
    else:v=-1
    return v,np.rint(np.r_[on,off]).astype(int).tolist()
