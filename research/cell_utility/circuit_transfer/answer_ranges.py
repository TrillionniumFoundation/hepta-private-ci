"""Sharp per-topic ranges with an observed or missing first-response flag."""
from functools import lru_cache
from itertools import product

# 0 = empty, 1 = answered but incorrect, 2 = answered and correct.
STATES = tuple(product(range(3),repeat=2))


def need(condition):
    if not condition:
        raise ValueError("availability evidence mismatch")


@lru_cache(None)
def possible(hit,visible):
    need(type(hit) is int and hit in (0,1,2) and (visible is None or type(visible) is bool))
    rows = tuple(s for s in STATES if s.count(2)==hit and
                 (visible is None or (s[0]>0)==visible))
    need(rows)
    return rows


def bounds(values):
    z = list(values)
    return min(z),max(z)


def facts(old,new):
    up = sum(a==1 and b==2 for a,b in zip(old,new))
    down = sum(a==2 and b==1 for a,b in zip(old,new))
    new_hit = sum(a==0 and b==2 for a,b in zip(old,new))
    vanished = sum(a==2 and b==0 for a,b in zip(old,new))
    return dict(first=(new[0]==2)-(old[0]==2),answered_gain=up,answered_loss=down,
                answered_net=up-down,appeared_gain=new_hit,vanished_loss=vanished,
                changed=up+down,visible=sum(k>0 for k in new)-sum(k>0 for k in old))


@lru_cache(None)
def limits(left,right):
    rows = [facts(a,b) for a in possible(*left) for b in possible(*right)]
    return {k:bounds(r[k] for r in rows) for k in rows[0]}


@lru_cache(None)
def shared(record):
    # A single base allocation must explain all three edit comparisons.
    def events(row):
        base,*edits = row
        sides = [(x,[v[i] for v in edits]) for i,x in enumerate(base)]
        good = sum(x==1 and 2 in y for x,y in sides)
        bad = sum(x==2 and 1 in y for x,y in sides)
        return good,bad,good+bad,int(good+bad>0)
    values = [events(q) for q in product(*(possible(*r) for r in record))]
    return dict(zip(("gained","lost","changed","items"),map(bounds,zip(*values))))


def aggregate(charts):
    records = list(charts)
    need(records)
    return {k:[sum(r[k][j] for r in records) for j in (0,1)] for k in records[0]}
