"""Fresh synthetic paired trials for the follow-up. Only the waveform enters analysis."""
import hashlib,io,json,wave
import numpy as np

N=512
SEEDS={'aligned':4103871,'offset':9076253,'joined':6403357,'slipped':9306721,
       'glitch1':9019577,'glitch2':1608323,'duet':7798933}


def wavefile(x):
    data=np.rint(np.clip(x,-.999,.999)*32768).astype('<i2').tobytes()
    buf=io.BytesIO()
    with wave.open(buf,'wb') as f:
        f.setparams((1,2,16000,0,'NONE','not compressed'))
        f.writeframes(data)
    return buf.getvalue()


def suite(name):
    rng=np.random.default_rng(SEEDS[name])
    def tone(p,d):
        delta=rng.uniform(-.5,.5) if name in ('offset','slipped') else 0
        amp=rng.uniform(.26,.48)
        phase=rng.uniform(-np.pi,np.pi)
        t=np.arange(N*d)
        a=2*np.pi*(7+2*p+delta)*t/N+phase
        if name=='slipped':
            return amp*(np.sin(a)+.24*np.cos(2*a+.2))*np.linspace(.65,1,len(a))
        if name=='duet':
            alt=(p+3)%8
            return .19*np.sin(a)+.50*np.cos(2*np.pi*(7+2*alt)*t/N)
        return amp*np.sin(a)
    for _ in range(8):
        q=int(rng.integers(1,7))
        d1=int(rng.integers(7,13))
        d2=int(rng.integers(4,10))
        gap=0 if name=='joined' else int(rng.integers(3,10))
        last=tone(q,d2)
        common=np.concatenate((np.zeros(gap*N),last))
        shift=int(rng.integers(1,N//2+1)) if name=='slipped' else 0
        def noise(n):
            if name=='slipped':return rng.normal(0,.045,n)
            return rng.uniform(-.012,.012,n)
        tail=common+noise(len(common))
        for z in rng.permutation([q-1,q,q+1]):
            p=int(z)
            first=tone(p,d1)
            if name=='joined' and p==q:
                first=np.tile(last[:N],d1)
            if name in ('glitch1','glitch2'):
                n=1 if name=='glitch1' else 2
                first[N*2:N*(2+n)]=tone((p+3)%8,n)
            x=np.concatenate((first+noise(len(first)),tail))
            if shift:
                x=np.concatenate((np.zeros(shift),x[:-shift]))
            yield wavefile(x),[(p,d1),(q,d2)]


def manifest():
    result={}
    for name,seed in SEEDS.items():
        h=hashlib.sha256()
        truth=hashlib.sha256()
        c=0
        for wave_bytes,events in suite(name):
            h.update(len(wave_bytes).to_bytes(8,'big')+wave_bytes)
            truth.update(json.dumps(events,separators=(',',':')).encode()+b'\n')
            c+=1
        result[name]=dict(seed=seed,count=c,wave_sha256=h.hexdigest(),label_sha256=truth.hexdigest())
    return result
