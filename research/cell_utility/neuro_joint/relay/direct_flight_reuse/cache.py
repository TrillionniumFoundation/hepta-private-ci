"""A local projected-answer cache for immutable, public search snapshots."""
from dataclasses import dataclass
from struct import Struct

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import Request, check, digest, usable
from ..direct_flight_graph.wire import timed
from ..direct_flight_stream.online import invoke
from ..direct_flight_stream.state import observe

MODES = ("none", "audit", "independent", "shared", "half")
KEY = Struct("!32s10sBBBB")
HEAD = Struct("!BIIB")
PRICE = Struct("!i32s")
ROLES = ("primary", "auditor")


@dataclass(frozen=True, slots=True)
class Answer:
    price: int | None
    signature: str
    raw: int
    scans: int
    facts: dict


def price(q, arm, found):
    valid = usable(q, arm, found)
    return valid[0][0] if valid else None, digest(valid)


def project(code, q, arm, found, scans, all_profiles):
    facts = observe(code, q, arm, found)
    if not all_profiles:
        return Answer(*price(q, arm, found), len(found), scans, facts)
    values = [price(Request(q.origin, q.dest, q.date, i), arm, found) for i in range(3)]
    return values, facts


def pack(role, raw, scans, values, facts):
    check(len(values) == 3 and all(p is None or 0 <= p < 2**31 for p, _ in values), "fare range")
    return (HEAD.pack(role, raw, scans, len(facts))
            + b"".join(PRICE.pack(-1 if p is None else p, bytes.fromhex(sig)) for p, sig in values)
            + b"".join(bytes(pair) for pair in sorted(facts.items())))


def unpack(record, profile):
    check(0 <= profile < 3 and len(record) >= HEAD.size, "profile header")
    role, raw, scans, n = HEAD.unpack_from(record)
    end = HEAD.size+3*PRICE.size
    check(role in (0, 1) and len(record) == end+2*n, "projection length")
    p, sig = PRICE.unpack_from(record, HEAD.size+profile*PRICE.size)
    data = list(zip(record[end::2], record[end+1::2], strict=True))
    facts = dict(data)
    check(sorted(facts.items()) == data and p >= -1, "projection")
    return role, Answer(None if p == -1 else p, sig.hex(), raw, scans, facts)


class Cache:
    def __init__(self, mode, codes):
        check(mode in MODES, "mode")
        self.mode, self.codes = mode, {c: i for i, c in enumerate(codes)}
        self.stores, self.tag = ({}, {}), None
        self.stats = dict(peak=0, peak_records=0, inserted_bytes=0, hit_bytes=0,
                          segments=0, dropped=0, cold_bytes=0)
        self.roles = [dict(logical=0, misses=0, scans=0, own=0, other=0) for _ in ROLES]
        self.occupied = 0

    def advance(self, version, date, block):
        tag = (bytes.fromhex(version), date.encode(), int(self.mode == "half" and block >= 24))
        check(len(tag[0]) == 32 and len(tag[1]) == 10, "cache context")
        if tag == self.tag:
            return False
        self.stats["dropped"] += sum(map(len, self.stores))
        for store in self.stores:
            store.clear()
        self.tag, self.occupied = tag, 0
        self.stats["segments"] += 1
        return True

    def key(self, q, arm):
        check(self.tag is not None and q.date.encode() == self.tag[1] and arm in (0, 1), "key context")
        return KEY.pack(*self.tag, self.codes[q.origin], self.codes[q.dest], arm)

    def read(self, role, key):
        if self.mode == "none" or (self.mode == "audit" and role == 0):
            return None, None
        store = self.stores[role if self.mode == "independent" else 0]
        return store, store.get(key)

    def lookup(self, role, key, q, arm, tool, code, clocks):
        start = tick()
        check(key == self.key(q, arm), "selected action key")
        store, record = self.read(role, key)
        stat = self.roles[role]
        stat["logical"] += 1
        tm = clocks.setdefault("lookup", [0, 0])
        d = elapsed(start)
        tm[0] += d[0]
        tm[1] += d[1]
        if record is None:
            found, scans = invoke(tool, q, arm, clocks)
            stat["misses"] += 1
            stat["scans"] += scans
            data = timed(clocks, "projection", project, code, q, arm, found, scans, store is not None)
            if store is None:
                return data
            prices, facts = data
            record = timed(clocks, "pack", pack, role, len(found), scans, prices, facts)
            store[key] = record
            size = len(key)+len(record)
            self.occupied += size
            self.stats["inserted_bytes"] += size
            if not self.stats["cold_bytes"]:
                self.stats["cold_bytes"] = size
            self.stats["peak"] = max(self.stats["peak"], self.occupied)
            self.stats["peak_records"] = max(self.stats["peak_records"], sum(map(len, self.stores)))
            return timed(clocks, "decode", unpack, record, q.profile)[1]
        source, result = timed(clocks, "decode", unpack, record, q.profile)
        stat["own" if source == role else "other"] += 1
        self.stats["hit_bytes"] += len(key)+len(record)
        return result
