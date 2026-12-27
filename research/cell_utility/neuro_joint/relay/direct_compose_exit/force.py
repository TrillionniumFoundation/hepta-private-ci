"""Proof by finite abstract completion of the unseen candidate slots."""
from fractions import Fraction as F
from functools import lru_cache
from itertools import product,combinations
from math import lcm
from ..direct_repeated.study import check

RULES = ("prior","errors","majority","both","local_normal","parity_normal","state_normal")
STATE = {"majority","both","state_normal"}
PARTITIONS = ((0,0,0),(0,0,1),(0,1,0),(0,1,1),(0,1,2))
PAIRS = tuple(combinations(range(3),2))
# Four positive representatives preserve both saturation at 3 and parity.
UNSEEN = ((0,0,0),)+tuple(product(range(1,5),range(4),range(4)))


def raw(t):
    return t.count,t.rows,int(t.observed)+2*int(t.replayed)


def abstract(meta):
    n,r,e = meta
    check(0<=n<256 and 0<=r<256 and 0<=e<4,"metadata")
    check(n or (not r and not e),"empty")
    return n if n<3 else 4-n%2,min(r,3),e


@lru_cache(None)
def partitions(rows,known):
    valid = []
    for labels in PARTITIONS:
        for (i,j),flag in zip(PAIRS,known,strict=True):
            same = labels[i]==labels[j]
            if same and rows[i]!=rows[j]:
                break
            if not same and rows[i]==rows[j]==0:
                break
            if flag>=0 and flag!=same:
                break
        else:
            valid.append(tuple(labels.count(k)-1 for k in labels))
    return tuple(valid)


def score_table(old,kind):
    weights = tuple(map(F,old["models"][kind]["normal"]))
    scale = lcm(*(w.denominator for w in weights))
    weights = tuple(int(x*scale) for x in weights)
    answer = {}
    for slot in range(3):
        for meta in UNSEEN:
            n,r,flags = meta
            z = weights[slot]+weights[3]*(flags&1)+weights[4]*(flags>>1)
            z += weights[5+min(n,3)]+weights[9+r]
            for agreement in range(3):
                extra = 0
                if kind!="local" and agreement:
                    extra = weights[12+agreement]+weights[14+2*slot+agreement]
                answer[slot,meta,agreement] = z+extra
    return answer


class Controller:
    def __init__(self,old):
        self.order = tuple(old["order"])
        self.table = {mode+"_normal":score_table(old,mode) for mode in ("state","local","parity")}
        self.certificates = {}
        self.examined = 0

    def winner(self,rule,profiles,agreements):
        order = self.order
        if rule=="prior":
            return order[0]
        if rule=="errors":
            return min(order,key=lambda i:bool(profiles[i][2]))
        if rule=="majority":
            return max(order,key=agreements.__getitem__)
        if rule=="both":
            return min(order,key=lambda i:(bool(profiles[i][2]),-agreements[i]))
        if rule=="parity_normal":
            labels = [p[0]%2 for p in profiles]
            agreements = tuple(labels.count(k)-1 for k in labels)
        values = self.table[rule]
        return max(order,key=lambda i:values[i,profiles[i],agreements[i]])

    def forced(self,rule,metadata,known,alphabet=UNSEEN):
        """Only previously activated sender metadata and revealed equality bits."""
        profiles = tuple(abstract(metadata[i]) if i in metadata else None for i in range(3))
        key = rule,profiles,known
        if alphabet is UNSEEN and key in self.certificates:
            return self.certificates[key]
        answer = self.solve(rule,profiles,known,alphabet)
        if alphabet is UNSEEN:
            self.certificates[key] = answer
        return answer

    def solve(self,rule,profiles,known,alphabet):
        options = [alphabet if p is None else (p,) for p in profiles]
        first = None
        for full in product(*options):
            choices = partitions(tuple(p[1] for p in full),known) if rule in STATE else ((0,0,0),)
            check(bool(choices),"inconsistent equality metadata")
            for agreed in choices:
                self.examined += 1
                j = self.winner(rule,full,agreed)
                if profiles[j] is None or first is not None and j!=first:
                    return None
                first = j
        check(first is not None,"empty domain")
        return first
