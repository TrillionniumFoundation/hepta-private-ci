"""All changes affect only one local in-memory synthetic service."""
from time import perf_counter_ns as now

from stream_owner import require
from ..consume.local import Key, Local, legal
from .index import Kernel, measured, reduce


class Search(Local):
    def __init__(self, mode, sites, source, rights, policy=None, clock=now):
        require(mode in tuple("GLUFRCBX"), "policy")
        self.rights, self.source = rights, source
        self.kernel = Kernel(source.n)
        super().__init__(mode, sites, policy=policy, clock=clock)

    def invalidate(self):
        self.flush("invalidated")
        self.ready = False
        self.rights.preview = self.rights.complete = False
        if self.policy is not None:
            self.policy.table = ()

    def observe(self):
        if self.mode == "U" and self.rights.complete is not True:
            self.invalidate()
        elif self.mode in "FRCBX" and self.rights.preview is not True:
            self.invalidate()
        return self.active()

    def check(self, key, kind):
        self.rights.check(kind)
        require(key.version == self.version and legal(key.site, self.sites), "wrong view")
        if kind != "warm":
            self.valid(self.ticket)
            require(key.site == self.ticket.site, "wrong site")
        if kind == "spec":
            require(self.ticket.observe is True, "unauthorized context")
            if not self.observe():
                raise PermissionError("inactive reader")

    def compute(self, key, kind, radius=None):
        return measured(self.kernel, self.source, key, lambda: self.check(key, kind),
                        self.meter, kind, radius)

    def build(self, key, origin):
        return self.compute(key, origin)

    def propose(self, t, context, streamed=None):
        self.valid(t)
        if not self.observe():
            self.meter["suppressed"] += 1
            return
        try:
            super().propose(t, context, streamed)
        except PermissionError:
            self.invalidate()
            self.meter["rejected"] += 1

    def demand(self, t, ctx, key, version, values, requested):
        self.valid(t)
        self.rights.check("direct")
        require(legal(ctx) and key.site == t.site and key.version == self.version, "scope")
        radius = reduce(key, version, values)
        signature = (t.unit, ctx, key, version, tuple(values))
        self.observe()
        if self.done is not None:
            require(signature == self.done[0], "retry conflict")
            self.meter["replayed"] += 1
            return self.done[1]
        if self.offer is not None:
            old, guess = self.offer
            require(old == ctx, "context mismatch")
            if guess is not None:
                self.meter["right" if key.method == guess else "wrong"] += 1
        card = self.cache.get(key)
        if card is not None:
            self.meter["hits"] += 1
            self.cache.move_to_end(key)
        elif self.mode == "L":
            card = self.compute(key, "lazy")
            self.insert(key, card)
        if card is None:
            answer = self.compute(key, "direct", radius)
        else:
            answer = int(card.data[radius])
            if card.prepared:
                self.meter["taken"] += 1
                self.meter["early"] += int(card.prepared < requested)
                card.prepared = 0
        self.valid(t)
        self.rights.check("direct")
        if t.observe and self.mode == "R":
            self.recent[ctx] = key.method
        self.meter["accepted"] += 1
        self.done = signature, answer
        return answer
