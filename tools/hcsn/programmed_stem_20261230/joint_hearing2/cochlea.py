"""Temporal matching of enhanced stationarity-compensated mel trajectories."""
from pathlib import Path
import sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'joint_hearing'))
from acoustic import BAND,COS,Q,VOCAB,field,q24,masks,spans,need,decode


def frames(wave,threshold=.003,compensate=True):
    need(type(wave) is np.ndarray and wave.dtype==np.dtype('<i2') and wave.ndim==1
         and 480<=len(wave)<=48000)
    z=wave.astype('f8')/32768
    z-=z.mean()
    z=np.pad(z,(0,(-(len(z)-200))%80))
    fr=np.lib.stride_tricks.sliding_window_view(z,200)[::80]
    power=(fr**2).mean(1)
    floor=np.quantile(power,.1)
    need(power.max()>max(3*floor,1.e-9))
    hp=z.copy()
    hp[1:]-=.96*z[:-1]
    freq=np.lib.stride_tricks.sliding_window_view(hp,200)[::80]
    bank=abs(np.fft.rfft(freq*np.hanning(200),n=256))**2@BAND
    smooth=(bank+np.vstack((bank[0],bank[:-1]))+np.vstack((bank[1:],bank[-1])))/3
    if compensate:
        quiet=power<=np.quantile(power,.25)
        static=smooth[quiet].mean(0)
        noise=1.25*static
        smooth=np.maximum(smooth-noise,0)
    energy=smooth.sum(1)
    need(energy.max()>1.e-9)
    use=np.flatnonzero((energy>=energy.max()*.005)&(power>=max(1.65*floor,power.max()*.0005)))
    need(len(use))
    region=slice(max(0,use[0]-1),use[-1]+2)
    p=smooth[region]
    spec=np.log1p(p/(p.max()*threshold))
    contour=np.log(np.maximum(power[region]-floor,.003*power.max())/power.max())
    return np.column_stack((spec@COS/7,1+contour/5)).clip(-1,1)


def projects(x,mode):
    return q24(field(x,mode))


class Model:
    def __init__(self,enrollment,mode='full',**kwargs):
        self.cfg=kwargs
        self.mode=mode
        frameset=[frames(x,**kwargs) for x in enrollment]
        x=np.stack([spans(f,np.array([0]),np.array([len(f)]))[0] for f in frameset])
        self.durations=np.array(list(map(len,frameset))).reshape(2,16).mean(0)*.82
        self.keys=projects(x,mode)
    
    def measure(self,wave):
        grid,a,b,x=masks(frames(wave,**self.cfg))
        y=projects(x,self.mode)
        dot=y.astype('i8')@self.keys.astype('i8').T
        return grid,a,b,dot.reshape(len(x),-1,16).max(1)/(Q*Q)

    def analyze(self,wave):
        return decode(*self.measure(wave),self.durations)


class Enhanced:
    def __init__(self,enrollment):
        # Both resolutions are evaluated on exactly the same incoming PCM.
        self.near=Model(enrollment,mode='full',threshold=.003)
        self.wide=Model(enrollment,mode='full',threshold=.01)

    def analyze(self,wave):
        from paths import rank,Decision
        try:
            grid,a,b,near=self.near.measure(wave)
            other,c,d,wide=self.wide.measure(wave)
        except ValueError:
            return Decision()
        assert np.array_equal(grid,other) and np.array_equal(a,c) and np.array_equal(b,d)
        return rank(grid,a,b,(near+wide)/2,self.near.durations)

    def hear(self,wave,second=None):
        from paths import agreement
        x=self.analyze(wave)
        words=x.admit(.07) if second is None else agreement(x,self.analyze(second))
        return dict(words=[VOCAB[i] for i in words],status='hypothesis' if words else 'unknown',
                    authority='DENY_ALL',external_actions=0)
