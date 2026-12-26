"""A fixed, dated table made exclusively from initialization responses."""
from collections import defaultdict
from struct import Struct

from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import (PROFILES, Request, check, digest, fingerprint, seconds)
from ..direct_flight_stream.online import invoke
from ..direct_flight_stream.state import INITIAL, leg_mask, observe

LEG = Struct("!BBIIBII")
INT = Struct("!I")
INF = 2**32-1


def valid(leg):
    u, v, start, end, mask, low, high = leg
    return (0 <= u < 20 and 0 <= v < 20 and u != v and 0 <= start < end < 86400 and
            1 <= mask <= 7 and 0 <= low < INF and 0 <= high < INF)


def pack(records):
    ordered = sorted(records)
    check(all(valid(r) for r in ordered), "leg fields")
    return INT.pack(len(ordered))+b"".join(LEG.pack(*v) for v in ordered)


def unpack(frame):
    check(len(frame) >= 4 and len(frame) == 4+LEG.size*INT.unpack_from(frame)[0], "leg size")
    records = list(LEG.iter_unpack(frame[4:]))
    check(records == sorted(set(records)) and all(valid(v) for v in records), "distinct legs")
    return set(records)


def table_pack(values):
    check(len(values) == 384 and all(0 <= v <= INF for v in values), "table")
    return INT.pack(len(values))+b"".join(INT.pack(v) for v in values)


def table_unpack(frame):
    check(len(frame) == 4+4*384 and INT.unpack_from(frame)[0] == 384, "table size")
    return tuple(v for v, in INT.iter_unpack(frame[4:]))


def join(legs, roster):
    start = defaultdict(list)
    for v in legs:
        start[v[0]].append(v)
    out = [INF]*384
    for u, j, _, end, mask, low, high in legs:
        for _, v, depart, _, m, a, b in start[j]:
            if u == v or depart < end+2700 or (u, v) not in roster:
                continue
            for profile, (cabin, party) in enumerate(PROFILES):
                if mask & m & (1 << profile):
                    value = party*(low+a if cabin == "economy" else high+b)
                    check(0 <= value < INF, "ticket overflow")
                    slot = 3*roster[u, v]+profile
                    out[slot] = min(out[slot], value)
    return tuple(out)


def pool(shards, roster, reverse):
    check(len(shards) == 8, "shards")
    records = set(shards[0])
    order = list(range(1, 8))
    if reverse:
        order.reverse()
    links = [None]*7
    for i in order:
        payload = pack(shards[i])
        recovered = unpack(payload)
        check(recovered == shards[i], "recovered")
        records.update(recovered)
        links[i-1] = [len(payload)]
    table = join(records, roster)
    result = [table]+[None]*7
    frame = table_pack(table)
    for i in order:
        result[i] = table_unpack(frame)
        ack = bytes([int(result[i] == table)])
        check(ack == b"\x01", "downlink receipt")
        links[i-1].extend([len(frame), len(ack)])
    wire = sum(map(sum, links))
    n = sum(len(shard) for shard in shards[1:])
    check(records == set.union(*shards) and wire == n*19+7*(4+4+384*4+1), "bytes and union")
    return result, dict(records=len(records), links=links, wire=wire)


def historical(source, reverse, clock):
    start = tick()
    tool = source.world.fresh()
    airport = {v: i for i, v in enumerate(source.world.codes)}
    roster = {(airport[u], airport[v]): j for (u, v), j in source.roster.items()}
    check(fingerprint(tool) == source.expected, "frozen initialization")
    shards, trace, scans = [set() for _ in range(8)], [], 0
    for j, (a, b) in enumerate(source.world.train):
        for u, v in ((a, b), (b, a)):
            q = Request(u, v, INITIAL, 0)
            found, count = invoke(tool, q, 1, clock)
            evidence = observe(source.roster, q, 1, found)
            scans += count
            trace.append([u, v, len(found), count, evidence])
            for row in found:
                for leg in row:
                    m = leg_mask(leg, INITIAL)
                    if not m:
                        continue
                    fields = (airport[leg.origin], airport[leg.destination],
                              seconds(leg.scheduled_departure_time_est),
                              seconds(leg.scheduled_arrival_time_est), m,
                              leg.prices["economy"], leg.prices["business"])
                    check(valid(fields), "projection")
                    shards[j % 8].add(fields)
    check(fingerprint(tool) == source.expected and digest(trace) == source.setup["digest"]
          and scans == source.setup["scans"] and len(trace) == 252, "same warm calls")
    clock["replay"] = elapsed(start)
    start = tick()
    private = [join(x, roster) for x in shards]
    clock["local"] = elapsed(start)
    start = tick()
    shared, billing = pool(shards, roster, reverse)
    clock["pool"] = elapsed(start)
    check(all(a <= b for local in private for a, b in zip(shared[0], local, strict=True)), "pool monotonic")
    meta = dict(calls=len(trace), scans=scans, counts=list(map(len, shards)),
                local_coverage=[384-t.count(INF) for t in private],
                shared_coverage=384-shared[0].count(INF), local=digest(private), shared=digest(shared[0]), **billing)
    return dict(local=private, pooled=shared), meta
