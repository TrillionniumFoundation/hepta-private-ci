from struct import Struct

from ..direct_flight.simulator import PROFILES, check, digest, seconds, usable
from ..direct_flight_stream.online import invoke
from ..direct_flight_stream.state import leg_mask, observe
from ..direct_flight_fare.history import INF, LEG, valid, join
from ..direct_flight_fare.decision import Both

COUNT = Struct("!H")


def send(legs):
    check(len(legs) < 65536 and all(valid(v) for v in legs), "frame fields")
    return COUNT.pack(len(legs))+b"".join(LEG.pack(*v) for v in sorted(legs))


def receive(frame):
    check(len(frame) >= 2 and len(frame) == 2+19*COUNT.unpack_from(frame)[0], "frame length")
    legs = list(LEG.iter_unpack(frame[2:]))
    check(legs == sorted(set(legs)) and all(valid(v) for v in legs), "frame content")
    return set(legs)


def synchronize(local, previous, reverse):
    peers = range(7, 0, -1) if reverse else range(1, 8)
    union = local[0] | previous
    uploads, down = {}, {}
    for i in peers:
        frame = send(local[i]-previous)
        uploads[i] = len(frame)
        union.update(receive(frame))
    for i in peers:
        frame = send(union-(local[i] | previous))
        down[i] = len(frame)
        check(receive(frame) | local[i] | previous == union, "restored union")
    check(union == set.union(*local), "full projection")
    return union, sum(uploads.values()), sum(down.values())


def minimum(legs, u, v, profile):
    check(0 <= profile < 3 and u != v, "profile")
    cabin, party = PROFILES[profile]
    bit = 1 << profile
    k = 5 if cabin == "economy" else 6
    a = [x for x in legs if x[0] == u and x[1] != v and x[4] & bit]
    b = [x for x in legs if x[1] == v and x[0] != u and x[4] & bit]
    result = min((party*(x[k]+y[k]) for x in a for y in b if x[1] == y[0]
                  and y[2]-x[3] >= 2700), default=INF)
    check(result == INF or 0 <= result < INF, "price range")
    if result != INF:
        check(result == join(legs, {(u, v): 0})[profile], "independent projection")
    return result


class Retained:
    """The physical audit replays old paid calls to inspect their returned legs."""
    def __init__(self, source, clocks):
        self.source = source
        self.airport = {v: i for i, v in enumerate(source.world.codes)}
        self.tool = source.world.fresh()
        self.cache = {}
        self.scans = 0
        self.clocks = clocks

    def legs(self, q, a):
        if (q, a) not in self.cache:
            item = self.source.selected(q, a)
            found, scans = invoke(self.tool, q, a, self.clocks)
            check(scans == item.scans and len(found) == item.raw and
                  digest(usable(q, a, found)) == item.signature and
                  observe(self.source.roster, q, a, found) == item.facts, "repeated paid call")
            self.scans += scans
            result = set()
            for row in found:
                for leg in (row if a else (row,)):
                    m = leg_mask(leg, q.date)
                    if m:
                        record = (self.airport[leg.origin], self.airport[leg.destination],
                                  seconds(leg.scheduled_departure_time_est),
                                  seconds(leg.scheduled_arrival_time_est), m,
                                  leg.prices["economy"], leg.prices["business"])
                        check(valid(record), "leg")
                        result.add(record)
            self.cache[q, a] = result
        return self.cache[q, a]


class Trace(Both):
    def __init__(self, source):
        super().__init__(source)
        self.rounds = []

    def trigger(self, rule, triples, profiles, arms, valid):
        retry = super().trigger(rule, triples, profiles, arms, valid)
        self.rounds.append([(q, a, retry[i]) for i, (q, a, _) in enumerate(self.calls[-8:])])
        return retry
