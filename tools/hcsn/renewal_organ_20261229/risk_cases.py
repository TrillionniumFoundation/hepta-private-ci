"""Independent synthetic worlds and bit flips. Neither target nor score enters Policy."""
from pathlib import Path
from hashlib import sha256
from random import Random
import sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import risk_model as r
import track as t

SCENES=('steady','coupled','hidden','blocks')
SEED=87888617
REPS=8
OUTSIDE=19


def perm(rng):
    x=list(t.ID)
    rng.shuffle(x)
    return tuple(x)


def move(rng,kind=None):
    k=kind or rng.choice(('one','two','three'))
    x=list(t.ID)
    a,b,c,d=rng.sample(range(8 if k=='hidden' else 16),4)
    x[a],x[b]=x[b],x[a]
    if k=='two':x[c],x[d]=x[d],x[c]
    if k=='three':x[b],x[c]=x[c],x[b]
    return tuple(x)


def stream(scene,rep,pct):
    ident=SEED+10000*SCENES.index(scene)+rep
    world=Random(ident)
    init=(perm(world),perm(world))
    old=init
    for step in range(r.STEPS):
        if scene=='steady':ca=cb=t.ID
        elif scene=='coupled':ca=cb=move(world)
        elif scene=='hidden':ca,cb=t.ID,move(world,'hidden')
        elif scene=='blocks':
            ca=cb=move(world)
            if step//16%2:
                while cb==ca:cb=move(world)
        else:raise ValueError(scene)
        child=(t.compose(old[0],ca),t.compose(r.inv(cb),old[1]))
        rng=Random(1000000*ident+step*1000+pct)
        noise=tuple(rng.randrange(100)<pct for _ in range(r.BUDGET))
        yield step,old,child,noise
        old=child


def run(parent,child,noise,arm):
    s=r.Policy(parent,arm)
    while s.next_query() is not None:
        e,i,j=s.next_query()
        s.observe((child[e][i]==j)^noise[s.calls])
    return s


def protocol():
    names=['track.py','track_fast.py','hia_q38.py','hia_q38.hepta','risk_cases.py','risk_model.py','risk_score.py','risk_bounds.py']
    return dict(frozen={x:sha256((ROOT/x).read_bytes()).hexdigest() for x in names},
        iid_percent=3,per_generation_error='1/12800',horizon_error='1/100',
        min_complete_coverage='99/100',per_generation_budget=r.BUDGET,
        proposal_budget=r.SPEC,repetitions=r.MAJ,ordinary=r.HIGH,cycle=r.LOW,
        streams_per_scene=REPS,steps=r.STEPS,seed=SEED,scenes=SCENES,
        outside_percent=OUTSIDE,outside_reps=2,policies=r.POLICIES,legacy_controls=r.ARMS[4:],
        unit='one binary question to one map',main='all opportunities using previous true maps',
        closed='start with correct weights, stop at first rejection, score uninterrupted exact blocks',
        hia='cycle rep 0 of each nominal stream, 32 routes per completed step',
        access='full except legacy_mask',service_actions=0)


if __name__=='__main__':print(json.dumps(protocol(),sort_keys=True,indent=1))
