"""Exogenous finite environments. No policy is imported."""
from hashlib import sha256
from itertools import permutations
import random,json

ORIGIN=(5,1,6,0,3,2,4)
ROUNDS=192
SEEDS={'local':181237,'far':269731,'blocks':317213,'fast':415631,'mixed':519967}
SPECS={
    'local':('local','truth'),
    'far':('far','truth'),
    'blocks':('blocks','truth'),
    'early':('blocks','early'),
    'late':('blocks','late'),
    'private':('blocks','bandit'),
    'fast':('fast','early'),
    'mixed':('mixed','early')}
TRIAL_SEEDS=[193+4301*k for k in range(32)]


def cases(name):
    shape,info=SPECS[name]
    r=random.Random(SEEDS[shape])
    noise=random.Random(300887+SEEDS[shape])
    pool=[[],[]]
    for p in permutations(range(7)):
        pool[int(sum(i!=x for i,x in enumerate(p))<=2)].append(p)
    parent=ORIGIN
    for t in range(ROUNDS):
        if shape=='blocks':local=(t//32)%2==0
        elif shape=='fast':local=t%2==0
        elif shape=='mixed':local=r.randrange(4)==0
        else:local=shape=='local'
        p=r.choice(pool[int(local)])
        child=tuple(parent[i] for i in p)
        if info=='truth':flips=(0,0)
        elif info=='early':
            k=noise.randint(1,7)
            flips=(k,k)
        elif info=='late':
            k=noise.randint(0,28)
            flips=(k,k)
        else:flips=(noise.randint(0,28),noise.randint(0,28))
        yield child,flips
        parent=child


def manifest():
    return dict(environment_seeds=SEEDS,selector_seeds=TRIAL_SEEDS,origin=ORIGIN,rounds=ROUNDS,
       scenarios={key:dict(shape=shape,mode=mode,
          sha256=sha256(json.dumps(list(cases(key)),separators=(',',':')).encode()).hexdigest())
          for key,(shape,mode) in SPECS.items()})
