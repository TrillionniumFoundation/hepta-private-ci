"""On-policy corrections in a frozen simulator. No teacher actions are executed by a student."""
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import struct

import numpy as np

from ticket_env import STOP,Session,body,expert,need,play,scenario
from ticket_fit import SEEDS,demonstrate,parameters,table
from ticket_match import ticks
from ticket_orders import inspect
from ticket_run import bits,complete

HERE = Path(__file__).resolve().parent
STREAMS = 8
HORIZON = 64
WIDTHS = (1,4,16,64)
RULES = ("none","active","last","all","linear")
METRICS = ("success","calls","writes","stopped","queries","teacher_calls","teacher_writes",
           "opportunities","actionable","proposals","updates","coords","outside",
           "bad_close","duplicate","errors","no_change","declines")
PAIR = struct.Struct("<Hq")


def base(api):
    buckets = demonstrate(api)
    w,_,lock,_ = parameters(buckets,64)
    need(lock==json.loads((HERE/"ticket_models.json").read_bytes())["64"],"baseline")
    z = {s:w["bp"+str(s)] for s in SEEDS}
    z[0] = w["pair"]
    rows = [r for b in buckets for tr in b for r in tr]
    return rows,z


def coactivity(rows):
    matrix = table(rows,False)[:-1]
    pairs = {64*i+j for i,j in combinations(range(64),2)
             if matrix[i,i] and matrix[j,j] and not matrix[i,j]}
    return pairs


class PairMap:
    def __init__(self,pairs):
        admissible = frozenset(pairs)

        @lru_cache(maxsize=2048)
        def index(row):
            nonzero = [j for j,a in enumerate(row) if a]
            return tuple(64*i+j for i,j in combinations(nonzero,2) if 64*i+j in admissible)

        self.index = index
        self.keys = admissible

    def encode(self,x):
        return tuple(self.index(row.tobytes()) for row in x)


def frozen(view,key):
    # Canonical action scores for a row, independent of other candidates and BLAS batch size.
    @lru_cache(maxsize=2048)
    def score(raw):
        return int(ticks(np.frombuffer(raw,dtype=np.uint8)[None,:],view)[0])

    def read(x):
        return np.array([score(r.tobytes()) for r in x],dtype="<i8")
    read.name = key
    return read


def compact(state):
    return {k:v for k,v in sorted(state.items()) if v}


def add(delta,x,keys):
    if not delta:
        return 0
    if keys is None:
        return x.astype("<i8")@np.array([delta.get(j,0) for j in range(64)],"<i8")
    return np.array([sum(delta.get(j,0) for j in row) for row in keys],"<i8")


def overlay(raw,mapper,state,linear):
    def read(x):
        return raw(x)+add(state,x,None if linear else mapper.encode(x))
    return read


def message(update):
    return b"".join(PAIR.pack(j,d) for j,d in sorted(update.items()))


def apply_batch(old,proposals,linear=False):
    new = dict(old)
    for change in proposals:
        for j,d in change.items():
            new[j] = new.get(j,0)+d if linear else max(new.get(j,0),d)
    new = compact(new)
    need(all(abs(a)<2**48 for a in new.values()),"linear range")
    if not linear:
        reverse = dict(old)
        for change in reversed(proposals+proposals):
            for j,d in change.items():
                reverse[j] = max(reverse.get(j,0),d)
        need(new==compact(reverse),"arrival order")
    return new


def update(x,y,raw,keys,current,linear):
    """Only ask for a strict preference to STOP. No ordering labels for unrelated items."""
    if y==STOP:
        return {}
    if linear:
        direction = x[y].astype("<i8")-x[STOP].astype("<i8")
        margin = int(current[STOP]-current[y])+1
        sq = int(direction@direction)
        if not sq or margin<=0:
            return {}
        unit = (margin+sq-1)//sq
        return {int(j):unit*int(direction[j]) for j in np.flatnonzero(direction)}
    if len(keys[y])!=1 or keys[STOP]:
        return {}
    margin = int(raw[STOP]-raw[y])+1
    if margin<=0 or current[y]>current[STOP]:
        return {}
    return {keys[y][0]:margin}


