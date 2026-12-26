"""Each candidate starts from the actual published morning state."""
from dataclasses import dataclass
from struct import Struct

from ..direct_flight.simulator import check, digest
from ..direct_flight_credit.replay import update
from ..direct_flight_delay.route import GLOBAL, USERS, accumulate, synchronize
from .policy import ORDER

PRICE = Struct("!iB")


@dataclass(frozen=True, slots=True)
class Day:
    end: tuple
    actions: bytes
    receipts: tuple
    wire: int
    reports: int
    count: int
    scans: int
    trace: str


def round_schedule(tasks, order, roster):
    out = []
    for r, indices in enumerate(order):
        batch = []
        for i in indices:
            q = tasks[8*r+i]
            batch.append((q, 3*roster[q.origin, q.dest]+q.profile, i))
        out.append(batch)
    return out


def deploy(source, start, batches, k, reverse):
    current = list(start)
    published = list(start)
    pending = [set() for _ in USERS]
    seen = [{} for _ in USERS]
    wire, count, scans = 0, 0, 0
    messages = [bytearray() for _ in USERS]
    actions, receipts, trace = bytearray(), [], []
    for step, batch in enumerate(batches):
        arms = [1 ^ ((current[i] >> slot) & 1) for i, (_, slot, _) in enumerate(batch)]
        ordered, row, details = [0]*8, [None]*8, [None]*8
        for cell, (q, _, ix) in enumerate(batch):
            a = arms[cell]
            observed = source.selected(q, a)
            ordered[ix] = a
            row[ix] = observed
            count += observed.price is not None
            scans += observed.scans
            facts = observed.facts
            if cell:
                packet = messages[cell]
                packet.extend(PRICE.pack(-1 if observed.price is None else observed.price, len(facts)))
                for key, val in sorted(facts.items()):
                    packet.extend((key, val))
            current[cell] = update(current[cell], facts)
            if k:
                accumulate(seen[cell], pending[cell], facts)
            details[ix] = [a, observed.signature, observed.raw, observed.scans, facts]
        if k and (step+1) % k == 0:
            published, up, down = synchronize(GLOBAL, start, published, current, seen, pending, reverse)
            current = published.copy()
            pending = [set() for _ in USERS]
            wire += 70+up+down
        trace.append([details, digest(current)])
        actions.extend(ordered)
        receipts.extend(row)
    check(len(receipts) == len(actions) == 384 and (not k or len(set(current)) == 1), "day end")
    return Day(tuple(current), bytes(actions), tuple(receipts), wire,
               35+sum(map(len, messages[1:])), count, scans, digest(trace))


def verified(report, chosen):
    base = report[1]
    wins = {k: 0 for k in ORDER}
    extra = sweeps = unresolved = 0
    for j in range(384):
        arms = {d.actions[j]: d.receipts[j] for d in report.values()}
        if len(arms) == 1:
            unresolved += base.receipts[j].price is not None
            continue
        extra += 1
        sweeps += arms[1-report[chosen].actions[j]].scans
        best = min((v.price for v in arms.values() if v.price is not None), default=None)
        if best is not None:
            for k, candidate in report.items():
                wins[k] += candidate.receipts[j].price == best
    return ({k: (wins[k]-wins[1])*10000-(report[k].wire-base.wire) for k in ORDER},
            extra, sweeps, unresolved)
