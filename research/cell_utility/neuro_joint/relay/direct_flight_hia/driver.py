"""Backend binding, shared host work, and exact checkpoints for every transition."""
from types import FunctionType

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import World, check, digest
from ..direct_flight_audit.audit import simulation
from ..direct_flight_audit.bitset import EVERY, LOCAL, MEMBER, Paths, SHARED, indices
from ..direct_flight_graph.wire import timed
from .kernel import FREEZE, Native, make_events, packed, unpacked


class Engine(Paths):
    def __init__(self, raw, call, clocks):
        super().__init__(raw)
        self.initial = tuple(self.shared)+(0,)*8
        self.native = Native(call, packed(self.initial)) if call is not None else None
        self.clocks = clocks
        self.history = []
        self.slots = self.choices = None

    def freeze(self, batch):
        self.slots = tuple(batch)
        if self.native is None:
            result = super().freeze(batch)
        else:
            frame = timed(self.clocks, "pack", FREEZE.pack, 0, *batch)
            check(timed(self.clocks, "invoke", self.native.invoke, frame) == 0, "freeze")
            choices = unpacked(self.native.buf[12288:])
            result = [bits | (((self.private[i] >> slot) & 1) << LOCAL)
                      for i, (slot, bits) in enumerate(zip(batch, choices, strict=True))]
        self.choices = tuple(result)
        return result

    def host_accounting(self, cell, recipients, facts):
        # The support array is updated by native code. Only private and wire work is here.
        actors = recipients & MEMBER[cell]
        for target, v in facts.items():
            if recipients & (1 << LOCAL):
                if v & 8:
                    self.private[cell] &= ~(7 << (3*target))
                self.private[cell] |= (v & 7) << (3*target)
            if not cell or not actors:
                continue
            previous = self.known[cell].setdefault(target, [0]*4)
            changed = 0
            for p in range(4):
                if v & (1 << p):
                    changed |= actors & ~previous[p]
                    previous[p] |= actors
            for s in indices(changed):
                self.uplink[s] += 2

    def count_downlink(self, before):
        counts = {}
        for start in range(0, 384, 3):
            changed = 0
            for i in range(start, start+3):
                changed |= before[i] ^ self.shared[i]
            for s in indices(changed):
                counts[s] = counts.get(s, 0)+1
        for s, n in counts.items():
            self.downlink[s] += min(2*n, 48)*7
        self.peak = max(self.peak, sum(map(len, self.known)))

    def finish_round(self, reports, reverse):
        records = []
        for c, recipients, facts in reversed(reports) if reverse else reports:
            direct = self.choices[c]
            arm = int(recipients != direct)
            check(recipients == (EVERY ^ direct if arm else direct), "actual recipients")
            records.extend((c, arm, i, v) for i, v in facts.items())
        if self.native is None:
            super().finish_round(reports, reverse)
        else:
            before = self.shared
            frame = timed(self.clocks, "pack", make_events, records)
            check(timed(self.clocks, "invoke", self.native.invoke, frame) == 0, "update")
            self.shared = timed(self.clocks, "unpack", unpacked, self.native.buf[:12288])
            for c, recipients, facts in reversed(reports) if reverse else reports:
                self.host_accounting(c, recipients, facts)
            self.count_downlink(before)
        self.history.append((self.slots, self.choices, tuple(records), tuple(self.shared), tuple(self.private)))


def online(repo, old, expected, entry, reverse):
    begin = tick()
    world = World(repo)
    check(old["plan"] == digest([old["source"], world.metadata()]), "inventory")
    times = dict(setup=elapsed(begin), gateway={})
    engines = []

    def factory(raw):
        engine = Engine(raw, entry, times["gateway"])
        engines.append(engine)
        return engine

    # Local globals copy changes one binding. The frozen simulation and imported module stay untouched.
    context = dict(simulation.__globals__, Paths=factory)
    run = FunctionType(simulation.__code__, context)
    result = run(world, old, reverse, times)
    check(result == expected and len(engines) == 1 and len(engines[0].history) == 576,
          "all selective replay quantities")
    times["total"] = elapsed(begin)
    return engines[0], times


def check_history(engine, reference):
    check(engine.initial == reference.initial and engine.history == reference.history,
          "all decisions, filtered observations, private states and shared transitions")
    prior = engine.initial[:384]
    private = (sum(1 << i for i, word in enumerate(prior) if word == SHARED),)*8
    for slots, choices, _, after, local in engine.history:
        expected = tuple(prior[slot] | (((private[j] >> slot) & 1) << LOCAL) for j, slot in enumerate(slots))
        check(len(choices) == len(slots) == 8 and choices == expected, "decisions consume prior state")
        prior, private = after, local
