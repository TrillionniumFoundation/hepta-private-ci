"""Two hidden schedules, each with no local transitions at all."""
from pathlib import Path
import random,json,sys,hashlib
from itertools import permutations
sys.path.insert(0,str(Path(__file__).resolve().parent))
from chooser_cases import ORIGIN,ROUNDS,TRIAL_SEEDS
SEED=20031931


def cases(phase,early):
    rng=random.Random(SEED)
    error=random.Random(SEED+90013)
    pools={3:[],7:[]}
    for p in permutations(range(7)):
        count=sum(i!=j for i,j in enumerate(p))
        if count in pools:pools[count].append(p)
    parent=ORIGIN
    for i in range(ROUNDS):
        brief,wide=(rng.choice(pools[k]) for k in (3,7))
        p=(brief,wide)[(phase+i//32)%2]
        child=tuple(parent[j] for j in p)
        k=error.randint(1,7) if early else 0
        yield child,k
        parent=child


def manifest():
    return dict(seed=SEED,rounds=ROUNDS,selector_seeds=TRIAL_SEEDS,lookback=8,
        suites={str((phase,early)):hashlib.sha256(json.dumps(list(cases(phase,early)),
                separators=(',',':')).encode()).hexdigest() for phase in range(2) for early in (False,True)},
        cost='sum over both phases, any past-locality-only rule has the same distribution at each index',
        predictors=['single frozen gate','smoothed ordinary count','past cumulative leader',
             'last gap','last eight gaps','always transfer','always fresh','free hindsight'])