def consider(x,y,raw,mapper,state,linear,stats):
    values = raw(x)
    keys = mapper.encode(x)
    if keys[y] and y!=STOP:
        stats["actionable"] += 1
    scores = values+add(state,x,None if linear else keys)
    patch = update(x,y,values,keys,scores,linear)
    if not patch and y!=STOP:
        stats["declines"] += 1
    return patch


def episode(api,case,raw,mapper,state,rule):
    s = Session(api,case)
    stats = Counter()
    change = {}
    linear = rule=="linear"
    read = overlay(raw,mapper,state,linear)
    query = []
    for _ in range(3+8*len(case.requests)):
        choices = s.view.candidates()
        x = s.view.features(choices)
        j = int(read(x).argmax())
        if j==STOP:
            seen = any(mapper.encode(x))
            stats["opportunities"] += int(seen)
            if rule=="last" or (rule in ("active","linear") and seen):
                y = choices.index(expert(s.view,case.style))
                query.append(y)
                change = consider(x,y,raw,mapper,state,linear,stats)
        s.apply(choices[j])
        if s.stopped:
            break
    out = s.evaluate()
    stats.update(out)
    if rule=="all":
        other,_,trace = play(api,case)
        stats["teacher_calls"] += other["calls"]
        stats["teacher_writes"] += other["writes"]
        for x,y in trace:
            query.append(y)
            proposal = consider(x,y,raw,mapper,state,False,stats)
            change = apply_batch(change,[proposal])
    stats["queries"] += len(query)
    stats["proposals"] += int(bool(change))
    stats["coords"] += len(change)
    return stats,change,sha256(body([query,s.actions,complete(out)])).hexdigest()


def stream_cases(r):
    need(0<=r<STREAMS,"stream")
    return [scenario("dev",20000+r*HORIZON+j) for j in range(HORIZON)]


def stream(api,cases,raw,mapper,rule,width):
    need(rule in RULES and width in WIDTHS and len(cases)==HORIZON,"design")
    state = {}
    hist = sha256()
    score = Counter()
    passed,asked,emitted = [],[],[]
    ledger = []
    for begin in range(0,len(cases),width):
        proposed = []
        for case in cases[begin:begin+width]:
            stats,change,trace = episode(api,case,raw,mapper,state,rule)
            score.update(stats)
            proposed.append(change)
            passed.append(stats["success"])
            asked.append(stats["queries"]>0)
            emitted.append(bool(change))
            hist.update(body([case.public_key(),trace,change]))
        new = apply_batch(state,proposed,rule=="linear")
        score["updates"] += int(new!=state)
        state = new
        ledger.extend(proposed)
    if rule!="linear":
        need(apply_batch({},ledger)==state,"rebuild")
    need(not score["outside"],"unrelated target")
    return state,[list(map(lambda k:int(score[k]),METRICS)),bits(passed),bits(asked),
                  bits(emitted),hist.hexdigest()],ledger


def descriptor(seed,linear,state):
    return [seed,"linear" if state and linear else "pair",[[j,v] for j,v in sorted(state.items())]]


def name(desc):
    return sha256(body(desc)).hexdigest()[:16]


def restore(desc,bench,mapper):
    seed,kind,pairs = desc
    state = dict(pairs)
    need(kind in ("linear","pair") and descriptor(seed,kind=="linear",state)==desc,"encoding")
    need(all(k in (range(64) if kind=="linear" else mapper.keys) and type(v) is int
             and abs(v)<2**48 and (kind=="linear" or v>0) for k,v in state.items()),"edit")
    return overlay(bench[seed],mapper,state,kind=="linear")


def check_train(rows,desc):
    _,kind,pairs = desc
    if kind=="pair":
        # Disjointness is checked once at construction against every training row.
        return 0
    x = np.concatenate([x for x,_ in rows])
    return int(np.count_nonzero(add(dict(pairs),x,None)))


def setup(api):
    rows,models = base(api)
    mapper = PairMap(coactivity(rows))
    need(all(not any(mapper.encode(x)) for x,_ in rows),"support")
    bench = {s:frozen(w,s) for s,w in models.items()}
    for s,w in models.items():
        need(all(np.array_equal(bench[s](x),ticks(x,w)) for x,_ in rows),"row quantization")
    return rows,mapper,bench
