"""Only local synthetic speech. The receiver sees none of these labels or parameters."""
from pathlib import Path
import sys
import numpy as np
BASE=Path(__file__).resolve().parent.parent/'joint_hearing'
sys.path.insert(0,str(BASE))
from source import REGISTER,UNSEEN,NOVEL,noise,text,synth,enrollment,stamp

DEV=[tuple(map(int,t)) for t in '20 49 57 76 83 95 620 311'.split()]+[(10,1),(11,4,7),(14,5),(15,0,1)]
PAIRS='03 30 17 71 26 62 47 94 58 85 39 93 064 406 196 691 225 522 330 033'.split()
EXTRA='3 6 5 9 4 7 86 68 55 00 16 61'.split()
TEST=[tuple(map(int,t)) for t in PAIRS]+[(10+j%6,*map(int,t)) for j,t in enumerate(EXTRA)]
assert len(set(TEST))==32 and not set(TEST).intersection(DEV+NOVEL)
OUTSIDE=('slow down','wait here','purple phone','edge','red box','oh well',
         'cedar tree','amber light','save six','wind from north','eighteen','five cents')
PROFILES=REGISTER+UNSEEN
KINDS=('clean','white6','hum6','burst3')


def condition(x,kind,seed):
    if kind=='clean':
        return x
    rng=np.random.default_rng(seed)
    t=np.arange(len(x))/8000
    z=rng.standard_normal(len(x))
    if kind=='hum6':
        f=rng.uniform(115,195)
        z=np.convolve(z,np.hanning(11)/3,mode='same')
        z+=.45*np.sin(2*np.pi*f*t)+.3*np.sin(2*np.pi*2*f*t)
    elif kind=='burst3':
        env=.3+np.maximum(0,np.sin(2*np.pi*rng.uniform(2,5)*t+rng.uniform(-np.pi,np.pi)))**3*2
        z=z*env
    else:
        assert kind=='white6'
    db=3 if kind=='burst3' else 6
    mixed=x+z*np.linalg.norm(x.astype('f8'))/np.linalg.norm(z)*10**(-db/20)
    return np.rint(mixed).clip(-32768,32767).astype('<i2')
