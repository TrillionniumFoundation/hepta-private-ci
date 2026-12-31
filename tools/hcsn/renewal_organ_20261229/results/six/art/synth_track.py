"""Triangular continuous HCSN control. A is the slow state and B drives the source."""
import numpy as np
from synth_words import fields,gestures,STYLES
FS=16000
HOP=40
D=1000*HOP/FS
# F1 F2 F3 voice nasal aspiration turbulence noise-mean noise-bandwidth f0
UNIT=np.array([1400,3600,4100,1.35,1.,1.,1.,8000,4000,300.])
FAST=np.array([9.1,12.2,11.3,5.25,10.1,2.7,2.1,4.2,4.2,11.8])
SLOW=np.array([23.0,27.4,27.0,13.0,25.0,7.1,6.2,10.0,9.5,35.])
LINK=np.array([.22,.26,.25,.11,.22,.10,.075,.15,.15,.31])
def plan(y,style):
    if isinstance(style,(bool,np.bool_))or not isinstance(style,(int,np.integer))or not 0<=int(style)<4:raise ValueError('style')
    pitch,scale,pace,tilt=STYLES[style]
    words=fields(y)
    trajectories=[];cuts=[]
    def pause(track,ms):
        first=np.r_[track,0.,0.,0.,0.,3550.,1600.,pitch]
        trajectories.append(np.tile(first,(round(ms/D),1)))
    def now():return sum(map(len,trajectories))*HOP
    for s,word in enumerate(words):
        gest=gestures(word)
        if not s:pause(gest[0][1:4],135.)
        else:pause(gest[0][1:4],17.)
        lengths=np.maximum(1,np.rint(np.array([r[0]for r in gest])*pace/D).astype(int))
        steps=np.repeat(np.array(gest)[:,1:],lengths,axis=0)
        x=(np.arange(len(steps))+.5)/len(steps)
        focus=[1.,1.08,.91,1.06,1.03,.99][s]
        # Local pitch rise on nuclei and mild final declination.
        contour=([1.015,1.055,.96,1.012,.983,.957][s]+
                 [.082,.115,.040,.126,.095,.071][s]*np.sin(np.pi*x)-
                 [.038,.073,.048,.034,.058,.172][s]*x)
        steps[:,3]*=focus*(1.-.045*x)
        f0=pitch*contour
        a=now()
        trajectories.append(np.column_stack([steps,f0]))
        cuts.append((a,now()))
        pause(gest[-1][1:4],(18.,27.,16.,29.,25.,195.)[s])
    target=np.vstack(trajectories)
    target[:,:3]*=scale
    target[:,7:9]*=scale**.56
    ticks=np.arange(len(target))*D*.001
    target[:,9]*=1.+.0097*np.sin(2*np.pi*4.65*ticks)+.0049*np.sin(2*np.pi*8.29*ticks+.37)
    target[:,3]*=1.+.021*np.sin(2*np.pi*5.41*ticks+.8)
    control=target/UNIT
    if not(np.isfinite(control).all()and control.min()>=0 and control.max()<=1):raise ArithmeticError('control range')
    return control,np.asarray(cuts)
def coefficients():
    k=1./FAST;l=1./SLOW
    r=np.exp(-D*k);v=np.exp(-D*l)
    g=LINK*k*(v-r)/(k-l)
    if min(g)<0 or max(r+g)>=1 or not 0<min(v)<=max(v)<1:raise ArithmeticError('matrix')
    return r,v,g,1.-r-g,1.-v
def smooth(target,native=None,trace=False):
    r,v,g,cr,cv=coefficients()
    a=b=target[0].copy()
    B=np.empty_like(target)
    A=np.empty_like(target)
    for j,p in enumerate(target):
        rb=cr*p;ra=cv*p
        if native is None:
            b,a=r*b+g*a+rb,v*a+ra
        else:
            b,a=native.step(b,a,dict(db=r,da=v,g=g,rb=rb,ra=ra))
        B[j]=b;A[j]=a
    if min(B.min(),A.min())<0 or max(B.max(),A.max())>1.+1e-13:raise ArithmeticError('state range')
    return (B,A) if trace else B*UNIT
