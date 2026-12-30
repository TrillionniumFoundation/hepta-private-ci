"""Check local oracle-free scoring, one-step limits and past failure replays."""
from collections import Counter
from pathlib import Path
import random
import sys
import tempfile

from bindings import Binding, coordinated, world
from kernel import certify
from solver import collect,fit,lift


def examples(w):
    def state(atoms):
        return frozenset((atom,str(j)) for j,row in enumerate(atoms) for atom in row)
    keys = [('op',('0',)),('op',('1',))]
    before = state(['px','pyz'])
    sparse = Binding(w,1,0,'min')
    drop = Binding(w,1,0,'drop')
    drop.choose(state(['px']),keys[:1],0)
    assert sparse.choose(before,keys,0)==0 and drop.choose(before,keys,0)==1
    rng = random.Random(183)
    for _ in range(128):
        chooser = Binding(w,1,0,'drop')
        n = rng.randrange(2,7)
        choices = [('op',(str(j),)) for j in range(n)]
        true = frozenset({('p',0)})
        for i in range(6):
            s = state(['p'+''.join(x for x in 'xyz' if rng.randrange(2)) for _ in range(n)])
            projected = [lift(s,args) for a,args in choices]
            prior = chooser.seen.get('op',frozenset().union(*projected))
            oracle = min(len((x & prior)-true) for x in projected)
            selected = chooser.choose(s,choices,rng.randrange(n))
            assert len(chooser.seen['op']-true)==oracle
            assert chooser.seen['op']==prior & projected[selected]


def old_failures(w,fn):
    for r in (652,676,704,716,800):
        for rule in ('random','min','drop'):
            seq = list(coordinated(w,r,'optimal',rule,fn))[:16]
            m = fit(collect(seq))
            diff = {k:v.pre-w.env[k].pre for k,v in m.items() if v!=w.env[k]}
            assert diff==({'stack':{('ontable',1)}} if rule=='random' else {})


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    w = world(sys.argv[1],'blocks',False)
    examples(w)
    with tempfile.TemporaryDirectory() as tmp:
        fn,details = certify(sys.argv[2],Path(tmp))
        old_failures(w,fn)
        alt = world(sys.argv[1],'miconic',True)
        missing = Counter()
        for rep in range(833,1089):
            seq = list(coordinated(alt,rep,'optimal','min',fn))
            model = fit(collect(seq[:16]))
            missing[tuple(sorted(set(alt.env)-set(model)))] += 1
        assert missing=={():219,('depart',):37}
    print('ok')
