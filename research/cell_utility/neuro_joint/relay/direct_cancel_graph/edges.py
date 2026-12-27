"""Public status totals by period. No subject IDs enter a handoff."""
from collections import Counter
from fractions import Fraction as F
from struct import Struct
from ..direct_repeated.study import check
from ..direct_cancel_read.task import digest
from ..direct_cancel_cells.model import packet,parse,key,category,evaluate,loss
from ..direct_cancel_value.replay import q


CELLS = tuple(range(8))
OFFSETS = tuple(range(1,8))
STAMPS = Struct(">I")
PERIODS = ("1","2","3")
FIXED = ("calendar","central","local","dense","ring","large","learned","optional")
RANDOM = ("random","matched")
RULES = FIXED+RANDOM
SINGLE = tuple(f"offset{i}" for i in OFFSETS)


def owner(u):
    return digest("match-cell-v1/"+u)[0]%8


def validate_account(u):
    return int.from_bytes(digest("cancel-graph-validate-v1/"+u),"big")%3==0


def summarize(items):
    table = {k:[0,0,0] for k in PERIODS}
    for (_,day),v in items.items():
        table[key(day,"period")][category(v)] += 1
    return {k:tuple(x) for k,x in table.items()}


def merge(rows):
    return {k:tuple(sum(r[k][i] for r in rows) for i in range(3)) for k in PERIODS}


def transfer(table,epoch):
    request = STAMPS.pack(epoch)
    tag, = STAMPS.unpack(request)
    answer = STAMPS.pack(tag)+packet("period",0,{"period":table})
    check(STAMPS.unpack_from(answer)==(epoch,) and len(answer)==38,"response")
    parsed = parse("period",0,answer[4:])
    check(parsed==table and set(parsed)==set(PERIODS),"counts")
    receipt = STAMPS.pack(epoch)
    check(STAMPS.unpack(receipt)==(tag,),"receipt")
    return parsed,len(request)+len(answer)+len(receipt)


def exchange(tables,epoch):
    cost = 0
    received = []
    for i in CELLS:
        current = [tables[i]]
        for j in OFFSETS:
            table,n = transfer(tables[(i-j)%8],epoch)
            current.append(table)
            cost += n
        received.append(current)
    check(cost==56*46,"traffic")
    return received,cost


def predict(case,table):
    days = tuple(day for number,day in case.keys)
    return evaluate(case.base,days,None,[] if table is None else [("period",table)])


def candidates(received):
    return [received[0]]+[merge([received[0],received[j]]) for j in OFFSETS]


def choose(received,held):
    guesses = candidates(received)
    costs = [sum((loss(predict(case,g),label) for case,label in held),F(0)) for g in guesses]
    sizes = [sum(map(sum,t.values())) for t in received]
    learned = min(OFFSETS,key=lambda j:(costs[j],j))
    optional = min(CELLS,key=lambda j:(costs[j],j))
    large = max(OFFSETS,key=lambda j:(sizes[j],-j))
    return dict(learned=learned,optional=optional,large=large,n=len(held),
                costs=[q(v/len(held)) for v in costs] if held else [],sizes=sizes)


def profiles(received,central,pick):
    guesses = candidates(received)
    arms = dict(calendar=None,central=central,local=guesses[0],dense=merge(received),ring=guesses[1])
    for name in ("learned","optional","large"):
        arms[name] = guesses[pick[name]]
    arms.update(zip(SINGLE,guesses[1:],strict=True))
    return arms


def charges(picks):
    active = sum(t["optional"]!=0 for t in picks)
    out = {}
    for rule,initial,links in (("calendar",0,0),("local",0,0),("dense",0,56),("ring",0,8),
                               ("large",56,8),("learned",56,8),("optional",56,active),
                               ("random",0,8),("matched",56,active)):
        out[rule] = dict(pilot=initial*46,refit=links*46,edges=links)
    return out
