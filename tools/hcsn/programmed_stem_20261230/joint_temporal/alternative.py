"""Post hoc strongest gate control and explicit failures outside the two-ticket contract."""
import json
from hashlib import sha256
from itertools import product
from pathlib import Path
import sys
import numpy as np

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from verify import cases,PINS
from controls import oracle
from model import Reader,build,edit_duration

if not __debug__:
    raise RuntimeError('tests require assertions')


def reject(fn,*args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError('accepted invalid request')


def rewired(bits):
    # Memory-only alternate. Reuse the same payload once decoded, then change two thresholds.
    state = Reader(bits,arm='no_bridge')
    state.gate[0] = [0,0,0,0,2,-2,2,-2,2,-5]
    state.gate[1] = [0,0,0,0,-2,2,2,-2,2,-5]
    return state


def run(work):
    raw = (work/'binding/events.u8').read_bytes()
    assert sha256(raw).hexdigest()==PINS['binding/events.u8']
    bits = np.frombuffer(raw,'u1')
    assert np.array_equal(bits,build())
    repaired = rewired(bits)
    main = Reader(bits)
    changes = dict(control=int(np.sum(repaired.control!=main.control)),
                   gate=int(np.sum(repaired.gate!=main.gate)))
    groups,events = 0,0
    for _,sequence in cases():
        repaired.reset()
        main.reset()
        for x,expected in zip(sequence,oracle(sequence),strict=True):
            assert repaired.step(*x)==main.step(*x)==expected
            assert not repaired.b[:,:4].any()
            assert np.array_equal(main.scores,repaired.scores)
            events += 1
        groups += 1
    quartet = []
    for write,ack in product(range(2),repeat=2):
        seq = [(0,write,2,0),(0,ack,3,0),(0,0,0,0)]
        main.reset()
        pred = [main.step(*x) for x in seq][-1]
        assert pred == (1 if ack==write else 3)
        quartet.append([write,ack,pred,int(main.scores[1]-main.scores[3])])

    # The same replay can either be an intentional duplicate or a request to reuse a dead id.
    history = [(0,0,1,0),(0,0,3,0),(0,0,4,0),(0,0,2,0),(0,0,3,0)]
    main.reset()
    trajectory = [main.step(*x) for x in history]
    assert trajectory[-1]==2
    main.reset()
    reused = [main.step(*x) for x in history[-2:]][-1]
    assert reused==1
    main.reset()
    invalid = [(-1,0,0,0),(32,0,0,0),(True,0,0,0),(0,2,0,0),(0,0,-1,0),
               (0,0,5,0),(0,0,0,-1),(0,0,0,1000001),(0,0,0,1.0)]
    a,b = main.a.copy(),main.b.copy()
    for x in invalid:
        reject(main.step,*x)
        assert np.array_equal(main.a,a) and np.array_equal(main.b,b)
    bad = bits.copy()
    bad[168] ^= 1
    for x in (bad,bits[:-1],bits.reshape(-1,2),bits.astype('i1')):
        reject(Reader,x)
    # A structurally valid duration edit still requires the external identity check.
    variant = edit_duration(bits,0,1)
    assert Reader(variant).identity != main.identity
    return dict(events=events,episodes=groups,changed_values=changes,different_scores=0,
                quartet=quartet,invalid_events=len(invalid),invalid_images=4,
                reuse_without_reset=trajectory,reuse_with_reset=reused,
                changed_duration_passes_structure=True,physical_alternative=False)


if __name__ == '__main__':
    print(json.dumps(run(Path(sys.argv[1])),indent=1,sort_keys=True))
