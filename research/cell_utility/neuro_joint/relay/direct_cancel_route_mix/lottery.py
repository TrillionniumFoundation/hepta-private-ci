"""Train and audit with exact rational arithmetic. Only ticket draws need one byte."""
from collections import Counter
from fractions import Fraction as F
from itertools import product
from ..direct_repeated.study import check
from ..direct_cancel_branch.training import (
    train_records,split,sync_clock,simulate,send_scores,reduce_tables,summarize,Q)
from ..direct_cancel_branch.trees import catalogue,choose,bound
from ..direct_cancel_graph.replay import PANELS
from .game import solve,joint,round_tickets


SCALE = 10**12
MODES = ("dynamic","static")


def encode(v):
    return [v.numerator,v.denominator]


def decode(row):
    return F(*row)


def proof(p,y,v,counts):
    return dict(trees=[[list(i),encode(prob)] for i,prob in sorted(p.items())],
                outages=list(map(encode,y)),value=encode(v),work=counts)


def restore(record):
    return {tuple(i):decode(p) for i,p in record["trees"]}


def game(codes,values):
    return [tuple(values[m] for m in cuts) for key,cuts in codes]


def draw(tickets,byte):
    check(type(byte) is int and 0<=byte<256,"byte")
    for row,w in sorted(tickets.items()):
        n = w*256
        check(n.denominator==1,"slot")
        if byte<n:
            return row
        byte -= n.numerator
    raise ValueError("short ticket table")


def fit_one(codes,pilot,tasks,mode,old):
    bill = Counter()
    if mode=="dynamic":
        clock = sync_clock(tasks,bill)
        dense,fee = reduce_tables(list(map(summarize,pilot)),0,1)
        bill["pilot"] += fee["wire"]
        orders = (False,True)
    else:
        clock,dense,orders = max(map(len,tasks)),None,(False,)
    rows = [simulate(pilot,tasks,mode,o,dense,clock,bill)[0] for o in orders]
    means = [{m:sum(r[i][m] for r in rows)/len(rows) for m in row} for i,row in enumerate(rows[0])]
    wire,_ = send_scores(means,bill)
    check(choose(codes,wire)==old["indices"][mode],"same training choice")
    bill["assign"] = 98
    check(bill==old["costs"][mode],"same charges")
    table = {m:int(v*Q) for m,v in wire.items()}
    check(all(v*Q==table[m] for m,v in wire.items()),"Q19")
    rows = game(codes,table)
    p,y,v,counts = solve([rows])
    tickets,tv = round_tickets(p)
    check({a:F(n,256) for a,n in Counter(draw(tickets,i) for i in range(256)).items()}==tickets,"draw")
    ev = [sum(z*rows[i][j] for (i,),z in tickets.items()) for j in range(7)]
    span = max(map(max,rows))-min(map(min,rows))
    check(0<=v-min(ev)<=span*tv,"ticket gap")
    return dict(training=proof(p,y,v,counts),tickets=[[i,int(256*z)] for (i,),z in sorted(tickets.items())],
                tv=encode(tv),pure=max(map(min,rows)),ticket_value=encode(min(ev)),
                unit=Q,ledger=bill,gains=[table.get(m) for m in range(128)])


def train(fx,reverse,baseline,previous):
    codes = catalogue()
    records = train_records(fx,reverse,baseline)
    output = {}
    for name in PANELS:
        pilot,tasks,_ = split(records,name,baseline["panels"][name])
        output[name] = {mode:fit_one(codes,pilot,tasks,mode,previous[name]) for mode in MODES}
    return output


def distribution(fit,mode,ticket):
    if ticket:
        return {i:F(n,256) for i,n in fit[mode]["tickets"]}
    return {key[0]:v for key,v in restore(fit[mode]["training"]).items()}


def combine(parts):
    combined = {}
    for keys in product(*parts):
        prob = F(1)
        for k,z in zip(keys,parts,strict=True):
            prob *= z[k]
        combined[keys] = prob
    check(sum(combined.values())==1,"mixture")
    return combined


def effect(payoffs,p,baseline=None):
    expected = [F(0)]*7
    after = 0
    for action,w in p.items():
        row = joint(payoffs,action)
        if baseline is not None:
            row = tuple(a-b for a,b in zip(row,baseline,strict=True))
        after += w*min(row)
        for j,a in enumerate(row):
            expected[j] += w*a
    check(after<=min(expected),"observation order")
    return dict(fixed=encode(min(expected)),after=encode(after),by_link=list(map(encode,expected)))


def held_panel(codes,parts,fits,old):
    games = [game(codes,v) for v in parts]
    p,y,v,cost = solve(games)
    upper = proof(p,y,v,cost)
    random = bound(codes,[[F(k,SCALE) for k in vals] for vals in parts])
    check(v>=random["oracle"],"lottery upper")
    controls = {k:joint(games,tuple(z["indices"][k] for z in old))
                for k in ("shape","volume","static","dynamic")}
    trained = {}
    for mode in MODES:
        for ticket in (False,True):
            probs = combine([distribution(f,mode,ticket) for f in fits])
            absolute = effect(games,probs)
            paired = {k:effect(games,probs,x) for k,x in controls.items()}
            check(decode(absolute["fixed"])<=v and decode(absolute["after"])<=random["oracle"],"ceiling")
            trained[mode+("/byte" if ticket else "/exact")] = dict(absolute=absolute,paired=paired)
    return dict(mixed=upper,deterministic=random,controls=controls,trained=trained)


def evaluate(fits,old,reference):
    codes = catalogue()
    out = {}
    for order in ("fixed","reverse"):
        prefix = order+"/all/"
        for name,tags in (("all",("full",)),("side0",("0",)),("side1",("1",)),("unseen",("0","1"))):
            parts = [reference[prefix+("all" if t=="full" else "side"+t)]["masks"] for t in tags]
            out[prefix+name] = held_panel(codes,parts,[fits[t] for t in tags],[old[t] for t in tags])
    return out