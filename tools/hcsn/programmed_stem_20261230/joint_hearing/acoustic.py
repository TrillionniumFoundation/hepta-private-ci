"""An eight-bin spoken-unit feature for proposed spans of a continuous PCM signal."""
from pathlib import Path
import sys
import base64
from hashlib import sha256
import json
import zlib
import numpy as np
ROOT=Path(__file__).resolve().parent
E=ROOT.parent
sys.path.insert(0,str(E))
import audio_cell
import stem

Q=1<<24
DIGITS='zero one two three four five six seven eight nine'.split()
SITES='amber cedar silver pine cloud north'.split()
VOCAB=tuple(DIGITS+SITES)
BAND,COS=audio_cell._filters()


def need(ok):
    if not ok:
        raise ValueError('unsupported acoustic packet')


def normalized(x):
    return (x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1.e-9)).astype('<f4')


def frame(wave):
    need(type(wave) is np.ndarray and wave.ndim==1 and wave.dtype==np.dtype('<i2')
         and 480<=len(wave)<=48000)
    z=wave.astype('f8')/32768
    z-=z.mean()
    z=np.pad(z,(0,(-(len(z)-200))%80))
    def split(v):
        return np.lib.stride_tricks.sliding_window_view(v,200)[::80]
    power=(split(z)**2).mean(1)
    need(power.max()>1.e-9)
    floor=np.percentile(power,5)
    need(power.max()>3*floor)
    use=np.flatnonzero(power>=max(floor*2.2,power.max()*10**(-3.2)))
    region=slice(max(0,use[0]-1),use[-1]+2)
    z[1:]-=.97*z[:-1].copy()
    spec=abs(np.fft.rfft(split(z)*np.hanning(200),n=256))**2@BAND
    # Estimate the stationary background from the incident stream alone.
    spec=np.maximum(spec-np.percentile(spec,5,axis=0),0)[region]
    logp=np.log(np.maximum(spec/max(spec.max(),1.e-10),1.e-6))
    rel=np.log(np.maximum(power[region]/power.max(),1.e-6))
    return np.column_stack((logp@COS/10,1+rel/5)).clip(-1,1)


def spans(signal,begin,end):
    # Exact fractional frame overlaps from a single piecewise-linear integral.
    prefix=np.vstack((np.zeros((1,16)),np.cumsum(signal,axis=0)))
    pos=(begin[:,None]*(8-np.arange(9))+end[:,None]*np.arange(9))/8
    lo=pos.astype('i8')
    hi=np.minimum(lo+1,len(signal))
    integral=prefix[lo]+(prefix[hi]-prefix[lo])*(pos-lo)[:,:,None]
    v=np.diff(integral,axis=1)*8/(end-begin)[:,None,None]
    v[:,:,15]+=1-v[:,:,15].max(1,keepdims=True)
    v-=.75*v.mean(1,keepdims=True)
    v[:,:,15]*=.5
    return v.clip(-1.65,1.65)


def field(x,mode='full',backend='f64'):
    # Same paired recurrent state and readout shape as the old digit keys.
    if mode=='raw':
        return normalized(x.reshape(len(x),-1))
    size=32 if mode=='reset' else 128
    if len(x)>size:
        return np.concatenate([field(x[j:j+size],mode,backend) for j in range(0,len(x),size)])
    u=.6*np.concatenate((x,-x))
    if mode=='reset':
        u=u.reshape(-1,1,16)
    z,_=stem.recurrent(u,backend=backend,dt=2.)
    a,b=np.split(z.reshape(2*len(x),8,48),2)
    h=a-b
    if mode!='reset':
        h[:,1:,:16]-=np.exp(-1.5)*h[:,:-1,:16].copy()
    return normalized(h.reshape(len(x),384))


def q24(values):
    return np.rint(values.astype('f8')*Q).astype('<i4')


def old_window(waves,backend='f64'):
    lengths=np.array([len(w) for w in waves])
    if lengths.min()<200 or lengths.max()>4096:
        raise ValueError('outside original digit contract')
    x=np.zeros((len(waves),4096),'f4')
    for i,w in enumerate(waves):
        x[i,:len(w)]=w/32768.
    v=audio_cell.drives(x,lengths)
    v-=.75*v.mean(1,keepdims=True)
    v[:,:,15]*=.5
    return q24(field(v,backend=backend))


def synthetic_word(w):
    t=frame(w)
    return spans(t,np.array([0]),np.array([len(t)]))[0],len(t)


def classes(q,bank,labels):
    # Q24 dot products expressed in units of squared Q24.
    raw=q.astype('i8')@bank.astype('i8').T
    return np.stack([raw[:,labels==k].max(1) for k in range(10)],1).astype('f8')/(Q*Q)


def masks(signal):
    # 40 ms hops, minimum 120 ms and maximum 840 ms per lexical unit.
    edges=np.unique(np.r_[0,np.arange(4,len(signal)-1,4),len(signal)])
    a,b=np.triu_indices(len(edges),1)
    width=edges[b]-edges[a]
    keep=(width>=12)&(width<=84)
    need(keep.any())
    i,j=a[keep],b[keep]
    return edges,i,j,spans(signal,edges[i],edges[j])


