"""Trusted in-memory message arithmetic. No funds or external calls."""
from dataclasses import dataclass
from hashlib import sha256
from struct import Struct
from ..direct_repeated.study import check


CELLS = tuple(range(8))
EDGES = tuple(range(1,8))
U32 = Struct(">I")
UP = Struct(">Iq")
DOWN = Struct(">Iqq")
PARENT = {child:(child-1)//2 for child in EDGES}
CHILDREN = {i:[c for c in EDGES if PARENT[c]==i] for i in CELLS}
DEGREE = [len(CHILDREN[i])+int(i!=0) for i in CELLS]
FEES = [28*len(CHILDREN[i])+20*int(i!=0) for i in CELLS]
WIRE = 336


def split(total):
    base,rem = divmod(total,len(CELLS))
    return [base+int(i<rem) for i in CELLS]


def subtree(rows):
    data = list(rows)
    for i in reversed(EDGES):
        data[PARENT[i]] += data[i]
    return data


@dataclass(frozen=True)
class Advice:
    epoch: int
    before: tuple
    after: tuple
    confirmations: int
    sent: tuple
    peak: int
    frames: str


def exchange(values,epoch,drop_last=False):
    check(type(epoch) is int and 1<=epoch<1<<26,"epoch")
    check(len(values)==len(CELLS) and all(type(v) is int for v in values),"balances")
    delivered = 0
    sent = [0]*8
    messages = sha256()
    def transfer(up,child,*payload):
        nonlocal delivered
        a,b = (child,PARENT[child]) if up else (PARENT[child],child)
        stamp = 32*epoch+child+8*int(not up)
        request = U32.pack(stamp)
        echo, = U32.unpack(request)
        response = (UP if up else DOWN).pack(echo,*payload)
        code,*recovered = (UP if up else DOWN).unpack(response)
        receipt = U32.pack(code)
        check(U32.unpack(receipt)==(stamp,),"stamp")
        sent[b] += len(request)+len(receipt)
        sent[a] += len(response)
        delivered += int(not (drop_last and not up and child==7))
        messages.update(request+response+receipt)
        return recovered
    # Child x sends the signed sum of its entire subtree after this transaction's
    # predetermined charges. A parent uses only deserialized child totals.
    sums = list(values)
    for c in reversed(EDGES):
        v, = transfer(True,c,sums[c])
        sums[PARENT[c]] += v
    check(sums==subtree(values),"aggregate")
    target = split(sums[0])
    wanted = subtree(target)
    total = {0:sums[0]}
    cleared = list(values)
    peak = 0
    for c in EDGES:
        p = PARENT[c]
        delta = wanted[c]-sums[c]
        whole,amount = transfer(False,c,total[p],delta)
        check(amount==subtree(split(whole))[c]-sums[c],"instruction")
        total[c] = whole
        cleared[p] -= amount
        cleared[c] += amount
        peak = max(peak,abs(amount))
    check(cleared==target and sum(values)==sum(cleared),"net settlement")
    check(sent==FEES and sum(sent)==WIRE,"bytes")
    return Advice(epoch,tuple(values),tuple(cleared),delivered,tuple(sent),peak,messages.hexdigest())


class Clearing:
    def __init__(self):
        self.epoch = 0

    def post(self,values,advice):
        check(self.epoch+1==advice.epoch and tuple(values)==advice.before,"stale")
        check(advice.confirmations==14 and list(advice.sent)==FEES,"unconfirmed")
        check(list(advice.after)==split(sum(values)),"arithmetic")
        self.epoch += 1
        return list(advice.after)
