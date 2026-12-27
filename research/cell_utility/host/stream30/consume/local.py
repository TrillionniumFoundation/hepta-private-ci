"""A single-thread, host-owned service. No external clients, files, or side effects."""
from collections import Counter, OrderedDict
from dataclasses import dataclass
from time import perf_counter_ns as now, process_time_ns as cpu
from typing import Literal

from pydantic import ConfigDict, Field, create_model

from stream_owner import require

SIZE = 6
METHODS = "DLUGFRSCBX"
TRAINED = "SCBX"
PREFETCH = "FRSCBX"


def legal(x, size=SIZE):
    return type(x) is int and 0 <= x < size


@dataclass(frozen=True)
class Key:
    site: int
    version: int
    method: int

    def __post_init__(self):
        require(legal(self.site) and legal(self.method) and type(self.version) is int
                and 1 <= self.version <= 2, "bad service key")

    @property
    def name(self):
        return f"reduce_{self.site}_{self.method}"

    @property
    def columns(self):
        return 4+self.method

    def bound(self, i):
        return 50+7*self.site+5*self.version+3*self.method+i

    def reduce(self, points):
        return sum((self.version+self.site+1+(self.method+1)*i)*v
                   for i, v in enumerate(points))


def guard(key, payload):
    require(type(payload) is dict and type(payload.get("method")) is str
            and type(payload.get("version")) is int and payload["version"] == key.version
            and payload["method"] == key.name, "wrong service or edition")


class Generic:
    """One interpreted strict card for all descriptors. It also checks extra fields."""
    @staticmethod
    def verify(key, payload):
        guard(key, payload)
        require(len(payload) == key.columns+2 and all(type(k) is str for k in payload), "columns")
        items = [payload.get(f"v{i}") for i in range(key.columns)]
        require(all(type(x) is int and 0 <= x <= key.bound(i) for i, x in enumerate(items)), "bounds")
        return key.reduce(items)


class Card:
    def __init__(self, key):
        self.key = key
        fields = {f"v{i}": (int, Field(ge=0, le=key.bound(i))) for i in range(key.columns)}
        self.schema = create_model("ApprovedBatch", version=(Literal[key.version], ...),
                                   method=(Literal[key.name], ...),
                                   __config__=ConfigDict(extra="forbid", strict=True), **fields)
        self.prepared = 0

    def verify(self, key, payload):
        guard(key, payload)
        require(key == self.key, "stale card")
        obj = self.schema.model_validate(payload)
        return key.reduce(getattr(obj, f"v{i}") for i in range(key.columns))


@dataclass(frozen=True)
class Approval:
    unit: str
    site: int
    version: int
    service: bool
    observe: bool
    until: int


def body(key, version, values):
    require(type(values) is list and len(values) <= 9, "batch size")
    return dict(method=key.name, version=version, **{f"v{i}": v for i, v in enumerate(values)})


