"""Balanced new full pitch-pair sweep, no reused waveform or threshold tuning."""
from hashlib import sha256
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import offset_cases as g
import numpy as np

SEED=62538177
N=512


def cases():
    rng=np.random.default_rng(SEED)
    def sound(p,d,delta):
        freq=(7+2*p+delta)
        phase=rng.uniform(-np.pi,np.pi)
        amp=rng.choice([.26,.36,.49])
        x=amp*np.sin(2*np.pi*freq*np.arange(d*N)/N+phase)
        return x+rng.choice([.012,-.012],size=d*N)
    for i in range(8):
        for j in range(8):
            for gap in [2,0]:
                d,e=map(int,rng.integers(2,14,size=2))
                a=sound(i,d,rng.choice([-.5,.5]))
                b=sound(j,e,rng.uniform(-.5,.5))
                blank=rng.uniform(-.012,.012,gap*N)
                yield g.wavefile(np.concatenate((a,blank,b))),[(i,d),(j,e)],gap


def manifest():
    h=sha256()
    t=sha256()
    total=0
    for wavefile,events,gap in cases():
        h.update(len(wavefile).to_bytes(8,'big')+wavefile)
        t.update(json.dumps([events,gap],separators=(',',':')).encode()+b'\n')
        total+=1
    return dict(seed=SEED,n=total,wave_sha256=h.hexdigest(),target_sha256=t.hexdigest())
