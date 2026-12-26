"""After every action is immutable, rebuild all decisions using unpacked trees and a scalar ledger."""
from fractions import Fraction
import json
from pathlib import Path
import sys
import numpy as np
from sense_prepare import HERE,check,digest,pin
from station_data import START
from station_fit import ARMS
from station_replay import evaluation
from traffic_policy import PLAN,WIRE
from traffic_stream import sources
from year_clock import outcome,quant,snapshots

EXTRA = ("parent","leader","mixture","leader_budget","pool","direction")
NAMES = ARMS+("wide",)+EXTRA


def observations(x):
    # Compute counterfactual gains for independent scoring, only index already mature ones at a decision.
    n = len(x)
    s = max(1,sorted(abs(x[i]-x[i-1]) for i in range(1,168))[83])
    g = [0]+[outcome(x[i-1],x[i],x[i+1],s)[2] for i in range(1,n-1)]
    d = [0]+[quant(x[i]-x[i-1],s)*(1 if x[i]>=x[i-1] else -1) for i in range(1,n)]
    data = np.zeros((n-1-START,39),dtype="<i2")
    for t,items in snapshots(x[:-2],s):
        if t<START:
            continue
        past = [t-lag for lag in (24,48,72,168)]
        data[t-START] = [0,t,0,0]+items+[g[i]+1088 for i in past]+[128+d[i] for i in past]
    return data,g[START:]


def specialists(data,train):
    # The independent station evaluator flattens in groups of seven. Pad only the final unused group.
    pad = (-len(data))%7
    block = np.pad(data,((0,pad),(0,0)))
    return evaluation(block.reshape(-1,7,39),train).reshape(-1,9)[:len(data)].astype(np.int64)


def score(x,item,trial,train):
    data,gain = observations(x)
    n = len(x)
    cut = n*2//5
    r = cut-START
    evidence = item["trial"]
    check(evidence["n"]==n and evidence["cut"]==cut and pin(data.tobytes())==evidence["states"],"time")
    votes = specialists(data,train)
    initial = (votes[:r-1,:8].T@np.array(gain[:r-1])).tolist()
    parent = initial.index(max(initial))
    check(evidence["init"]==initial and evidence["parent"]==ARMS[parent],"parent")
    raw = trial.read_bytes()
    actual = list(WIRE.iter_unpack(raw))
    check(pin(raw)==evidence["issued"] and len(actual)==len(gain),"records")
    predictions = votes.tolist()
    for i,(v,wire) in enumerate(zip(predictions,actual,strict=True)):
        check(wire[0]==sum(z<<j for j,z in enumerate(v[:8])) and
              (i>=r or not any(wire[1:])),"vote sign")
    predictions,gain,actual = predictions[r:],gain[r:],actual[r:]
    draws = (np.random.PCG64(241225).random_raw(len(gain))&4095).tolist()
    arms = [0]*8
    regrets = [[0]*8 for _ in range(2)]
    total = [[0,0] for _ in range(8)]
    side = [[[0,0],[0,0]] for _ in range(8)]
    signed = []
    choices = []
    low = [0]*4
    blocked = [0]*4
    earned = [0]*4
    for i,(v,g,coin,record) in enumerate(zip(predictions,gain,draws,actual,strict=True)):
        lane = regrets[i%2]
        if i>=2:
            earlier = predictions[i-2]
            previous = gain[i-2]
            prior = signed[i-2]
            for j in range(8):
                delta = previous*(earlier[j]-earlier[parent])
                for pair in (total[j],side[j][earlier[j]]):
                    pair[0] += delta
                    pair[1] += delta*delta
                arms[j] += earlier[j]*previous
                lane[j] = max(0,lane[j]+previous*(4096*earlier[j]-prior))
        j = arms.index(max(arms))
        base = v[parent]
        lead = v[j]
        p = 4096*base
        if sum(lane):
            exact = Fraction(4096*sum(lane[k]*v[k] for k in range(8)),sum(lane))
            p = int(exact+Fraction(1,2))
        signed.append(p)
        wanted = [int(coin<p),lead]
        for mean,ss in (total[j],side[j][lead]):
            wanted.append(lead if mean>0 and mean*mean>=4*ss else base)
        applied = []
        now = []
        for k,a in enumerate(wanted):
            # earned includes the pending simulated reward. Subtract it and reserve its worst case.
            cash = 4096+earned[k]
            if i:
                old = choices[-1][2+k]-choices[-1][0]
                cash -= old*gain[i-1]+max(1088*old,-960*old)
            liability = max(1088*(a-base),960*(base-a))
            check(cash>=0,"funds")
            allowed = a if cash>=liability else base
            applied.append(allowed)
            now.append(cash-(liability if a==allowed else 0))
            earned[k] += (allowed-base)*g
            low[k] = min(low[k],earned[k])
            blocked[k] += allowed!=a
        check(record[1:]==(j,base,lead,*applied,*wanted[2:],*now[1:]),"replay")
        choices.append([base,lead,*applied])
    check(min(low)>=-4096 and evidence["worst"]==low[1:] and evidence["relative"]==earned[1:] and
          evidence["blocks"]==blocked[1:] and len(actual)==evidence["settled"],"balances")
    table = np.column_stack((predictions,choices))
    result = {k:dict(net=int(table[:,j]@gain),buys=int(table[:,j].sum()),
                     changed=int(np.sum(table[:,j]!=table[:,-6]))) for j,k in enumerate(NAMES)}
    check(result["mixture"]["net"]==evidence["original"] and
          evidence["arms"]==[result[k]["net"] for k in ARMS],"menu")
    check(evidence["changes"]==[result[k]["changed"] for k in EXTRA[-3:]],"changes")
    matched = Fraction(result["direction"]["buys"]*sum(gain),len(gain))
    row = dict(name=item["meta"]["label"],parent=ARMS[parent],n=len(gain),scores=result,
               worst=low,intercepts=blocked,uniform=[matched.numerator,matched.denominator])
    return row


def audit(mode,repo,train,folder):
    file = HERE/("traffic_stream_"+mode+".json")
    trial = json.loads(file.read_bytes())
    check(trial["plan"]==PLAN and trial["mode"]==mode and
          all(digest(HERE/k)==v for k,v in trial["code"].items()),"frozen")
    rows = []
    for i,((meta,x),item) in enumerate(zip(sources(mode,repo),trial["rows"],strict=True)):
        check(item["meta"]==meta and item["trial"]["source"]==pin(np.asarray(x,dtype="<i8").tobytes()),"inputs")
        rows.append(score(x,item,folder/str(i),train))
    scores = {k:{part:sum(r["scores"][k][part] for r in rows) for part in ("net","buys","changed")} for k in NAMES}
    uniform = sum(Fraction(*r["uniform"]) for r in rows)
    wins = sum(r["scores"]["direction"]["net"]>r["scores"]["parent"]["net"] for r in rows)
    value = scores["direction"]["net"]
    tests = {k:value>v["net"] for k,v in scores.items() if k!="direction"}
    tests.update(uniform=value>uniform,wins=wins>=4)
    return dict(trial=digest(file),series=rows,checks=tests,totals=scores,improved=wins,
                matched=[uniform.numerator,uniform.denominator],n=sum(r["n"] for r in rows),
                passed=None if mode=="warm" else all(tests.values()))


if __name__=="__main__":
    print(json.dumps(audit(sys.argv[1],*map(Path,sys.argv[2:])),indent=2,sort_keys=True))
