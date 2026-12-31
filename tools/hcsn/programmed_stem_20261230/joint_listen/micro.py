"""Independent 1152-byte six-bit readout. No path, teacher, old page or corpus."""
import hashlib,struct,wave
import numpy as np
import rhythm as r

FMT='<4s4B18f10f10f'
SIZE=1152
Q=31


def need(cond):
    if not cond:raise ValueError('bad digit head')


def decode(packet):
    need(type(packet) is bytes and len(packet)==SIZE)
    need(hashlib.sha256(packet[:-32]).digest()==packet[-32:])
    header=struct.unpack_from(FMT,packet)
    magic,n,ch,span,dct=header[:5]
    need((magic,n,ch)==(b'LST1',8,16) and span in (0,1,2) and dct in (0,1))
    a=header[5:]
    need(np.isfinite(a).all())
    g,f,norm,lift,comp,anchor,dt,power,b,ready,theta,cut,gap,pre,lo,hi,contrast,flips=a[:18]
    need((pre,lo,hi)==(np.float32(.96).item(),30.,3775.))
    need(0<dt<=8 and 0<power<=.605 and contrast>=0 and flips>=0 and gap>=0)
    need(all(abs(v)<=10 for v in a[:13]))
    kw=dict(n=n,g=g,f=f,norm=norm,lifter=lift,compress=comp,anchor=anchor,dct=bool(dct))
    mix=[b,ready,theta]
    scale,offset=np.split(np.asarray(a[18:]),2)
    need((scale>0).all())
    u=np.frombuffer(packet[160:-32],'u1')
    bits=np.unpackbits(u,bitorder='little').reshape(-1,6)
    code=bits.astype(np.int32)@(1<<np.arange(6))
    need(code.max()<=2*Q)
    weight=(code.reshape(10,128).T-Q)*scale
    return kw,dt,power,mix,span,weight,offset,cut,gap,contrast,flips


def decision(z,cut,gap,admit):
    ids=np.argsort(-z,axis=1,kind='stable')[:,:2]
    high,second=np.take_along_axis(z,ids,axis=1).T
    return np.where(admit & (high>=cut) & (high-second>gap),ids[:,0],-1)


def status(value):
    return dict(status='hypothesis' if value>=0 else 'unknown',digit=int(value) if value>=0 else None,
                authority='DENY_ALL',external_actions=0)


def split(w):
    # Same interval test as joint_confirm_voice. No simultaneous handwriting needed.
    u=w.astype('f8')
    u-=u.mean()
    power=np.mean(u[:len(u)//80*80].reshape(-1,80)**2,axis=1)
    if len(power)<14:return False
    peak=power.max()
    active=np.r_[0,np.cumsum(power>=.02*peak)]
    quiet=np.lib.stride_tricks.sliding_window_view(power<=.001*peak,6).all(1)
    return bool(np.any(quiet&(active[:-6]>=4)&((active[-1]-active[6:])>=4)))


def screen(w,s,contrast,flips):
    e,p=s
    v=w>w.mean()
    power=p[2].sum(0)
    # Formants spread energy. Extremely narrow tones can survive a gap and energy screen.
    broad=power.sum()**2>3.5*(power@power)
    return bool(e.max()>=contrast*max(1.e-10,np.percentile(e,8)) and
                np.count_nonzero(v[1:]!=v[:-1])>=flips and broad and not split(w))


class Micro:
    def __init__(self,packet):
        self.cfg=decode(packet)

    def score(self,waves):
        kw,dt,power,mix,span,weight,bias,cut,gap,contrast,flips=self.cfg
        specs=[r.analyse(w) for w in waves]
        allow=np.array([screen(w,s,contrast,flips)for w,s in zip(waves,specs)])
        seq=np.stack([r.drive(s,**kw)for s in specs])
        projected=r.vectors(r.expose(seq,dt=dt,strength=power),span,mix)
        z=np.einsum('ik,kj->ij',projected,weight,optimize=False)+bias
        return z,decision(z,cut,gap,allow),allow

    def _one(self,w):
        return status(self.score([w])[1][0])

    def hear_pcm(self,samples,rate):
        try:return self._one(r.pcm(samples,rate))
        except (TypeError,ValueError,OverflowError):return status(-1)

    def hear_wav(self,wav_bytes):
        try:return self._one(r.from_wave(wav_bytes))
        except (TypeError,ValueError,OverflowError,wave.Error,EOFError,struct.error):return status(-1)
