"""Eight context slots and four possible paid predictions per slot."""
from itertools import product
from struct import pack,unpack
from ..direct_repeated.study import check
from ..direct_cancel_pair_sum.schedule import JOINT
from ..direct_cancel_wealth18.replay import points
from ..direct_cancel_wealth18.weights import Q


FEATURES = ("initial","earlier","recent","rotated","none")
PRICES = ("free","installed","carry","matched")
FACTOR = 3125
UNIT = FACTOR*Q*Q
BYTE = UNIT//100000
EXTRA = 14


def decode(word):
    check(type(word) is int and 0<=word<65536,"table")
    return [(word>>(2*i))&3 for i in range(8)]


def distribute(word):
    # Send the two extra bytes only on the actual downlinks.
    memory = {5:word}
    cost = 0
    for step in JOINT:
        sent = {}
        for mode,a,b in step:
            if mode=="all":
                check(a in memory and b not in memory,"delivery state")
                wire = pack(">H",memory[a])
                sent[b], = unpack(">H",wire)
                cost += len(wire)
        memory.update(sent)
    check(cost==EXTRA and memory=={c:word for c in range(8)},"table coverage")
    return cost


def norm(p):
    return sum(v*v for v in p)


class Context:
    def __init__(self):
        self.history = []
        self.gap = self.wrong = 0
        self.pending = None

    def observe(self,options):
        check(self.pending is None,"missing feedback")
        self.pending = options
        offset = 4*int(len(self.history)>=8)+2*int(norm(options[2])>norm(options[3]))
        bits = (norm(options[0])>norm(options[1]),self.gap<0,sum(self.history[-4:])<0,
                self.wrong<0,False)
        return dict(zip(FEATURES,(offset+int(v) for v in bits),strict=True))

    def settle(self,y,rotated):
        check(self.pending is not None,"missing task")
        a,b = self.pending[2:4]
        diff = points(a,y)-points(b,y)
        self.gap += diff
        self.history.append(diff)
        self.wrong += points(a,rotated)-points(b,rotated)
        self.pending = None


def terms(row,contract):
    check(contract in PRICES,"price")
    same = contract=="matched"
    price = BYTE if contract!="free" else 0
    extra = EXTRA*row["panels"] if contract in ("carry","matched") else 0
    candidate = row["joint"]+extra
    base = min(FACTOR*v+price*(candidate if same else c)
               for v,c in zip(row["points"],row["standalone"],strict=True))
    return base-price*candidate


def brute_force(cases,slots):
    # Small-instance independent check. Use base-four ordering by slot index.
    values = []
    for choices in product(range(4),repeat=slots):
        code = sum(x<<(2*j) for j,x in enumerate(choices))
        margins = [budget-FACTOR*sum(m[j][v] for j,v in enumerate(choices)) for budget,m in cases]
        values.append((min(margins),code))
    peak = max(v for v,k in values)
    return peak,min(k for v,k in values if v==peak),sum(v==peak for v,k in values),sum(v>0 for v,k in values)


def table_values(matrix):
    import numpy as np
    slots = len(matrix)
    check(1<=slots<=8 and all(len(r)==4 and all(type(x) is int and x>=0 for x in r)
                               for r in matrix),"shape")
    check(sum(max(r) for r in matrix)<=2*688*Q**2,"ledger range")
    words = np.arange(4**slots,dtype=np.int64)
    result = np.zeros_like(words)
    for j,v in enumerate(matrix):
        result += np.array(v,dtype=np.int64)[(words>>(2*j))&3]
    return FACTOR*result


def search(case_budgets,values):
    import numpy as np
    check(len(values)==len(case_budgets)>0,"scenarios")
    arrays = []
    for limit,data in zip(case_budgets,values,strict=True):
        check(abs(limit)<2**60,"budget range")
        arrays.append(limit-data)
    worst = np.minimum.reduce(arrays)
    best = int(worst.argmax())
    optimum = int(worst[best])
    return dict(optimum=optimum,table=best,tied=int(np.sum(worst==optimum)),
                strict=int(np.sum(worst>0)),nonnegative=int(np.sum(worst>=0)),
                margins=[int(v[best]) for v in arrays],individual=[int(v.max()) for v in arrays])


def solve(rows):
    out = {}
    for feature in FEATURES:
        matrices = {k:row["loss"][feature] for k,row in rows.items()}
        values = {k:table_values(m) for k,m in matrices.items()}
        for scope in ("all","combined"):
            keys = sorted(k for k in rows if scope=="all" or "side" not in k)
            for mode in PRICES:
                limits = [terms(rows[k],mode) for k in keys]
                v = search(limits,[values[k] for k in keys])
                code = v["table"]
                check(distribute(code)==EXTRA,"distribution")
                choices = decode(code)
                for k,t,g,h in zip(keys,limits,v["margins"],v["individual"],strict=True):
                    m = matrices[k]
                    check(g==t-FACTOR*sum(r[c] for c,r in zip(choices,m,strict=True)),"replay")
                    check(h==t-FACTOR*sum(min(r) for r in m),"per-scenario optimum")
                out[f"{scope}/{mode}/{feature}"] = dict(keys=keys,**v)
    return out
