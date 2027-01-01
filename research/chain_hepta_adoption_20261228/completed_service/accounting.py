"""Positive-path useful service accounting. Inputs are pre-adjudicated observations.

This module does not issue receipts, decide independence, or move funds. Its
integer clocks are on a single agreed event-time axis in nanoseconds.
"""
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True,order=True)
class Scope:
    # A work ID names one deliverable across retries and receiver replicas.
    namespace: str
    work: str


@dataclass(frozen=True,order=True)
class Binding:
    # No joining observations for different outputs, criteria or beneficiaries.
    scope: Scope
    result: str
    contract: str
    consumer: str


@dataclass(frozen=True,order=True)
class Observation:
    binding: Binding
    event: str
    time: int


EVENTS=('available','quality','confirmed','independent_first_use')
REQUIRED=frozenset(EVENTS)


def require(ok,key):
    if not ok:
        raise ValueError(key)


@dataclass(frozen=True)
class Evidence:
    rows: frozenset = frozenset()

    def combine(self,other):
        return Evidence(self.rows.union(other.rows))

    def timely(self,stop):
        # Use only facts visible in the event-time prefix, not future events.
        buckets={}
        for e in self.rows:
            require(e.event in REQUIRED,'event domain')
            require(type(e.time) is int and e.time>=0,'clock domain')
            if e.time>=stop:
                continue
            record=buckets.setdefault(e.binding,{})
            record[e.event]=min(record.get(e.event,e.time),e.time)
        completed={}
        for binding,marks in buckets.items():
            if set(marks)!=REQUIRED:
                continue
            t=max(marks.values())
            k=binding.scope
            completed[k]=min(completed.get(k,t),t)
        return completed

    def window(self,start,stop,sealed_until):
        require(type(start) is int and type(stop) is int and 0<=start<stop,'window')
        # Missing history or incomplete source coverage must not create a rate.
        if (set(sealed_until)!=REQUIRED or
            not all(type(x) is int and x>=stop for x in sealed_until.values())):
            return None
        keys=tuple(sorted((k,t) for k,t in self.timely(stop).items()if start<=t))
        return keys,Fraction(len(keys)*10**9,stop-start)
