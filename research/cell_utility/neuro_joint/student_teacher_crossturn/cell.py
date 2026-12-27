"""Fixed three-class count heads. No target feedback or teacher identity enters predictions."""
from fractions import Fraction as F
from struct import Struct

from prefix import DOMAINS

WIRE = Struct("<90H")
START = (0,)*90
NAMES = ("gpt","claude","o4")
MODES = ("reply","rule","uniform",*NAMES,"source","central","device","average",
         "frequency","permuted","target","blend")


def require(condition):
    if not condition:
        raise ValueError("invalid structural lesson")


def cell(pairs):
    counts = [0]*90
    for bucket,y in pairs:
        require(type(bucket) is int and 0<=bucket<30 and type(y) is int and 0<=y<3)
        counts[3*bucket+y] += 1
    return tuple(counts)


def merge(tables):
    return tuple(map(sum,zip(*tables,strict=True)))


def transfer(table):
    # Wrong source interpretation. Leave identity and effect unchanged.
    out = [0]*90
    for original,to in enumerate((0,2,3,1,4)):
        out[18*to:18*to+18] = table[18*original:18*original+18]
    return tuple(out)


def predict(counts,x,frequency=False):
    total = [sum(counts[j::3]) for j in range(3)]
    prior = [F(c+1,3+sum(total)) for c in total]
    if frequency:
        return tuple(prior)
    offset = x//6*18
    family = [sum(counts[offset+j:offset+18:3]) for j in range(3)]
    fine = counts[3*x:3*x+3]
    for local in (family,fine):
        prior = [(n+3*p)/(sum(local)+3) for n,p in zip(local,prior,strict=True)]
    require(sum(prior)==1 and min(prior)>0)
    return tuple(prior)


def rule(k):
    return tuple(F(1+3*(i==k),6) for i in range(3))


def models(source,target,x):
    # Return distinct phase forecasts. Only the explicit 'average' arm
    # averages three probabilities before computing the proper score.
    out = {k:[] for k in MODES}
    out["reply"].append(rule(0))
    out["rule"].append(rule(int(x//6 in (0,1))))
    out["uniform"].append((F(1,3),)*3)
    for i,name in enumerate(NAMES):
        out[name].append(predict(source["single"][i],x))
    for phase in range(3):
        a,c = source["mixed"][phase],target["mixed"][phase]
        shards = a["shards"]
        pool = merge(shards)
        require(tuple(a["central"])==pool)
        out["source"].append(predict(pool,x))
        out["central"].append(predict(a["central"],x))
        sub = [predict(t,x) for t in shards]
        out["device"].extend(sub)
        out["average"].append(tuple(sum(parts)/3 for parts in zip(*sub,strict=True)))
        out["frequency"].append(predict(pool,x,True))
        out["permuted"].append(predict(transfer(pool),x))
        out["target"].append(predict(c["central"],x))
        half = merge((a["half"],c["half"]))
        require(sum(half)==sum(pool))
        out["blend"].append(predict(half,x))
    require(out["source"]==out["central"])
    return out


def forecast(weights,target_domain):
    other, = [d for d in DOMAINS if d!=target_domain]
    all_groups = weights["tables"]
    return [models(all_groups[other],all_groups[target_domain],x) for x in range(30)]
