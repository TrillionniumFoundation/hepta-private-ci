"""Cross-check the conditional terminal kernel against two independent references."""
from fractions import Fraction as F
import json
import math
from pathlib import Path
import random
import struct
import sys
import tempfile

from native_head import check
from terminal_hia import build, PIN
from terminal_reference import bits, machine, nearest, real, utility, value

SEED = 2026122603
EPS = F(1,2**45)


def close(x):
    return x, math.nextafter(x, -math.inf), math.nextafter(x, math.inf)


def cases():
    low = math.ulp(0.0)
    ps = [0.0,-0.0,low,*close(.5),*close(.6),*close(1.)]
    cs = [0.,-0.,low,2*low,.25,.75,*close(1.),*close(2.)]
    ts = [0.,-0.,low,-low,*close(-1.),*close(1.),*close(2.),*close(3.)]
    seen = set()
    for c in cs:
        if c > 2:
            continue
        for t in ts+[v for offset in (-1,0,1) for v in close(c+offset)]:
            if not -1 <= t <= 3:
                continue
            w,m,l = (utility(F(k),F(c),F(t)) for k in (1,0,-1))
            q = (m-l)/(w-l)
            for p in ps+list(close(float(q)))+list(close(float(1-q))):
                if 0 <= p <= 1:
                    row = tuple(map(bits,(p,c,t)))
                    if row not in seen:
                        seen.add(row)
                        yield row,"boundary"
    rng = random.Random(SEED)
    for _ in range(4096):
        yield tuple(map(bits,(rng.random(),2*rng.random(),4*rng.random()-1))),"random"
    for _ in range(512):
        c,t = rng.random()*2,4*rng.random()-1
        w,m,l = (utility(F(k),F(c),F(t)) for k in (1,0,-1))
        q = (m-l)/(w-l)
        for p in (*close(float(q)),*close(float(1-q))):
            if 0 <= p <= 1:
                yield tuple(map(bits,(p,c,t))),"near_indifference"


def rejections(kernel):
    frame = struct.pack("<3d",.6,1.,1.)
    rejected = [(frame[:-1],48,1),(frame+b"a",48,1),(b"",0,1),
                (frame,47,1),(frame,49,1)]
    for i,(lo,hi) in enumerate([(0,1),(0,2),(-1,3)]):
        for bad in [math.nextafter(lo,-math.inf), math.nextafter(hi,math.inf),
                    math.nan,-math.nan,math.inf,-math.inf]:
            v = [.6,1.,1.]
            v[i] = bad
            rejected.append((struct.pack("<3d", *v),48,2))
    for raw,n,code in rejected:
        rc,b = kernel.call(raw,n)
        check(rc==code and b==b"\xa5"*n,"unexpected mutation or acceptance")
    return len(rejected)


def example():
    p = F(3,5)
    # Each action consumes one call. The loss thresholds also include -t/4.
    def support(t, dist):
        return sum(mass*utility(r,F(),t) for mass,r in dist)-t/4-F(1,100)
    rows = []
    for t in (F(0), F(1)):
        rows.append([support(t,[(1,F(0))]),support(t,[(p,F(1)),(1-p,F(-1))])])
    check(rows == [[F(-1,100),F(-181,100)],[F(-26,100),F(-6,100)]],"counterexample")
    # Since the two losses are 0 or +/-1, optima are at these support knots.
    return dict(support_stop_call_at_0_and_1=[[str(v) for v in row] for row in rows],
                exact_stop_minus_call=str(max(r[0] for r in rows)-max(r[1] for r in rows)),
                call_support_gap_at_0=str(rows[1][1]-rows[0][1]),
                call_minus_stop_at_1=str(rows[1][1]-rows[1][0]),
                support_improvement_at_0=str(rows[0][0]-rows[0][1]))


def evaluate(hia, cc, prims):
    with tempfile.TemporaryDirectory() as d:
        k,info = build(hia,cc,prims,Path(d))
        result = dict(native=info, arithmetic=PIN, seed=SEED,
                      rejections=rejections(k), exact_example=example())
        worst = [F(0)]*5
        groups = {}
        first = None
        max_gap = F(0)
        for words,group in cases():
            row = groups.setdefault(group,dict(n=0,wrong_action=0,certified=0,exact_ties=0))
            row["n"] += 1
            code,raw = k.call(struct.pack("<3Q",*words),48)
            check(code==0,"valid frame")
            actual = struct.unpack("<6Q",raw)
            check(actual == machine(*words),f"rounding {words} {actual}")
            ev,best,gap = real(*map(value,words))
            row["certified"] += int(gap>2*EPS)
            row["exact_ties"] += int(gap==0)
            for j,score in enumerate(ev):
                err = abs(score-value(actual[j]))
                check(err<=EPS,"excessive score error")
                worst[j] = max(err,worst[j])
            if best!=actual[-1]:
                row["wrong_action"] += 1
                check(gap<=2*EPS,"certified action")
                max_gap = max(max_gap,gap)
                if first is None:
                    first = dict(input_bits=[hex(w) for w in words],binary_action=actual[-1],
                                 exact_action=best,exact_gap=str(gap),
                                 binary_scores=[hex(w) for w in actual[2:5]])
        result.update(groups=groups, maximum_absolute_errors=list(map(float,worst)),
                      first_action_difference=first, max_disagreement_gap=float(max_gap),
                      bit_mismatches=0, violations=0)
        return result


if __name__=="__main__":
    print(json.dumps(evaluate(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
