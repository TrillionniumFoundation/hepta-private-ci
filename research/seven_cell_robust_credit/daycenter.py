"""Conditional error at a weekly lag using a pinned native HIA scorer."""
from bisect import bisect_left
from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import accumulate, product
import json
from pathlib import Path
import sys

from artifact_set import sealed_load
from fremont_daily import check, fingerprint, wire

HERE = Path(__file__).resolve().parent
Q = 4096
MAX = 10**6
BAD = 2**64-1
SLOPES = {"gap":0, "eighth":512, "quarter":1024, "half":2048, "full":4096, "auto":4097}


def scalar(m, d, x, t, mode):
    if not (1 <= m <= 256 and d <= m*MAX and x <= m*MAX and d <= t <= m*m*MAX and mode <= Q+1):
        return BAD
    if mode == Q+1:
        mode = min((Q*d*m)//t, Q) if t else 0
    estimate = Fraction(Q*d, m) + mode*(Fraction(x, m) - Fraction(t, m*m))
    return mode*2**32 + min(Q*MAX,max(0,int(estimate)))


class Kernel:
    def __init__(self, native):
        raw = (HERE/"daycenter.json").read_bytes()
        check(sha256(raw).hexdigest() == "eedc2ba1b8588a4780dd203a2661d380925bcd27a77d9933c4fd124a52996a3a")
        check(raw == (native/"manifest.json").read_bytes())
        item = json.loads(raw)["artifacts"]["daycenter"]
        check(sha256((HERE/item["source"]).read_bytes()).hexdigest() == item["source_sha256"])
        self.keep = []
        self.op = sealed_load(native/"daycenter.so",item,self.keep,{"daycenter":5})["daycenter"]
        self.calls = 0

    def __call__(self,m,d,x,t,w):
        check(1 <= m <= 256 and 0 <= d <= m*MAX and 0 <= x <= m*MAX)
        check(d <= t <= m*m*MAX and 0 <= w <= Q+1)
        a = self.op(m,d,x,t,w)
        check(a != BAD and a >> 32 <= Q and a % 2**32 <= Q*MAX)
        self.calls += 1
        return a


def distance(row,x):
    m, _, _, ordered, prefix = row
    cut = bisect_left(ordered,x)
    return prefix[-1] - 2*prefix[cut] + (2*cut-m)*x


def train(data):
    bins = defaultdict(list)
    for _, xs, ys in data:
        for (_, j, x), y in zip(xs,ys,strict=True):
            bins[j].append((x,y))
    check(set(bins) == set(range(48)))
    model = []
    for j in range(48):
        vals = bins[j]
        m = len(vals)
        d = sum(abs(x-y) for x,y in vals)
        ordered = sorted(y for _,y in vals)
        rec = [m,d,None,ordered,list(accumulate(ordered,initial=0))]
        rec[2] = sum(distance(rec,x) for x,_ in vals)
        check(1 <= m <= 256 and d <= rec[2] <= m*m*MAX)
        model.append(rec)
    return model


def features(batch, model):
    view = []
    for day, visible, ys in batch:
        sample = []
        for h, j, x in visible:
            row = model[j]
            m,d,t = row[:3]
            sample.append((h,j,x,m,d,distance(row,x),t))
        view.append((day,sample,ys))
    return view


def measured(view,weights,kernel,exact=False):
    loss = hits = n = fees = 0
    actions = []
    for day, xs, ys in view:
        rank = []
        for h,j,x,m,d,z,t in xs:
            val = kernel(m,d,z,t,weights[j])
            if exact:
                check(val == scalar(m,d,z,t,weights[j]))
            rank.append((-(val % 2**32), h))
        chosen = sorted(h for _,h in sorted(rank)[:len(rank)//4])
        actions.append((day,chosen))
        for (h,j,x,*_),y in zip(xs,ys,strict=True):
            truth = abs(x-y)
            loss += 20 if h in chosen else truth
            hits += int((h in chosen) == (truth>20))
            n += 1
        fees += 20*len(chosen)
    return dict(loss=loss,hits=hits,labels=n,fees=fees,actions=fingerprint(actions))


def slope_table(model,kernel):
    rows = {}
    for name, mode in SLOPES.items():
        rows[name] = [kernel(m,d,0,t,mode)>>32 for m,d,t,*_ in model]
    return rows


def validate(native):
    k = Kernel(native)
    good = rejected = clipped_low = clipped_high = 0
    for m in [0,1,2,17,127,256,257,BAD]:
        top = min(m,257)*MAX
        cap = min(m,257)*top
        for d,z,t,w in product([0,1,top,top+1,BAD],[0,1,top,top+1,BAD],
                                [0,1,top,cap,cap+1,BAD],[0,1,1024,4095,4096,4097,4098,BAD]):
            got = k.op(m,d,z,t,w)
            check(got == scalar(m,d,z,t,w))
            if got == BAD:
                rejected += 1
            else:
                good += 1
                mix = got>>32
                nom = Q*d*m + mix*(m*z-t)
                clipped_low += int(nom<0)
                clipped_high += int(nom>Q*MAX*m*m)
    check(min(good,rejected,clipped_low,clipped_high)>0)
    # Exact random replacement model on a 2-point empirical distribution.
    # 6 copies of each value stay and 2 switch. Marginal frequencies are unchanged.
    pairs = [(x,x) for x in (4,24) for _ in range(6)] + [(4,24),(24,4)]*2
    m = len(pairs)
    t = sum(abs(x-y) for x,_ in pairs for _,y in pairs)
    d = sum(abs(x-y) for x,y in pairs)
    seen = k(m,d,sum(abs(4-y) for _,y in pairs),t,Q+1)
    check(seen == (2048<<32)+Q*5)
    return dict(valid=good, invalid=rejected, low=clipped_low, high=clipped_high,
                example=seen, boundary_calls=good+rejected)


if __name__ == "__main__":
    sys.stdout.buffer.write(wire(validate(Path(sys.argv[1]))))
