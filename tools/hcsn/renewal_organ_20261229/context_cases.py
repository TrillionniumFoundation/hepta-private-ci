"""Fresh settings covering both predictable and deliberately uninformative contexts."""
import random,hashlib,itertools,json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from chooser_cases import ORIGIN,ROUNDS,TRIAL_SEEDS
SEEDS={'alternate':613517,'pair':727091,'blocks':810239,'markov':939017,'iid':1051763}
SPECS={'fast_truth':('alternate','truth'),'fast_early':('alternate','early'),
      'fast_late':('alternate','late'),'fast_private':('alternate','bandit'),
      'slow':('blocks','early'),'pair':('pair','early'),
      'markov':('markov','early'),'iid':('iid','early')}


def cases(name):
    shape,info=SPECS[name]
    rng=random.Random(SEEDS[shape])
    noise=random.Random(SEEDS[shape]+301373)
    pool=[[],[]]
    for p in itertools.permutations(range(7)):
        pool[int(sum(z!=i for i,z in enumerate(p))<=2)].append(p)
    parent=ORIGIN
    local=False
    for t in range(ROUNDS):
        if shape=='alternate':local=t%2==0
        elif shape=='pair':local=(t//2)%2==0
        elif shape=='blocks':local=(t//32)%2==0
        elif shape=='markov':
            if rng.randrange(8)!=0:local=not local
        elif shape=='iid':local=rng.randrange(2)==0
        else:raise ValueError('unknown schedule')
        rel=rng.choice(pool[int(local)])
        child=tuple(parent[i] for i in rel)
        if info=='bandit':flips=(noise.randint(0,28),noise.randint(0,28))
        else:
            k=noise.randint(1,7) if info=='early' else noise.randint(0,28) if info=='late' else 0
            flips=(k,k)
        yield child,flips
        parent=child


def manifest():
    return {key:dict(seed=SEEDS[shape],profile=shape,information=info,
              sha256=hashlib.sha256(json.dumps(list(cases(key)),separators=(',',':')).encode()).hexdigest())
              for key,(shape,info) in SPECS.items()}
