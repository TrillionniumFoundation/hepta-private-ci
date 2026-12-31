"""Independent unsigned NumPy oracle. Inspect the two scales and compare every HIA register."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from binding import *

def fixed(x,ph,separate=True):
    p,h=ph.T
    dyn=h!=0
    u=np.full((len(x),12),Q//2,dtype="<u8")
    v=u.copy()
    i=np.zeros_like(u)
    j=i.copy()
    def shift(y):
        k=np.searchsorted(np.array([Q<<t for t in range(10,15)],"<u8"),y,side="right")
        return (k+9).astype("<u8")
    for z in x.T:
        a=np.where(z[:,None]>0,p,100-p)
        positive=a*((100-h)*u+h*v)
        negative=(100-a)*(h*u+(100-h)*v)
        total=positive+negative
        if separate:
            l=shift(np.where(dyn,total,2*positive))
            r=shift(np.where(dyn,total,2*negative))
        else:
            l=r=shift(total)
        u=positive>>l
        v=negative>>r
        i+=l;j+=r
    need(np.all(i[:,dyn]==j[:,dyn]))
    dead=((u==0)|(v==0))
    if separate:need(not np.any(dead))
    peak=np.maximum(i,j).max(1,keepdims=True)
    up=u>>np.minimum(peak-i,63)
    down=v>>np.minimum(peak-j,63)
    words=np.stack([up,down,i,j],axis=-1).reshape(len(x),48)
    return words,dead,u,v

def exact(words,H,mag,bits):
    u=words[:,::4]
    v=words[:,1::4]
    s=(u+v).sum(1,keepdims=True)
    need(min(s[:,0])>=Q//2 and max(s[:,0])<=24*Q)
    scale=1<<bits
    def ratio(z):
        den=(s>>14) if bits==28 else s
        numer=(z<<14) if bits==28 else z*scale
        return ((numer+(den>>1))//den).astype("<i8")
    a=ratio((u+v)[:,[0,1,3,7]])
    d=(u[:,:2].astype("<i8")-v[:,:2].astype("<i8"))
    m=ratio(abs(d).astype("<u8"))*np.sign(d)
    old=np.rint(H[:,[0,4]]*scale).astype("<i8")
    b=old[:,:1]
    r=((a*abs(b)+(scale//2))>>bits)*np.sign(b)
    q=np.column_stack([old,m,r])
    raw=q*mag.astype("<i8")*np.array(SIGNS,"<i8")
    return np.column_stack([np.maximum(raw,0).sum(1),np.maximum(-raw,0).sum(1)]).astype("<u8")

def recover(words):
    radii=words[:,0::4].astype("<f8")
    negative=words[:,1::4].astype("<f8")
    area=(radii+negative).sum(1,keepdims=True)
    return (radii+negative)/area,(radii-negative)/area

def effects(x,H,ph,f64ref,fields):
    # Negative control. Force one scale even at h=0.
    words,lost,u,v=fixed(x,ph,False)
    a,d=recover(words)
    z=np.column_stack([H,d,np.zeros_like(a),a*H[:,:1]])
    prediction=parts.prediction(z,fields)
    out=dict(affected_rows=int(lost.any(1).sum()),affected_models=int(lost.sum()),
             static_state_force=int(lost[:,::4].sum()),max_abs_diff=float(abs(f64ref-prediction).max()),
             sign_mismatch=int(((prediction>0)!=(f64ref>0)).sum()))
    # An unconditional signed bias for h=0 depends only on excess observations.
    p=ph[::4,0].astype(float)/100
    expected=np.tanh(.5*x.sum(1,keepdims=True)*np.log(p/(1-p)))
    oldu=u[:,::4].astype(float)
    oldv=v[:,::4].astype(float)
    bad=(oldu-oldv)/(oldu+oldv)
    out.update(max_conditional_error=float(abs(bad-expected).max()),
               conditional_sign=int((np.sign(bad)!=np.sign(expected)).sum()),
               above_one=int((abs(bad-expected)>1).sum()))
    return out
