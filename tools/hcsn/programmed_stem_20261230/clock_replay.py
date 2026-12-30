"""Replay frozen streams using only creation time and strictly visible completions."""
import argparse
from collections import deque
from datetime import datetime
import json
import math
from pathlib import Path
from statistics import median

import numpy as np

import check_october
import mode4
from trace804 import PANEL, alarm, avg, digest, label, nll, pinned, require

HERE = Path(__file__).resolve().parent
PROTOCOL = "b21a18f522afad7a4361c9482839ed1e1d35d543771ed6eed1ab302238138a29"
RESTORE, FIXED = mode4.load_weights()
PERSIST = mode4.compile_law(1.0)
RATE = math.log(.75)
BASE_STEP = (.75,)*8


def clock(visible, now):
    # This is the entire input boundary of the proposed predictor.
    require(len(visible)==8 and all(y in (0,1) and u<now for u,y in visible), "unavailable input")
    times, bits = zip(*visible)
    gaps = tuple(b-a for a,b in zip(times,times[1:]+(now,)))
    require(all(d>=0 for d in gaps) and gaps[-1]>0,"event order")
    positive = [d for d in gaps[:-1] if d]
    if positive:
        scale = median(positive)
        rates = tuple(math.exp(RATE*(d/scale)) for d in gaps)
    else:
        rates = BASE_STEP
    schedules = {
        "fixed":BASE_STEP,
        "current":BASE_STEP[:-1]+rates[-1:],
        "history":rates[:-1]+BASE_STEP[-1:],
        "all":rates,
        "reversed_history":tuple(reversed(rates[:-1]))+rates[-1:],
        "one_day":tuple(math.exp(RATE*(d/86400)) for d in gaps),
    }
    h = np.broadcast_to(FIXED.initial, (len(schedules),8))
    for bit, r in zip(bits,np.asarray(list(schedules.values())).T):
        # Wait time is applied as propagation AFTER evidence is assimilated.
        low = h @ RESTORE.transition[bit].T
        high = h @ PERSIST.transition[bit].T
        h = mode4.simplex(low*(1-r[:,None])+high*r[:,None])
    p = h @ FIXED.success
    require(np.all((p>0) & (p<1)), "probability")
    return dict(zip(schedules,map(float,p)))


def check_clock():
    for k in range(256):
        seq = tuple((j,(k>>(7-j))&1) for j in range(8))
        base = FIXED.forward([v for t,v in seq])
        vals = clock(seq,8)
        require(max(abs(vals[a]-base) for a in vals if a!="one_day") < 1e-12,"unit gap")
    try:
        clock([(i,0) for i in range(8)],7)
    except ValueError as err:
        require(str(err)=="unavailable input","same second")
    else:
        raise ValueError("same-second completion accepted")


def epoch(x):
    return x if type(x) is int else int(datetime.fromisoformat(x).timestamp())


def replay(row):
    # The first path sorts creation and availability events. Creation has tie priority.
    queue = [(epoch(x["created_at"]),0,x["id"],x) for x in row["targets"]]
    queue.extend((epoch(x["updated_at"]),1,x["id"],x) for x in row["history"]+row["targets"])
    known, predictions = deque(maxlen=8), {}
    for t,phase,i,record in sorted(queue):
        if phase:
            known.append((t,label(record)))
        else:
            predictions[i] = clock(tuple(known),t)
    # The second path reconstructs each snapshot afresh with all current, later
    # and in-flight labels flipped. Only timestamps and row order reach the filter.
    stream, masked, same_second, zero_cadence = [],0,0,0
    records = row["history"] + row["targets"]
    for event in row["targets"]:
        cutoff = epoch(event["created_at"])
        poisoned = []
        for r in records:
            t = epoch(r["updated_at"])
            masked += int(t >= cutoff)
            if t == cutoff:
                same_second += 1
            poisoned.append((t,r["id"],label(r) ^ int(t>=cutoff)))
        recent = [(t,y) for t,_,y in sorted(poisoned) if t<cutoff][-8:]
        zero_cadence += int(recent[0][0]==recent[-1][0])
        pred = predictions[event["id"]]
        require(pred==clock(recent,cutoff),"causal projection")
        require(pred==clock([(t+98765,y) for t,y in recent],cutoff+98765),"absolute time")
        rescaled=clock([(t*2,y) for t,y in recent],cutoff*2)
        require(all(pred[k]==rescaled[k] for k in pred if k!="one_day"),"clock scaling")
        stream.append((pred,label(event)))
    return stream,masked,same_second,zero_cadence


