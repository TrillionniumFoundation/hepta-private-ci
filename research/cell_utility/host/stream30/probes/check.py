"""Audit each issued preview, observed scan and permitted confirmation in service order."""
from collections import Counter

from ..credit.ledger import learning
from ..switching.policy import forecast
from .worker import FLOOR_NS


def audit(events, statuses, proofs, mode):
    assert len(proofs) == len(statuses) and len(statuses) % 12 == 0
    # Include the demand-only control in exactly the same physical audit.
    if mode == "G":
        assert events is None and all(p == [0, None, 0] for p in proofs)
        assert all(label == "missing" for label in statuses)
        return {}, [[] for _ in range(len(statuses)//12)]
    versions, totals = [], Counter()
    known, loans = {}, {}
    pending = None
    n = 0
    for event in events:
        if event[0] == "boundary":
            assert pending is None and n % 12 == 0
            known, loans = {}, {}
            continue
        if event[0] == "receipt":
            assert pending and event[1] == learning(pending[0])
            if event[1]:
                known[pending[0]] = pending[1:]
            pending = None
            continue
        assert event[0] == "service" and pending is None
        i = n % 12
        if i == 0:
            assert not known and not loans
            sent = scanned = used = accepted = peak = forced = denied = timed = 0
        live = {j: x for j, x in known.items() if j != 8 or i == 11}
        previous = [(u, m) for _, (u, m, _) in sorted(live.items())]
        refunded = sum(taken for u, m, taken in live.values())
        held = sent - (refunded if mode in "TPA" else 0)
        entry, method = event[2], event[4]
        local = forecast("R", entry, previous)
        shared = forecast("Q", entry, previous)
        debt = sum(int(live[j][1] == r)-int(live[j][2]) if j in live else 1
                   for j, r in loans.items())
        assert debt <= 1
        if mode in "FTPA":
            assert 0 <= held <= 2
        if mode == "Z":
            offer = None
        elif mode in "FTPA" and held == 2:
            forced += int(local is not None)
            offer = None
        elif mode in "NA" or debt == 1:
            offer = local
        else:
            offer = shared
        if offer is not None and offer != local:
            loans[i] = local
        assert event[1][1] == (entry, offer)
        label = statuses[n]
        scan, room, refused = proofs[n]
        took = label == "taken"
        assert scan in (0, 1) and refused in (0, 1)
        assert bool(refused) == (room is not None and mode in "LPNA" and room < FLOOR_NS)
        assert not scan or room is not None and not refused
        assert offer is not None or (not scan and room is None and not took)
        assert not took or scan and offer == method
        assert not refused or label == "busy"
        timed += refused
        sent += int(offer is not None)
        scanned += scan
        used += int(took)
        accepted += int(took and learning(i))
        denied += int(took and not learning(i))
        worst = held+int(offer is not None)
        peak = max(peak, worst)
        assert 0 <= scanned-used <= worst
        if mode in "FTPA":
            assert worst <= 2
        totals["accepted_used"] += int(took and learning(i))
        totals["predicted_not_taken"] += int(offer == method and not took)
        totals["over_floor"] += int(room is not None and room >= FLOOR_NS)
        totals["checked"] += int(room is not None)
        if room is not None:
            totals["remaining"] += room
        if i == 11:
            versions.append([sent, scanned, used, accepted, peak, forced, denied, timed])
        pending = i, entry, method, took
        n += 1
    assert pending is None and n == len(statuses)
    return dict(totals), versions
