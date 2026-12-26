"""Simulator harness: physical reuse across replicas, no discount in a deployment."""
from dataclasses import dataclass

from ..direct_flight.simulator import check, digest, fingerprint, usable
from ..direct_flight_stream.online import invoke, refresh
from ..direct_flight_stream.state import INITIAL, keys, observe


@dataclass(frozen=True, slots=True)
class Observation:
    price: int | None
    facts: dict
    raw: int
    scans: int
    signature: str


class OnDemand:
    def __init__(self, world, old, reverse, clocks):
        self.world = world
        self.clocks = clocks
        self.tool = world.fresh()
        self.roster = keys(world.held)
        self.expected = old["online"]["state"]
        check(fingerprint(self.tool) == self.expected, "initial inventory")
        states, self.setup = refresh(self.tool, world.train, self.roster, INITIAL, old["plan"], reverse,
                                     clocks.setdefault("warm", {}))
        check(self.setup == old["online"]["setup"], "warm evidence")
        self.initial = int.from_bytes(states[0], "little")
        self.cache = {}

    def selected(self, q, action):
        if (q, action) not in self.cache:
            found, scans = invoke(self.tool, q, action, self.clocks)
            valid = usable(q, action, found)
            self.cache[q, action] = Observation(valid[0][0] if valid else None,
                                                observe(self.roster, q, action, found), len(found),
                                                scans, digest(valid))
        return self.cache[q, action]

    def accounting(self):
        check(fingerprint(self.tool) == self.expected and digest(self.world.records) == self.world.original,
              "unchanged simulator")
        return dict(calls=self.setup["calls"]+len(self.cache),
                    scans=self.setup["scans"]+sum(v.scans for v in self.cache.values()))


class Paired(OnDemand):
    def __init__(self, world, prior, reverse, clocks):
        from ..direct_flight.run import labels
        from ..direct_flight.simulator import independent
        from ..direct_flight_stream.state import DAYS, schedule

        super().__init__(world, prior, reverse, clocks)
        self.truth = {}
        for day in DAYS:
            for j, q in enumerate(schedule(world.held, day)):
                data = independent(world.records, q)
                for a in ((0, 1) if (j+reverse) % 2 == 0 else (1, 0)):
                    item = self.selected(q, a)
                    check(item.signature == digest(data[a])
                          and item.price == (data[a][0][0] if data[a] else None), "inventory join")
                self.truth[q] = labels(data)
        check(len(self.truth) == 4608, "paired roster")
