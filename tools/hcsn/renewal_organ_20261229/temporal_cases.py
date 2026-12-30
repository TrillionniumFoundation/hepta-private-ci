"""Independent integer reference and deterministic synthetic one-hot clocks.
The implementation uses an increment, including negative integer floor for decay.
"""
import itertools,random
from hashlib import sha256

T=1_500_000
H=1<<61
Q=1<<24
L=1<<37
STEPS=(1,2,564,565,1180,1181,1571,1572,T-1,T,T+1,30_000_000)
SEEDS=dict(shocks=347413,clock=872137,uniform=561991,hidden=998621)


def start(p):
    return tuple(H*int(k==p) for k in range(8))


def tick(x,d,j):
    if not (len(x)==8 and 0<=j<8 and d>=1):raise ValueError('step')
    z=tuple(v+d*(H*int(k==j)-v)//(T+d) for k,v in enumerate(x))
    if not all(0<=(v*T+H*d*int(k==j))-z[k]*(T+d)<T+d for k,v in enumerate(x)):
        raise ArithmeticError('update')
    if not (0<=H-sum(z)<8*(T+1)):raise ArithmeticError('mass bound')
    return z


def read(x):
    return tuple(v>>37 for v in x)


def after(x,sequence):
    for d,j in sequence:x=tick(x,d,j)
    return x


def jittered(v,e,rng):
    return tuple(max(0,min(Q,q+rng.randint(-e,e))) for q in read(v))


def generate(name):
    rng=random.Random(SEEDS.get(name,1))
    if name=='pairs':
        for p,j,d in itertools.product(range(8),range(8),STEPS):
            a=start(p)
            yield read(a),read(tick(a,d,j)),d,0,0,j,1
        return
    if name=='shocks':
        for a,b,j in itertools.product(range(8),repeat=3):
            x=tick(start(a),rng.choice(STEPS),b)
            y=tick(x,1,j)
            # Independently round the target down and every competitor up in the score.
            left=tuple(min(Q,max(0,v+(2 if i==j else -2))) for i,v in enumerate(read(x)))
            right=tuple(min(Q,max(0,v+(-2 if i==j else 2))) for i,v in enumerate(read(y)))
            yield left,right,1,2,0,j,1
        return
    for trial in range(768):
        p=start(rng.randrange(8))
        for _ in range(rng.randrange(12)):
            p=tick(p,rng.choice(STEPS),rng.randrange(8))
        e=trial%3
        if name=='clock':
            seq=[(rng.randint(1,1600),rng.randrange(8))]
            tolerance=rng.choice([0,1,3,17])
        elif name=='uniform':
            z=rng.randrange(8)
            seq=[(rng.choice(STEPS),z) for _ in range(rng.randint(2,8))]
            tolerance=0
        elif name=='hidden':
            n=rng.randint(2,8)
            seq=[(rng.choice([1,1,1,2,6,25,1200,1600000]),rng.randrange(8)) for _ in range(n)]
            tolerance=0
        else:raise ValueError('suite')
        q=after(p,seq)
        elapsed=sum(d for d,j in seq)
        measured=max(1,elapsed+rng.randint(-tolerance,tolerance))
        yield jittered(p,e,rng),jittered(q,e,rng),measured,e,tolerance,seq[-1][1],len(seq)


def manifest():
    out={}
    for name in ['pairs',*SEEDS]:
        h=sha256()
        n=0
        for example in generate(name):
            h.update(repr(example).encode()+b'\n')
            n+=1
        out[name]=dict(count=n,seed=SEEDS.get(name),sha256=h.hexdigest())
    return out
