"""Fresh symbolic environments; observers are given public parent weights only."""
from itertools import combinations
from hashlib import sha256
import random,json

ID=tuple(range(16))
A0=(11,2,15,4,1,7,12,0,13,9,5,8,3,14,10,6)
B0=(6,0,4,10,15,9,3,13,5,8,11,2,14,7,1,12)
SPECS={'single':(611359,64),'double':(779291,64),'mixed':(801121,96),'worst':(905011,32)}
NOISE_SEED=6277373
NOISE_TRIALS=2048
PAIRS=list(combinations(ID,2))


def change(rng,kind):
    if kind=='worst':pairs=((0,15),(1,2))
    elif kind=='single':pairs=(rng.choice(PAIRS),)
    elif kind=='double':pairs=rng.sample(PAIRS,2)
    elif kind=='mixed':
        a,b,c,d=rng.sample(ID,4)
        pairs=rng.choice([(),((a,b),),((a,b),(b,c)),((a,b),(c,d))])
    else:raise ValueError('unknown kind')
    out=list(ID)
    for i,j in pairs:out[i],out[j]=out[j],out[i]
    return tuple(out)


def sequence(kind):
    seed,count=SPECS[kind]
    rng=random.Random(seed)
    noise=random.Random(seed+15911)
    a,b=A0,B0
    def errors():
        if kind=='worst':return (16,32)
        e=noise.randrange(3) if kind=='mixed' else 2
        return tuple(sorted(noise.sample(range(1,33),e)))
    for _ in range(count):
        a=tuple(a[i] for i in change(rng,kind))
        b=tuple(b[i] for i in change(rng,kind))
        # The third edge is never queried by the compositional tracker.
        yield a,b,errors(),errors(),errors()


def manifest():
    return dict(seed=NOISE_SEED,episodes_per_noise=NOISE_TRIALS,noise_per_10000=[100,300,600,1200],
        tasks={kind:dict(seed=seed,n=n,
        digest=sha256(json.dumps(list(sequence(kind)),separators=(',',':')).encode()).hexdigest())
        for kind,(seed,n) in SPECS.items()})
