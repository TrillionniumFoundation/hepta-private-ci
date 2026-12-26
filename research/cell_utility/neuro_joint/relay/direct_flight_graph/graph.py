"""Projection and composition without reading the underlying inventory."""
from dataclasses import dataclass

from ..direct_flight.gate import active, score
from ..direct_flight.simulator import PROFILES, check, seconds


@dataclass(order=True, frozen=True, slots=True)
class Edge:
    u: int
    v: int
    day: int
    begin: int
    end: int
    economy: int
    business: int
    mask: int

    def fields(self):
        return (self.u, self.v, self.day, self.begin, self.end,
                self.economy, self.business, self.mask)

    def valid(self):
        return (0 <= self.u < 20 and 0 <= self.v < 20 and self.u != self.v
                and 0 <= self.day < 3 and 0 <= self.begin < self.end < 86400
                and 0 <= self.economy < 2**32 and 0 <= self.business < 2**32
                and self.mask in {1, 3, 4, 5, 7})

    def fare(self, profile):
        cabin, party = PROFILES[profile]
        return party*(self.economy if cabin == "economy" else self.business)

    def rotated(self):
        return Edge((self.u+1) % 20, (self.v+1) % 20, *self.fields()[2:])


def project(leg, date, codes, dates):
    if leg.status != "available" or leg.origin == leg.destination:
        return None
    date = leg.date if leg.date is not None else date
    if date not in dates:
        return None
    begin, end = seconds(leg.scheduled_departure_time_est), seconds(leg.scheduled_arrival_time_est)
    if begin is None or end is None or begin >= end:
        return None
    mask = sum((leg.available_seats[cabin] >= n) << i for i, (cabin, n) in enumerate(PROFILES))
    if not mask:
        return None
    edge = Edge(codes.index(leg.origin), codes.index(leg.destination), dates.index(date), begin, end,
                leg.prices["economy"], leg.prices["business"], mask)
    check(edge.valid(), "projected edge")
    return edge


def index(u, v, day, profile):
    check(0 <= u < 20 and 0 <= v < 20 and u != v and 0 <= day < 3 and 0 <= profile < 3,
          "endpoint table index")
    return ((19*u + v - (v > u))*3 + day)*3 + profile


def position(q, codes, dates):
    return index(codes.index(q.origin), codes.index(q.dest), dates.index(q.date), q.profile)


N = 20*19*3*3


def support(edges):
    return {index(e.u, e.v, e.day, p) for e in edges for p in range(3) if e.mask & (1 << p)}


def minima(edges):
    direct, via, by = {}, {}, {}
    for e in edges:
        by.setdefault((e.u, e.day), []).append(e)
        for p in range(3):
            if e.mask & (1 << p):
                i, price = index(e.u, e.v, e.day, p), e.fare(p)
                direct[i] = min(direct.get(i, price), price)
    for e in edges:
        for f in by.get((e.v, e.day), ()):
            if e.u == f.v or f.begin-e.end < 2700:
                continue
            for p in range(3):
                if e.mask & f.mask & (1 << p):
                    i, price = index(e.u, f.v, e.day, p), e.fare(p)+f.fare(p)
                    via[i] = min(via.get(i, price), price)
    return direct, via


def transfer(i, pair, fallback):
    direct, via = pair
    if i not in direct:
        return 1 if i in via else fallback
    return int(i in via and via[i] < direct[i])


def tables(projected, requests, model, codes, dates):
    zero, all_indices = set(), set(range(N))
    ridge = {position(q, codes, dates) for q in requests
             if score(active(q, codes, dates), model["trained"]) > 0}
    out = dict(bitmap=all_indices-set(projected["A"][0]),
               rotated_bitmap=all_indices-set(projected["rotated"][0]))
    for key, mask in (("A", "full"), ("E", "removed"), ("D", "direct_train"),
                      ("rotated", "rotated")):
        for suffix, unknown in (("", all_indices), ("_D", zero), ("_ridge", ridge)):
            if suffix and key == "rotated":
                continue
            out[mask+suffix] = {i for i in range(N)
                                if transfer(i, projected[key], int(i in unknown))}
    diff = out["full"] ^ out["bitmap"]
    d, t = projected["A"]
    check(diff == {i for i in d.keys() & t.keys() if t[i] < d[i]}, "composition-only decisions")
    return out
