"""Self-contained hand-specified synthetic challenge. No dependency on an encoder."""
import hashlib
import io
import json
import wave
import numpy as np

RATE=16000
WIDTH=512
SEEDS={'aligned':803611,'shift':414683,'no_gap':961791,'interference':725023,'triples':374909}


def pcm(samples):
    data=np.rint(np.clip(samples,-.999,.999)*32768).astype('<i2').tobytes()
    buf=io.BytesIO()
    with wave.open(buf,'wb') as f:
        f.setparams((1,2,RATE,0,'NONE','not compressed'))
        f.writeframes(data)
    out=buf.getvalue()
    assert out[44:]==data
    return out


def silence(g,rng,noisy):
    if noisy:
        return rng.normal(0,.045,size=WIDTH*g)
    return rng.uniform(-.012,.012,size=WIDTH*g)


def tone(rng,bin_id,duration,mode):
    n=WIDTH*duration
    t=np.arange(n)
    k=7+2*bin_id
    phase=rng.uniform(-np.pi,np.pi)
    amp=rng.uniform(.26,.48)
    if mode=='shift':
        detune=rng.uniform(-.40,.40)
        phase_array=2*np.pi*(k+detune)*t/WIDTH+phase
        signal=amp*(np.sin(phase_array)+.24*np.cos(2*phase_array+.2))
        signal*=np.linspace(.65,1,n)
        if duration>=6 and rng.random()<.5:
            signal[2*WIDTH:3*WIDTH]=0.
        return signal+rng.normal(0,.045,n)
    signal=amp*np.sin(2*np.pi*k*t/WIDTH+phase)
    if mode=='interference':
        competitor=7+2*int(rng.integers(8))
        signal=.19*np.sin(2*np.pi*k*t/WIDTH+phase)+.50*np.cos(2*np.pi*competitor*t/WIDTH)
    return signal+rng.uniform(-.012,.012,n)


def suite(name):
    """Paired trials hold the entire second note and gap byte-identical."""
    rng=np.random.default_rng(SEEDS[name])
    if name=='triples':
        for _ in range(12):
            events=[(int(rng.integers(8)),int(rng.integers(1,32))) for _ in range(3)]
            gap=int(rng.integers(2,7))
            seq=[]
            for i,(pitch,d) in enumerate(events):
                if i:
                    seq.append(silence(gap,rng,False))
                seq.append(tone(rng,pitch,d,'aligned'))
            yield pcm(np.concatenate(seq)),events,gap
        return
    gaps=dict(aligned=[2,5,10,16,32,64,96],shift=[3,12,33,67],
              no_gap=[0,1],interference=[4,16])[name]
    for gap in gaps:
        for trial in range(3):
            p=int(rng.integers(1,7))
            delta=int(rng.integers(1,min(p,7-p)+1))
            d1=int(rng.integers(3,13))
            d2=int(rng.integers(3,10))
            common=np.concatenate((silence(gap,rng,name=='shift'),tone(rng,p,d2,name)))
            shift=int(rng.integers(1,257)) if name=='shift' else 0
            for first in rng.permutation([p-delta,p,p+delta]):
                wave0=np.concatenate((tone(rng,int(first),d1,name),common))
                if shift:
                    wave0=np.concatenate((np.zeros(shift),wave0[:-shift]))
                yield pcm(wave0),[(int(first),d1),(p,d2)],gap


def manifest():
    meta={}
    for name,seed in SEEDS.items():
        cases=list(suite(name))
        waves=hashlib.sha256()
        truth=hashlib.sha256()
        for raw,events,gap in cases:
            waves.update(len(raw).to_bytes(8,'big')+raw)
            truth.update(json.dumps([events,gap],separators=(',',':')).encode()+b'\n')
        meta[name]=dict(seed=seed,clips=len(cases),wave_sha256=waves.hexdigest(),
                        label_sha256=truth.hexdigest())
    return meta


if __name__=='__main__':
    print(json.dumps(manifest(),indent=1,sort_keys=True))
