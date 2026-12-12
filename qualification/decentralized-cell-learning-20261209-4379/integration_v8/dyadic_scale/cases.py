"""Synthetic scaled-input cases. No user trajectory and no historical unit rows reused."""
import json,random,hashlib
from pathlib import Path
SEED=437963
DURATIONS=[5000,25000,50000,100000,12500,37500,75000,20000]
def design():
    rng=random.Random(SEED)
    cases=[]
    for ep in range(32):
        rows=[]
        past=0.0
        for tick,dt in enumerate(DURATIONS):
            x=rng.randrange(-2048,2049)/1024
            z=rng.randrange(-2048,2049)/1024
            boundary=(-1 if (tick+ep)%2 else 1)*rng.randrange(4,49)/256
            target=(3*x-2*z+past+boundary)/8
            rows.append([x,z,boundary,target])
            past=x
        cases.append(rows)
    assert len(set(tuple(r) for item in cases for r in item))==256
    return dict(seed=SEED,fields=['x0','x1','boundary','absolute_target'],ticks_us=DURATIONS,episodes=cases)
def blob():return (json.dumps(design(),sort_keys=True,separators=(',',':'))+'\n').encode()
if __name__=='__main__':print(hashlib.sha256(blob()).hexdigest())
