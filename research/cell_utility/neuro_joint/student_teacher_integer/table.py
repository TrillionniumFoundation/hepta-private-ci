"""Exact leave-one-device-out rule queries. No projection, scoring or authorization changes."""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from math import lcm,prod

from prefix import encoded
from stream_owner import require
from ..student_teacher_withdraw import cell as m

l = m.l
NAMES,OPTIONS = l.SOURCES,l.RULES
ALL = tuple(range(1,8))
MASKS = m.MASKS


@dataclass(frozen=True)
class Part:
    denominator:int
    rows:dict


def prepare(packet,integer):
    data = dict(packet.states)
    require(packet.source in NAMES and data and len(data)==len(packet.states),"source packet")
    require(all(len(row)==l.WIDTH and all(isinstance(x,F) for x in row) for row in data.values()),
            "rational vector")
    if not integer:
        return Part(1,data)
    denominator = lcm(*(v.denominator for row in data.values() for v in row))
    return Part(denominator,{k:tuple(v.numerator*(denominator//v.denominator) for v in row)
                             for k,row in data.items()})


def best(values):
    """Common positive scale eliminates per-candidate fractions and preserves first-on-tie."""
    if len(values)==1:
        n,row,minus,factor = values[0]
        if minus is None:
            return max(range(len(OPTIONS)),key=lambda i:(row[3*i],row[3*i+2]))
        return max(range(len(OPTIONS)),key=lambda i:
                   (row[3*i]-minus[3*i]*factor,row[3*i+2]-minus[3*i+2]*factor))
    denominator = prod(v[0] for v in values)
    scores = [0]*l.WIDTH
    for n,row,minus,factor in values:
        mul = denominator//n
        for j in range(0,l.WIDTH,3):
            if minus is None:
                scores[j] += mul*row[j]
                scores[j+2] += mul*row[j+2]
            else:
                scores[j] += mul*(row[j]-minus[j]*factor)
                scores[j+2] += mul*(row[j+2]-minus[j+2]*factor)
    return max(range(len(OPTIONS)),key=lambda i:(scores[3*i],scores[3*i+2]))


class Table:
    """The same query code for arbitrary precision integers and rational controls."""
    def __init__(self,integer=True):
        self.integer = integer
        self.by_owner = {}
        self.denominator = 1
        self.totals = {}
        self.present = Counter()
        self.n = Counter()
        self.keys = {}

    def rescale(self,denominator):
        if self.denominator!=denominator:
            require(self.integer,"integer scales only")
            if denominator%self.denominator==0:
                k = denominator//self.denominator
                for key,row in self.totals.items():
                    self.totals[key] = [v*k for v in row]
            else:
                require(self.denominator%denominator==0,"non-nested denominators")
                k = self.denominator//denominator
                for key,row in self.totals.items():
                    require(all(v%k==0 for v in row),"inexact withdrawal")
                    self.totals[key] = [v//k for v in row]
            self.denominator = denominator

    def _change(self,parts,sign):
        for name,part in parts.items():
            self.n[name] += sign
            if not self.n[name]:
                del self.n[name]
            factor = sign*(self.denominator//part.denominator)
            for key,terms in part.rows.items():
                pair = name,key
                self.present[pair] += sign
                counts = self.totals.setdefault(pair,[0]*l.WIDTH)
                for j,v in enumerate(terms):
                    if v:
                        counts[j] += v*factor
                if not self.present[pair]:
                    require(not any(counts),"nonempty deleted state")
                    del self.present[pair],self.totals[pair]

    def add(self,slot,items):
        require(slot not in self.by_owner and items and all(p.slot==slot for p in items),"new account")
        parts = {p.source:prepare(p,self.integer) for p in items}
        require(len(parts)==len(items),"unique teacher")
        self.rescale(lcm(self.denominator,*(d.denominator for d in parts.values())))
        self.by_owner[slot] = parts
        self.keys[slot] = tuple(sorted({k for p in parts.values() for k in p.rows if "." in k}))
        self._change(parts,1)

    def remove(self,slot):
        require(slot in self.by_owner,"active account")
        self._change(self.by_owner.pop(slot),-1)
        self.keys.pop(slot)
        self.rescale(lcm(*(part.denominator for parts in self.by_owner.values() for part in parts.values())))

    def source_rows(self,key,excluded):
        selected = []
        for i,name in enumerate(NAMES):
            pair = name,key
            if pair not in self.totals:
                continue
            part = excluded.get(name)
            minus = None if part is None else part.rows.get(key)
            if self.present[pair]==(minus is not None):
                continue
            n = self.n[name]-int(part is not None)
            require(n>0,"positive contributor count")
            factor = self.denominator//part.denominator if minus is not None else 1
            selected.append((1<<i,(n,self.totals[pair],minus,factor)))
        return selected

    def ask(self,slot):
        require(slot in self.by_owner,"active query")
        excluded = self.by_owner[slot]
        result = []
        for key in self.keys[slot]:
            fine = self.source_rows(key,excluded)
            fallback = None
            chosen = []
            for mask in MASKS:
                rows = [row for bit,row in fine if bit&mask]
                if not rows:
                    if fallback is None:
                        fallback = self.source_rows(key.split(".")[0],excluded)
                    rows = [row for bit,row in fallback if bit&mask]
                chosen.append(best(rows) if rows else 0)
            result.append((key,tuple(chosen)))
        return tuple(result)

    def models(self):
        out = {mask:{} for mask in ALL}
        for key in sorted({k for _,k in self.totals}):
            rows = self.source_rows(key,{})
            for mask in ALL:
                active = [row for bit,row in rows if bit&mask]
                if active:
                    out[mask][key] = OPTIONS[best(active)]
        return out

    def snapshot(self):
        """Local consistency checks only. Never publish per-account data."""
        def values(row):
            return row if self.integer else [str(x) for x in row]
        return encoded([self.denominator,sorted(self.n.items()),
            [[source,key,self.present[source,key],values(v)] for (source,key),v in sorted(self.totals.items())],
            [[slot,k,p.denominator,[[key,values(row)] for key,row in sorted(p.rows.items())]]
                for slot,parts in sorted(self.by_owner.items()) for k,p in sorted(parts.items())]])
