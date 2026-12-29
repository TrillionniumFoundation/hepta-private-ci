"""What the published input can certify, and an independent ordered-outcome example."""
import json
import math
import struct
from dataclasses import dataclass, replace
from hashlib import sha256
from itertools import product
from native import CAP, Q
from cases import counts, exact_gain_sign, limits, retry_results

PANEL = 'research/hcsn_brier_guard_20261228/reserve/panel.json'
PINS = {
    PANEL:'d211952f8e68b2fb744a0fd5c3026d2499e647bfc9ea3ce582102a81bd413771',
    'tools/hcsn/device_readout_20261228/device.py':'938ecc51a606fe135747295d00eb47f898f33f9e1107bd7595740111d6729a81',
    'tools/hcsn/device_readout_20261228/package.py':'d97bb1855549c4ed56cad222ec582d722d073347d6e1b5ba7b0fa5934f026fbd',
    'tools/hcsn/standalone_20261228/hcsn.py':'796132ef38a80d634d50743b3d11c065025ecd4fb1a9247b48b599885147098c',
    'tools/hcsn/rust_consume_20261228/exercise.py':'a833bbdabbc9bd454d977e9f5a9d5b879ce549b4cbb94956851bd586bf35ab49',
}


def first_sequence(t,y):
    obs = [2*y-1,t%3-1,2*(t%2)-1,int(t%5==0)]
    fees = [((3*t+7*i)%17)/16 for i in range(4)]
    permits = [int(t%7!=0 and (t+i)%3!=0) for i in range(4)]
    raw = obs+list(map(abs,obs))+fees+permits
    # Exact multiples of 1/16, their squares and complements are dyadic. Only
    # sqrt and the subsequent ties-to-even cast to Q24 require rounding here.
    f32 = lambda x: struct.unpack('<f',struct.pack('<f',x))[0]
    return tuple(round(Q*z) for z in raw+[f32(math.sqrt(1-z*z)) for z in raw])


def origin(base,by_size):
    for name,pin in PINS.items():
        p = base/name
        assert p.resolve()==p and p.stat().st_size < (1<<20)
        b = p.read_bytes()
        assert sha256(b).hexdigest()==pin
        if name==PANEL:
            y = json.loads(b)[0]['y'][:16]
    assert len(y)==16 and all(type(x) is int and x in (0,1) for x in y)
    events = [first_sequence(t,c) for t,c in enumerate(y)]
    source = sha256(b''.join(struct.pack('<32q',*r) for r in events)).hexdigest()
    assert {w['inputs_sha256'] for w in by_size.values()}=={source}
    for t,row in enumerate(events):
        other = first_sequence(t,1-y[t])
        assert row[1:]==other[1:] and row[0]==-other[0] and abs(row[0])==Q
        assert (row[0]+Q)//(2*Q)==y[t]
    return dict(events=len(events),words=len(events)*32,input_sha256=source,
                columns_affected_by_event_bit=[0],time_only_columns=31,
                contemporaneous_values_readable=len(events),observed_ordered_outcomes=0)


def ordered_ref(row):
    d,s,f,u,a,b,budget,reserve,allow,*flags = row
    if not (1<=d<=Q and min(s,f,u)>=0 and s+f+u==d and
            0<=a<=16 and 0<=b<=16 and 0<=reserve<=budget<=CAP and
            all(x in (0,1) for x in [allow]+flags)):
        return (-4,0,0,0)
    lo,hi = limits(b)
    low = Q*s-hi*d
    high = Q*(s+u)-lo*d
    if not allow or a+b+reserve>budget:
        code = -2
    else:
        code = 1 if low>0 else 0 if high<=0 else -1
    return code,int(code==1 and all(flags)),low,high


def ordered_results(model,rows):
    results = []
    for start in range(0,len(rows),4096):
        batch = rows[start:start+4096]
        y = model.ordered(batch)
        assert y==list(map(ordered_ref,batch))
        for x,(code,offer,lower,upper) in zip(batch,y,strict=True):
            d,s,f,u,_,fee = x[:6]
            if code==1:
                assert exact_gain_sign(s,d,fee)>0
            if code==0:
                assert exact_gain_sign(s+u,d,fee)<=0
        results.extend(y)
    return results


