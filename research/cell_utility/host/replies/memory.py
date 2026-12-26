"""Local trusted process only. Suffix counts are sensitive even without the full answer."""
from collections import Counter
from dataclasses import dataclass
import math
from threading import Lock,Event
import time

LEARN_ANSWER = "learn_visible_answer"
SCORE_ANSWER = "score_visible_answer"
END,BOS = 256,257
LIMIT = 16_384
CONTEXT = (1<<45)-1
MASK = tuple((1<<(9*j))-1 for j in range(6))


class Rejected(ValueError):
    pass


def check(value):
    if not value:
        raise Rejected("answer observation not accepted")


class Permit:
    __slots__ = ()


@dataclass(frozen=True)
class Receipt:
    outcome: str
    version_read: int
    version_after: int
    bits_per_symbol: float | None


def identifier(raw):
    check(type(raw) is bytes and len(raw)==32)


def project(text,*,top_only=False):
    check(type(text) is str and 0<len(text)<=LIMIT)
    try:
        payload = text.encode("utf8")
    except UnicodeError:
        payload = None
    check(payload is not None and len(payload)<=LIMIT)
    h = sum(BOS<<(9*j) for j in range(5))
    highest = Counter()
    for y in (*payload,END):
        key = (h<<9)|y
        highest[key] += 1
        h = key&CONTEXT
    if top_only:
        return highest
    delta = [Counter() for _ in MASK]
    for key,n in highest.items():
        y = key&511
        for j,mask in enumerate(MASK):
            prefix = ((key>>9)&mask)<<9
            delta[j][prefix|y] += n
            delta[j][prefix|511] += n
    return delta


def predict(tables,delta):
    """Read-only teacher-forced score. All symbols use the identical pre-event snapshot."""
    def counts(j,key):
        return sum(t[j].get(key,0) for t in tables)
    cost = 0.
    for key,m in delta[5].items():
        y = key&511
        if y==511:
            continue
        p = (counts(0,y)+1/256)/(counts(0,511)+257/256)
        for j in range(1,6):
            h = ((key>>9)&MASK[j])<<9
            c,n = counts(j,h|y),counts(j,h|511)
            if j==5:
                b = (c+16*two)/(n+16)
            p = (c+16*p)/(n+16)
            if j==2:
                two = p
        cost -= m*math.log2(.5*(b+p))
    return cost/delta[0][511]


class Answers:
    """One private workspace. Never combine independent users without separate permission."""
    def __init__(self,clock=time.monotonic_ns,*,estimator="mixture"):
        check(type(estimator) is str and estimator in ("mixture","continuation"))
        self._index = None
        if estimator=="continuation":
            from .continuation import Continuation
            self._index = Continuation()
        self._clock = clock
        self._last = -1
        self._grants = {}
        self._seen = set()
        self._tables = {}
        self._lock = Lock()
        self._revision = 0

    def _drop(self,permit):
        source,purpose,_ = self._grants.pop(permit)
        if purpose==LEARN_ANSWER:
            data = self._tables.pop(source,None)
            if data is not None and self._index is not None:
                self._index.remove(data)
        self._revision += 1

    def _sweep(self):
        now = self._clock()
        check(type(now) is int and now>=0 and now>=self._last)
        self._last = now
        for permit,(_,_,until) in list(self._grants.items()):
            if now>=until:
                self._drop(permit)
        return now

    def grant(self,source,purpose,*,approved=False,ttl_seconds):
        identifier(source)
        check(approved is True and type(purpose) is str and purpose in (LEARN_ANSWER,SCORE_ANSWER))
        check(type(ttl_seconds) is int and ttl_seconds>0)
        with self._lock:
            now = self._sweep()
            check(not any(a==source and p==purpose for a,p,_ in self._grants.values()))
            token = Permit()
            self._grants[token] = source,purpose,now+ttl_seconds*10**9
            self._revision += 1
            return token

    def revoke(self,permit):
        check(type(permit) is Permit)
        with self._lock:
            self._sweep()
            check(permit in self._grants)
            self._drop(permit)

    def withdraw(self,source):
        identifier(source)
        with self._lock:
            self._sweep()
            prior = self._revision
            for permit,(owner,_,_) in list(self._grants.items()):
                if owner==source:
                    self._drop(permit)
            return self._revision-prior

    def _validate(self,source,event,learn,score):
        self._sweep()
        check(learn is not None or score is not None)
        for key,kind in ((learn,LEARN_ANSWER),(score,SCORE_ANSWER)):
            if key is not None:
                check(type(key) is Permit and key in self._grants and
                      self._grants[key][:2]==(source,kind))
        if learn is not None:
            check(event not in self._seen)
        return self._revision

    def observe(self,source,event,load,*,accepted=False,success=False,learn=None,score=None,
                cancelled=None):
        identifier(source)
        identifier(event)
        check(accepted is True and success is True and source!=event and callable(load))
        if cancelled is not None:
            check(type(cancelled) is Event and not cancelled.is_set())
        with self._lock:
            start = self._validate(source,event,learn,score)
        # The trusted host must approve the exact value. Never call a loader while holding the lock.
        delta = project(load(),top_only=self._index is not None)
        with self._lock:
            check(start==self._validate(source,event,learn,score))
            bits = None
            if score is not None:
                bits = (predict(tuple(self._tables.values()),delta) if self._index is None
                        else self._index.score(delta))
            if cancelled is not None:
                check(type(cancelled) is Event and not cancelled.is_set())
            check(start==self._validate(source,event,learn,score))
            if learn is not None:
                if self._index is not None:
                    self._index.apply(self._tables.setdefault(source,Counter()),delta)
                else:
                    table = self._tables.setdefault(source,[Counter() for _ in MASK])
                    for a,b in zip(table,delta,strict=True):
                        a.update(b)
                self._seen.add(event)
                self._revision += 1
            return Receipt("learned" if learn is not None else "observed",start,self._revision,bits)