def analyze(panel):
    runs = [replay(r) for r in panel if r["targets"]]
    flat = [v for r,*_ in runs for v in r]
    stats = {}
    scores = {k:[avg((p[k]-y)**2 for p,y in r) for r,*_ in runs] for k in flat[0][0]}
    for k, vals in scores.items():
        d = [x-y for x,y in zip(vals,scores["fixed"])]
        leave = [avg(d[:i]+d[i+1:]) for i in range(len(d))]
        item = dict(brier_macro=avg(vals),nll_micro=avg(nll(p[k],y) for p,y in flat),
                    wins_ties_losses=[sum(v<0 for v in d),d.count(0.),sum(v>0 for v in d)],
                    minus_fixed=avg(d),leave_one_range=[min(leave),max(leave)])
        for c in (1,5):
            item[f"cost{c}"] = {
                "FP":sum(y and alarm(p[k],c) for p,y in flat),
                "FN":sum(not y and not alarm(p[k],c) for p,y in flat),
                "new_FN":sum(not y and not alarm(p[k],c) and alarm(p["fixed"],c) for p,y in flat),
                "rescued":sum(not y and alarm(p[k],c) and not alarm(p["fixed"],c) for p,y in flat)}
        stats[k]=item
    p = stats["current"]
    gates = dict(brier=p["minus_fixed"]<0,nll=p["nll_micro"]<stats["fixed"]["nll_micro"],
                 leave_one=p["leave_one_range"][1]<0,
                 no_new_misses=all(p[k]["new_FN"]==0 for k in ("cost1","cost5")))
    return dict(sources=len(runs),events=len(flat),failures=sum(1-y for _,y in flat),
                hidden_label_flips=sum(s[1] for s in runs),same_second_pairs=sum(s[2] for s in runs),
                zero_cadence_fallbacks=sum(s[3] for s in runs),metrics=stats,gates=gates,
                passed=all(gates.values()))


def main(path):
    pinned(HERE/"CLOCK_PROTOCOL_ZH.md",PROTOCOL)
    for lock in ("TRANSFER_LOCK.json","OCTOBER_LOCK.json"):
        for f,sha in json.loads((HERE/lock).read_bytes()).items():
            pinned(HERE/f,sha)
    check_clock()
    file=HERE/"OCTOBER_PANEL.json"
    sha=json.loads((HERE/"OCTOBER_RESULTS.json").read_bytes())["data"]
    pinned(file,sha)
    original = analyze(json.loads(pinned(path/"INPUT.json",PANEL)))
    october = analyze(check_october.read_data(file))
    require(abs(original["metrics"]["fixed"]["brier_macro"]-.03635238752494711)<1e-12,
            "previous model mismatch")
    require(abs(october["metrics"]["fixed"]["brier_macro"]-.02921856)<1e-8,
            "previous calendar mismatch")
    return dict(scope="Post-hoc retrospective mechanism test",protocol=PROTOCOL,
                script=digest(Path(__file__).read_bytes()),input_pins=[PANEL,sha],
                checks=dict(unit_gap_prefixes=256,same_second_rejected=True),
                original=original,october=october,passed=original["passed"] and october["passed"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    print(json.dumps(main(p.parse_args().root),indent=2,sort_keys=True,allow_nan=False))
