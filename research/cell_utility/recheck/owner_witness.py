"""Run the separate readout verifier on authorized offline fixtures. Never transmit rows."""
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns
import json
import sys
from owner_integer import State,combine,need
from owner_increment import data


def load(path):
    source = path.read_bytes()
    key = sha256(source).hexdigest()
    need(key=="dc8be6eaa867de22fe6e152185aab4e0469eeec37f3ff5396c79bd7dc5008e2f")
    space = {}
    exec(compile(source,"minimum_readout.py","exec"),space)
    return key,space["verify"]


def evidence(state):
    y = tuple(r.y for r in state.rows)
    c = tuple(combine(v,state.q) for v in zip(*y,strict=True))
    return (tuple(r.x for r in state.rows),y,40,c,state.det,state.wire())


def reject(fn,args):
    try:
        fn(*args)
    except ValueError:
        return 1
    raise ValueError("accepted mismatch")


def process(case,verify):
    rows = data(case)
    other = data(case[:-1]+str(1-int(case[-1])))
    s = State.clean(rows)
    w = s.wire()
    held = [s.remove(i) for i in range(8)]
    states = [s]+held+[held[i].remove(j-1) for i in range(8) for j in range(i+1,8)]
    count = 0
    H = sha256()
    clocks = []
    rejected = 0
    words = 0
    for i,st in enumerate(states):
        args = evidence(st)
        t = perf_counter_ns()
        ok = verify(*args)
        clocks.append(perf_counter_ns()-t)
        need(ok is True)
        count += 1
        wire = args[-1]
        H.update(wire)
        words += len(wire)//4
        b = bytearray(wire)
        b[(237*i+5)%len(b)] ^= 1
        rejected += reject(verify,args[:-1]+(bytes(b),))
        if i:
            rejected += reject(verify,args[:-1]+(w,))
    # A changed training row with the old model and certificate, as well as stale bytes alone.
    changed = evidence(s.correct(0,other[0]))
    rejected += reject(verify,changed[:2]+evidence(s)[2:])
    rejected += reject(verify,changed[:-1]+(w,))
    need(count==37 and rejected==75)
    return dict(accepted=count,rejected=rejected,words=words,identity=H.hexdigest()),clocks


if __name__=="__main__":
    key,fn = load(Path(sys.argv[1]))
    rows = {}
    times = {}
    for case in ("semantic0","semantic1","skill0","skill1"):
        rows[case],times[case] = process(case,fn)
    print(json.dumps(dict(rows=rows,verifier=key,approval=False),sort_keys=True,indent=2))
    print(json.dumps(times,sort_keys=True,indent=2),file=sys.stderr)