class Local:
    """A single live request at a time. Only its host may issue a fresh approval."""
    def __init__(self, mode, sites, policy=None, clock=now):
        require(mode in tuple(METHODS) and sites in (1, SIZE) and
                (mode in TRAINED) == (policy is not None), "deployment")
        self.mode, self.sites, self.policy, self.clock = mode, sites, policy, clock
        self.cache, self.recent, self.meter = OrderedDict(), {}, Counter()
        self.ticket = self.done = self.version = self.previous = self.offer = None
        self.seen, self.ready = set(), True
        self.generic = Generic() if mode == "G" else None
        self.epoch(1)

    def drop(self, key, why):
        card = self.cache.pop(key)
        self.meter[why] += 1
        if card.prepared:
            self.meter["unused"] += 1

    def flush(self, why):
        for key in list(self.cache):
            self.drop(key, why)
        self.recent.clear()
        self.offer = None

    def build(self, key, origin):
        start, used = now(), cpu()
        card = Card(key)
        self.meter[origin+"_ns"] += now()-start
        self.meter[origin+"_cpu"] += cpu()-used
        self.meter[origin] += 1
        return card

    def epoch(self, version):
        require(version == (1 if self.version is None else self.version+1) and version <= 2,
                "edition must advance")
        self.flush("obsolete")
        self.ticket = self.done = None
        self.version = version
        if self.mode == "U":
            for site in range(self.sites):
                for i in range(SIZE):
                    key = Key(site, version, i)
                    self.cache[key] = self.build(key, "warm")
            self.meter["peak"] = len(self.cache)

    def valid(self, t):
        if t is not self.ticket or t is None or t.service is not True or self.clock() >= t.until:
            raise PermissionError("service not currently authorized")
        require(t.version == self.version, "wrong current version")

    def issue(self, t):
        require(isinstance(t, Approval) and t.unit not in self.seen and legal(t.site, self.sites)
                and type(t.version) is int and t.version == self.version
                and type(t.until) is int and type(t.observe) is bool, "bad approval")
        if t.service is not True or self.clock() >= t.until:
            raise PermissionError("no service")
        require(self.ticket is None or self.done is not None, "unfinished prior trial")
        self.seen.add(t.unit)
        self.ticket, self.done, self.offer = t, None, None

    def revoke(self):
        self.ticket = self.done = self.offer = None
        self.flush("withdrawn")

    def active(self):
        if self.policy is not None and self.ready and not self.policy.valid():
            self.flush("invalidated")
            self.ready = False
            self.meter["stopped"] += 1
        return self.ready

    def insert(self, key, card):
        if len(self.cache) == SIZE:
            self.drop(next(iter(self.cache)), "evicted")
        self.cache[key] = card
        self.meter["peak"] = max(self.meter["peak"], len(self.cache))

    def propose(self, t, context, streamed=None):
        self.valid(t)
        require(t.observe is True and self.mode in PREFETCH and legal(context), "no forecast permit")
        if self.done is not None:
            self.meter["late"] += 1
            return
        if self.offer is not None:
            require(self.offer[0] == context, "changed context")
            return
        if not self.active():
            return
        if self.mode == "F":
            method = context
        elif self.mode == "R":
            method = self.recent.get(context)
        elif self.mode == "S":
            method = streamed
        else:
            method = self.policy.read(context, self.mode)
        self.offer = (context, method)
        if method is None:
            self.meter["abstain"] += 1
            return
        key = Key(t.site, self.version, method)
        self.meter["offered"] += 1
        if key in self.cache:
            self.meter["already"] += 1
            return
        card = self.build(key, "spec")
        self.valid(t)
        if not self.active():
            self.meter["unused"] += 1
            return
        card.prepared = now()
        self.insert(key, card)

    def demand(self, t, ctx, key, version, values, requested):
        self.valid(t)
        require(legal(ctx) and key.site == t.site and key.version == self.version, "scope")
        payload = body(key, version, values)
        require(type(version) is int and all(type(x) is int for x in values), "strict values")
        identity = (t.unit, ctx, key, version, tuple(values))
        self.active()
        if self.done is not None:
            require(identity == self.done[0], "different retry")
            self.meter["replayed"] += 1
            return self.done[1]
        if self.offer is not None:
            old, guess = self.offer
            require(old == ctx, "context mismatch")
            if guess is not None:
                self.meter["right" if key.method == guess else "wrong"] += 1
        if self.generic is not None:
            card = self.generic
        elif key in self.cache:
            self.meter["hits"] += 1
            self.cache.move_to_end(key)
            card = self.cache[key]
        else:
            card = self.build(key, "demand")
            if self.mode != "D":
                self.insert(key, card)
        value = card.verify(key, payload)
        self.valid(t)
        if isinstance(card, Card) and card.prepared:
            self.meter["taken"] += 1
            self.meter["early"] += int(card.prepared < requested)
            card.prepared = 0
        if self.mode == "R" and t.observe:
            self.recent[ctx] = key.method
        self.meter["accepted"] += 1
        self.done = identity, value
        return value
