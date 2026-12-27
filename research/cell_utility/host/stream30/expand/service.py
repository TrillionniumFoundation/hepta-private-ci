"""Per-batch references point only into one immutable, pinned schedule."""
from time import perf_counter_ns as now, process_time_ns as cpu
from dataclasses import dataclass

from stream_owner import require
from ..connection.public import DIRECT, CONNECTION
from ..reuse.service import fetch, count_only
from ..connection.archive import key_of

MAX_RESULTS = 8


def locations(bank, key):
    method, origin, target, day = key
    for i, leg in enumerate(bank):
        if leg["origin"] != origin or leg["dates"].get(day, {}).get("status") != "available":
            continue
        if method == DIRECT:
            if leg["destination"] == target:
                yield (i,)
            continue
        clock = leg["scheduled_arrival_time_est"]
        then = "2024-05-"+str(int(day[-2:])+1) if "+1" in clock else day
        for j, onward in enumerate(bank):
            if (onward["origin"] == leg["destination"] and onward["destination"] == target
                    and onward["scheduled_departure_time_est"] >= clock and
                    onward["dates"].get(then, {}).get("status") == "available"):
                yield (i, j)


def compact(bank, key):
    refs, count = [], 0
    for pointer in locations(bank, key):
        count += 1
        if count <= MAX_RESULTS:
            refs.append(pointer)
        elif count == MAX_RESULTS+1:
            refs = None
    return count, refs


def build(bank, key, refs):
    origin_day = key[3]

    def row(i, day, stamped):
        f = bank[i]
        d = f["dates"][day]
        return dict(flight_number=f["flight_number"], origin=f["origin"], destination=f["destination"],
                    scheduled_departure_time_est=f["scheduled_departure_time_est"],
                    scheduled_arrival_time_est=f["scheduled_arrival_time_est"], status=d["status"],
                    prices=d["prices"], available_seats=d["available_seats"], date=day if stamped else None)

    out = []
    for pointer in refs:
        if len(pointer) == 1:
            out.append(row(pointer[0], origin_day, False))
        else:
            a = row(pointer[0], origin_day, True)
            t = a["scheduled_arrival_time_est"]
            day = "2024-05-"+str(int(origin_day[-2:])+1) if "+1" in t else origin_day
            out.append([a, row(pointer[1], day, True)])
    return out


@dataclass(frozen=True)
class Approval:
    ticket: int
    stage: int
    version: int
    expires: int
    normal: bool
    eager: bool
    retain: bool
    details: bool
    review: bool


class Service:
    def __init__(self, engine, schedule, clock=now):
        self.engine, self.db = engine, schedule
        self.bank = tuple(schedule.values())
        self.clock, self.last = clock, 0
        self.drop()

    def drop(self):
        self.approval, self.entries, self.snapshot = None, None, None

    def valid(self, lease):
        return (lease.normal and lease.review and self.clock() < lease.expires
                and self.approval == lease and self.snapshot is self.bank)

    def verify(self, lease):
        if not self.valid(lease):
            self.drop()
            raise PermissionError("inactive approval")

    def request(self, lease, batch, rules):
        require(lease.ticket > self.last, "new ticket")
        self.drop()
        self.last = lease.ticket
        self.approval, self.snapshot = lease, self.bank
        self.verify(lease)
        require(len(batch) == len(rules) > 0, "one rule per position")
        out, self.entries = [], []
        refs_count = legs = spills = stored = early = work = 0
        for key, method in zip(batch, rules, strict=True):
            require(key[0] in (DIRECT, CONNECTION) and key_of(dict(arguments=dict(
                    origin=key[1], destination=key[2], date=key[3]))) == key[1:], "authorized route")
            require(method in {"D", "L", "S", "I", "O", "R"}, "method")
            if not lease.retain or not lease.eager and method in "DLS":
                method = "R"
            start = cpu()
            held = complete = None
            if method in "DLS":
                full = (build(self.bank, key, locations(self.bank, key)) if method == "L"
                        else fetch(self.engine, self.db, "full", key))
                count = len(full)
                if method == "S":
                    held = full
                    stored += count
                else:
                    complete = full
                early += 1
            elif method == "I":
                count, held = compact(self.bank, key)
                if held is None:
                    spills += 1
                else:
                    refs_count += count
                    legs += sum(map(len, held))
            else:
                count = count_only(self.db, key)
            work += cpu()-start
            out.append([count, complete])
            self.entries.append((key, count, method, held))
        self.verify(lease)
        pending = any(n and rule not in 'DL' for _, n, rule, _ in self.entries)
        if not pending:
            self.drop()
        return out, pending, [early, stored, refs_count, legs, spills, work]

    def more(self, lease, wanted):
        self.verify(lease)
        try:
            if not lease.details:
                raise PermissionError("no detail approval")
            require(list(sorted(set(wanted))) == wanted, "one supplement per batch")
            extra, expanded, work, output = 0, 0, 0, []
            for i in wanted:
                require(type(i) is int and 0 <= i < len(self.entries), "position")
                key, count, rule, held = self.entries[i]
                require(count and rule not in "DL", "only missing positive records")
                start = cpu()
                if rule == "S":
                    rows = held
                elif rule == "I" and held is not None:
                    rows = build(self.bank, key, held)
                    expanded += 1
                elif rule == "O":
                    rows = fetch(self.engine, self.db, "full", key)
                    extra += 1
                else:
                    rows = build(self.bank, key, locations(self.bank, key))
                    extra += 1
                work += cpu()-start
                require(len(rows) == count, "immutable result")
                output.append([i, rows])
            self.verify(lease)
            return output, [extra, expanded, work]
        finally:
            self.drop()
