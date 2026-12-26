"""Fresh support state. Never initialize from an earlier route's observations."""
from ..direct_flight.run import labels
from ..direct_flight.simulator import check, digest, fingerprint, independent
from ..direct_flight_period.observed import OnDemand
from ..direct_flight_stream.online import refresh
from ..direct_flight_stream.state import INITIAL, DAYS, keys, schedule


def rotate(world):
    original = tuple(world.train), tuple(world.held)
    world.held = list(original[0][:64])
    world.train = list(original[0][64:]+original[1])
    check(len(world.held) == 64 and len(world.train) == 126
          and len(set(world.train+world.held)) == 190, "route exchange")
    return original


class Source(OnDemand):
    def __init__(self, world, reverse, clocks, paired, plan):
        self.world, self.clocks = world, clocks
        self.tool = world.fresh()
        self.expected = fingerprint(self.tool)
        self.roster = keys(world.held)
        states, self.setup = refresh(self.tool, world.train, self.roster, INITIAL, plan,
                                     reverse, clocks.setdefault("warm", {}))
        check(len(set(states)) == 1 and len(states) == 8, "warm-up consensus")
        self.initial = int.from_bytes(states[0], "little")
        self.cache = {}
        if paired:
            self.truth = {}
            for day in DAYS:
                for i, q in enumerate(schedule(world.held, day)):
                    raw = independent(world.records, q)
                    for arm in ((0, 1) if (i+reverse) % 2 == 0 else (1, 0)):
                        found = self.selected(q, arm)
                        check(found.signature == digest(raw[arm]) and
                              found.price == (raw[arm][0][0] if raw[arm] else None), "candidate join")
                    self.truth[q] = labels(raw)
            check(len(self.truth) == 4608, "request count")
