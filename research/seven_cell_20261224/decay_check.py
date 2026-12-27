"""Frozen UCI 374 replay, finite error bound and comparisons chosen after scoring."""
from decimal import Decimal,localcontext
from fractions import Fraction as F
from math import factorial
from pathlib import Path
import subprocess
import sys
import tempfile

from room_data import check,digest,encode
from site_data import HERE,read
from decay_native import LIMIT,M,U,V,Native,pack,unpack


def bound():
    # In normalized real units except the last expression in Q22 ticks.
    base = F(1,16**9*factorial(9))+F(16,15*M)
    power = 128*base+F(127,2*M)
    weight = power+F(1,2*V)+F(8,U**2)
    return 9*U*weight


def oracle(row,state):
    low = min(state)
    with localcontext() as c:
        c.prec = 80
        w = []
        for v in state:
            t = (v-low)/(2*U**2)
            w.append((-Decimal(t.numerator)/Decimal(t.denominator)).exp())
        return sum(a*x for a,x in zip(w,row,strict=True))/sum(w)


def phase(libs,folder,start,end):
    h = Native(libs)
    rows = read(HERE/"energy_streams.json")["p"]
    log = read(HERE/"energy_log.json")
    state = unpack((folder/f"{start}.bin").read_bytes())
    initial = digest(pack(state))
    predictions = []
    for i in range(start,end):
        pred = h.predict(state,rows[i])
        predictions.append(pred)
        state = h.update(state,rows[i],log["events"][i])
    with (folder/f"{end}.bin").open("xb") as f:
        f.write(pack(state))
    return dict(start=initial,end=digest(pack(state)),predictions=predictions,**h.audit())


def run(libs):
    streams = read(HERE/"energy_streams.json")
    log = read(HERE/"energy_log.json")
    rows,outcomes = streams["p"],log["events"]
    parts = []
    predictions = []
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        (folder/"0.bin").write_bytes(pack([0]*9))
        for start in (0,196):
            raw = subprocess.check_output([sys.executable,"-B",__file__,libs,folder,
                                          str(start),str(start+196)])
            import json
            entry = json.loads(raw)
            predictions += entry.pop("predictions")
            parts.append(entry)
    check(parts[0]["end"]==parts[1]["start"],"cold transfer")
    check(predictions==[p[-1] for p in log["mixed"]],"Q22 identity")
    state = [F(0)]*9
    reduced = [0]*9
    tracked = [i for i in range(9) if i!=1]
    check(all(row[0]==row[1] for row in rows),"duplicate")
    h = F(0)
    m = F(0)
    counts = [0]*9
    total = 0
    margin = F(1)
    maximum = F(0)
    scores = {}
    def add(name,p,y):
        z = p*U+F(1,2)
        v = z.numerator//z.denominator
        scores.setdefault(name,[]).append((v-U*y)**2)
    for i,(row,y,value) in enumerate(zip(rows,outcomes,predictions,strict=True)):
        ref = F(oracle(row,state))
        margin = min(margin,F(1,2)-abs(ref-value))
        # All alternatives see realized bits from strictly earlier windows only.
        add("discounted",F(value,U),y)
        add("exp_unique",F(oracle([row[k] for k in tracked],[state[k] for k in tracked]))/U,y)
        add("equal_unique",F(sum(row[k] for k in tracked),U*len(tracked)),y)
        add("recent_one",(h+1)/(m+2),y)
        add("recent_half",(h+F(1,2))/(m+1),y)
        add("expanding_one",F(total+1,i+2),y)
        add("train_plus_online",F(144+total+1,512+i+2),y)
        j = min(range(9),key=counts.__getitem__)
        add("leader",F(row[j],U),y)
        j = min(range(9),key=state.__getitem__)
        add("recent_leader",F(row[j],U),y)
        h,m,total = h*F(15,16)+y,m*F(15,16)+1,total+y
        for j,p in enumerate(row):
            loss = (p-U*y)**2
            counts[j] += loss
            state[j] = state[j]*F(15,16)+loss
            reduced[j] = (15*reduced[j]+8)//16+loss
            maximum = max(maximum,abs(reduced[j]-state[j]))
        if i in (195,391):
            check(digest(pack(reduced))==parts[i//196]["end"],"independent endpoint")
    check(maximum<=8 and margin>bound(),"error")
    check(sum(scores["discounted"])==read(HERE/"energy_score.json")["q44"]["discounted"],
          "original score")
    return dict(parts=parts,n=len(rows),predictions=digest(encode(predictions)),
                state_bytes=len(pack(reduced)),error_bound_ticks=str(bound()),
                error_bound_float=float(bound()),minimum_margin_estimate=float(margin),
                max_state_error_q44=float(maximum),compared_after_scoring=True,
                mean={k:sum(x)/(len(x)*U**2) for k,x in scores.items()},
                blocks={k:[sum(x[j:j+49]) for j in range(0,len(x),49)] for k,x in scores.items()})


if __name__=="__main__":
    if len(sys.argv)==2:
        result = run(sys.argv[1])
    else:
        result = phase(sys.argv[1],Path(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]))
    sys.stdout.buffer.write(encode(result))
