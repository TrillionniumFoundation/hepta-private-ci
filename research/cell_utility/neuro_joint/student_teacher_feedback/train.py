"""Update only from completed probes. No exact-law integration in the training entrypoint."""
from hashlib import sha256
import json
from pathlib import Path

from ..student_fresh.live import parse
from . import server as s

c,check = s.c,s.check
HERE = Path(__file__).parent
DEV = "00"*32
STEPS = (32,128,512,2048)
STREAMS = 16


def train(sequence,steps):
    limited,permitted = c.Learner(),c.Learner()
    checkpoints = {}
    for i,world in enumerate(sequence,1):
        brief = c.probe(s.Device(world,False),False)
        full = c.probe(s.Device(world,True),True)
        check(brief[1:3]==full[1:3] and brief[-1]<=full[-1])
        check(limited.feedback(brief)==permitted.feedback(full))
        if i in steps:
            check(limited.scores==permitted.scores)
            family,control = limited.leaders()
            checkpoints[str(i)] = dict(empirical=family,control=control,probe=dict(limited.stats),
                all_bits=dict(permitted.stats),digest=c.z.p.g.root(limited.scores),
                paired_controls=dict(zip(c.CONTROL,limited.scores[len(c.FAMILY):],strict=True)))
    check(len(checkpoints)==len(steps))
    return checkpoints


def run(seed,steps,streams):
    c.rewards.cache_clear()
    return {key:[train(s.stream(seed,key,i,max(steps)),steps) for i in range(streams)] for key in s.CASES}


def sealed():
    from .freeze import build
    raw = (HERE/"lock.json").read_bytes()
    check(json.loads(raw)==build())
    inputs = (HERE/"seed.txt").read_bytes()
    seed = parse(inputs)
    return dict(lock=sha256(raw).hexdigest(),seed=sha256(inputs).hexdigest(),
                trials=run(seed,STEPS,STREAMS),consistent=True)


if __name__=="__main__":
    print(json.dumps(sealed(),sort_keys=True,indent=2,allow_nan=False))