def validate_ordered(model):
    tail = (17,1,1,1,1,1,1)
    grid = [(d,s,f,d-s-f,0,t)+tail for d in range(1,17)
            for s in range(d+1) for f in range(d-s+1) for t in range(17)]
    result = ordered_results(model,grid)
    # Compare direct counts to an equivalent full joint, padding the A success row
    # only in this equivalence test. D,S,F,U need no probabilities at runtime.
    joint = [(Q-d,s+u,0,u)+rest for d,s,f,u,*other in grid for rest in [tuple(other)]]
    assert result==retry_results(model,joint)
    bad = [(0,0,0,0),(2,1,0,0),(2,1,1,1),(2,-1,2,1),(Q+1,Q,1,0)]
    invalid = [x+(0,8)+tail for x in bad]
    pos = (8,7,1,0,0,8)+tail
    for i,limit in enumerate([Q]*4+[16]*2+[CAP]*2+[1]*5):
        invalid += [pos[:i]+(k,)+pos[i+1:] for k in [-1,limit+1,-(1<<63),(1<<63)-1]]
    assert all(x==(-4,0,0,0) for x in ordered_results(model,invalid))
    flags = [(8,7,1,0,0,8,17,1)+f for f in product([0,1],repeat=5)]
    controls = ordered_results(model,flags)
    assert sum(z[1] for z in controls)==1
    large = [(Q,Q,0,0,0,0)+tail,(Q,0,Q,0,0,16)+tail,(Q,0,0,Q,0,8)+tail]
    out = ordered_results(model,large)
    assert out[0][2]==Q*Q and out[1][3]==-Q*Q and out[2][0]==-1
    return dict(valid=len(grid),results=counts(result),equivalence_to_joint=len(joint),
                invalid=len(invalid),flag_combinations=len(controls),upper_bound_edges=len(large))


@dataclass(frozen=True)
class Observation:
    # Local finite example only. A row is a unit in the roster of A failures.
    pair: tuple
    generation: int
    policy: str
    observed_by: int
    rows: tuple


def bind_example(obs):
    """Illustrate source checks before calling HIA. Does not authenticate an owner."""
    if (type(obs) is not Observation or type(obs.pair) is not tuple or
        any(type(x) is not int for x in obs.pair) or obs.pair!=(1,2)
        or type(obs.generation) is not int or obs.generation!=1
        or obs.policy!='B-after-A-failure' or type(obs.observed_by) is not int
        or not 8<=obs.observed_by<16 or type(obs.rows) is not tuple or len(obs.rows)!=8):
        raise ValueError('wrong context')
    for i,line in enumerate(obs.rows):
        if (type(line) is not tuple or len(line)!=2 or type(line[0]) is not int or line[0]!=i or
                type(line[1]) is not int or line[1] not in (-1,0,1)):
            raise ValueError('roster')
    y = [k for _,k in obs.rows]
    return (len(y),y.count(1),y.count(0),y.count(-1),0,8,16,1,1,1,1,1,1)


def ordered_worlds(model):
    # The same sixteen potential outcomes when A and B are tried separately.
    standalone = [(i>=8,i%2==0) for i in range(16)]
    assert {p:standalone.count(p) for p in set(standalone)}==dict.fromkeys(product((0,1),repeat=2),4)
    x = (Q//2,Q//2,Q//4,Q//4,0,8,16,1,1,1,1,1,0)
    static = retry_results(model,[x])[0]
    assert static[:2]==(0,0)
    # Only the first two members of the A-failure cohort have observed B outcomes.
    # The six unknown outcomes can all fail or all succeed when B follows A.
    partial = Observation((1,2),1,'B-after-A-failure',12,
                          tuple(enumerate((1,0)+(-1,)*6)))
    worlds = [replace(partial,rows=tuple(enumerate((1,0)+(b,)*6))) for b in (0,1)]
    x = [bind_example(w) for w in [partial]+worlds]
    out = ordered_results(model,x)
    assert [z[:2] for z in out]==[(-1,0),(0,0),(1,1)]
    negative = [None,replace(partial,pair=(2,1)),replace(partial,generation=2),
                replace(partial,generation=True),replace(partial,policy='B-alone'),
                replace(partial,observed_by=7),replace(partial,observed_by=16),
                replace(partial,rows=partial.rows[:-1]),
                replace(partial,rows=partial.rows[:7]+((0,1),)),
                replace(partial,rows=partial.rows[:7]+((7,2),))]
    for case in negative:
        try:
            bind_example(case)
        except ValueError:
            continue
        raise AssertionError('unsupported source')
    return dict(standalone_joint_counts=[4]*4,standalone_assumption_code=static[0],
                ordered_failure_roster=8,ordered_observed=[1,1],ordered_unknown=6,
                completion_successes=[1,7],partial_then_complete_codes=[y[0] for y in out],
                synthetic_offers=[y[1] for y in out],bad_sources_rejected=len(negative))