def decode(edges,i,j,scores,durations):
    # One open grammar: 1..4 digits, or one site followed by 1..3 digits.
    # Viterbi retains an independently scored best path for every length.
    n=len(edges)
    span=edges[j]-edges[i]
    penalty=.11*np.log(span[:,None]/durations[None,:])**2
    emission=(scores-penalty)*span[:,None]-1.6
    best=emission[:,:10].argmax(1)
    first=emission.argmax(1)
    paths=[{} for k in range(5)]
    paths[0][0]=(0.,(),())
    result={}
    for depth in range(1,5):
        prev=paths[depth-1]
        out=paths[depth]
        token=first if depth==1 else best
        for k,(start,end) in enumerate(zip(i,j,strict=True)):
            if start not in prev:
                continue
            label=token[k]
            if end==n-1 and label>=10:
                label=best[k]
            score,seq,conf=prev[start]
            score+=emission[k,label]
            if end not in out or score>out[end][0]:
                pair=scores[k] if depth==1 and end!=n-1 else scores[k,:10]
                gap=float(pair[label]-np.partition(pair,-2)[-2]) if label==pair.argmax() else 0.
                out[end]=score,seq+(int(label),),conf+((float(pair[label]),gap),)
        if n-1 in out:
            result[depth]=out[n-1]
    if not result:
        return (),False,{}
    _,tokens,confidence=max(result.values(),key=lambda z:z[0])
    accepted=all(sim>=.56 and gap>=.05 for sim,gap in confidence)
    return tokens,accepted,{k:v[1] for k,v in result.items()}


class Hearing:
    def __init__(self,old,labels,enrollment):
        self.old=old
        self.labels=labels
        x,d=zip(*map(synthetic_word,enrollment))
        self.rates=np.asarray(d).reshape(-1,len(VOCAB)).mean(0)*.82
        self.keys={mode:q24(field(np.stack(x),mode)) for mode in ('full','raw','reset')}
        need(len(enrollment)==2*len(VOCAB))

    def pack(self):
        payload=self.keys['full'].tobytes()+self.rates.astype('<f8').tobytes()
        return (json.dumps(dict(schema='hearing.Q24.1',tokens=VOCAB,
                     payload=base64.b64encode(zlib.compress(payload,9)).decode('ascii'),
                     sha256=sha256(payload).hexdigest()),sort_keys=True)+'\n').encode('ascii')

    @classmethod
    def load(cls,old,labels,packet,digest):
        need(sha256(packet).hexdigest()==digest)
        data=json.loads(packet)
        need(data['schema']=='hearing.Q24.1' and data['tokens']==list(VOCAB))
        buf=zlib.decompress(base64.b64decode(data['payload'],validate=True))
        need(len(buf)==32*384*4+16*8 and sha256(buf).hexdigest()==data['sha256'])
        self=cls.__new__(cls)
        self.old,self.labels=old,labels
        self.keys={'full':np.frombuffer(buf,'<i4',32*384).reshape(32,384)}
        self.rates=np.frombuffer(buf,'<f8',16,32*384*4)
        need(np.all((self.rates>=1)&(self.rates<=600)))
        need(np.all(abs(np.linalg.norm(self.keys['full'],axis=1)/Q-1)<.00001))
        return self

    def analyze(self,wave,controls=False):
        edges,i,j,x=masks(frame(wave))
        ext={}
        for mode in (('full','raw','reset') if controls else ('full',)):
            features=q24(field(x,mode))
            if mode=='full':
                native=classes(features,self.old,self.labels)
            value=features.astype('i8')@self.keys[mode].astype('i8').T
            ext[mode]=value.reshape(len(x),-1,len(VOCAB)).max(1)/(Q*Q)
        old=ext['full'].copy()
        old[:,:10]=native
        both=ext['full'].copy()
        both[:,:10]=np.maximum(native,both[:,:10])
        options=dict(overlay=both)
        if controls:
            options.update(originalDigits=old,external=ext['full'],raw=ext['raw'],reset=ext['reset'])
            mutated=ext['full'].copy()
            mutated[:,:10]=np.maximum(np.roll(native,1,axis=1),mutated[:,:10])
            options['wrongOldLabels']=mutated
        result={name:decode(edges,i,j,score,self.rates) for name,score in options.items()}
        if controls:
            top,accept,length=result['overlay']
            other,gate,_=result['raw']
            result['agreement']=top,bool(accept and gate and top==other),length
        return result

    def hear(self,wave):
        try:
            tokens,accepted,_=self.analyze(wave,False)['overlay']
        except ValueError:
            tokens,accepted=(),False
        return dict(status='hypothesis' if accepted else 'unknown',
                    words=[VOCAB[i] for i in tokens] if accepted else [],
                    authority='DENY_ALL',external_actions=0)
