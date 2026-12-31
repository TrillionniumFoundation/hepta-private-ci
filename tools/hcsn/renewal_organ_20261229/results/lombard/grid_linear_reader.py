"""Secondary wave-only consumer. Fixed linear-frequency, two-taper cepstrum and balanced least squares.
Uses no formant grid, mel filter, voice internals, GRID identity or labels in predict().
"""
import numpy as np
import io,wave
HZ=16000
def represent(x):
    x=np.asarray(x,dtype=float)
    if len(x)<400 or not np.isfinite(x).all():raise ValueError('invalid samples')
    y=x-x.mean()
    peak=max(abs(y))
    if peak<1e-10:raise ValueError('silence')
    y=y/peak
    # 20 ms frames, ~4 ms shift. Non-overlapping linear 125 Hz bins below 5 kHz.
    frames=np.lib.stride_tricks.sliding_window_view(np.pad(y,(160,160)),320)[::64]
    p=np.zeros((len(frames),40))
    for j in (1,2):
        window=np.sin(np.arange(1,321)*np.pi*j/321)
        power=abs(np.fft.rfft(frames*window,n=512,axis=1))**2
        p+=power[:,1:161].reshape(len(frames),40,4).mean(2)
    L=np.log(p+max(1e-12,1e-7*p.max()))
    C=np.cos(np.pi/40*(np.arange(40)+.5)[:,None]*np.arange(1,17))
    z=L@C
    t=np.arange(len(z))[:,None]
    mod=np.cos(np.pi/len(z)*(t+.5)*np.arange(6))
    return (mod.T@z/len(z)).reshape(-1)
def solve(x,y):
    # Equal class mass, ridge .25 on standardised channels.
    avg=x.mean(0);std=np.maximum(x.std(0),1e-6)
    z=(x-avg)/std
    design=np.column_stack((z,np.ones(len(z))))
    w=.25/np.bincount(y)[y]
    reg=np.eye(design.shape[1])*.25;reg[-1,-1]=0.
    coef=np.linalg.solve((design.T*w)@design+reg,(design.T*w)@np.eye(4)[y])
    coef[:-1]/=std[:,None]
    coef[-1]-=avg@coef[:-1]
    return coef.T.astype('<f4')
def responses(w,x):
    return x@w[:,:-1].T+w[:,-1]
def predict(w,data):
    try:
        with wave.open(io.BytesIO(data),'rb')as f:
            if (f.getnchannels(),f.getsampwidth(),f.getframerate())!=(1,2,HZ)or f.getcomptype()!='NONE':return -1
            n=f.getnframes()
            if not 400<=n<=32000:return -1
            raw=f.readframes(n)
            if len(raw)!=n*2:return -1
            x=represent(np.frombuffer(raw,dtype='<i2'))
        s=responses(w,x)
        if not np.isfinite(s).all() or np.sum(s==s.max())!=1:return -1
        return int(s.argmax())
    except (ValueError,wave.Error,EOFError):return -1
def build(src):
    from grid_catalog import Catalog
    tab=Catalog(src,'dev',False);records=[]
    try:
        for (who,p,y),flag,info in tab.cases():
            if not info:continue
            row=tab.read(info)
            if row is None:continue
            x,a,b=row
            records.append((who,y,represent(x[round(a*HZ):round(b*HZ)])))
    finally:tab.close()
    k=np.array([t[0]%5 for t in records]);y=np.array([t[1]for t in records])
    x=np.stack([t[2]for t in records])
    w=solve(x[k==3],y[k==3])
    z=responses(w,x).argmax(1)
    counts={str(j):np.bincount(4*y[k==j]+z[k==j],minlength=16).reshape(4,4).tolist()for j in [2,4]}
    return w,int((k==3).sum()),counts
