"""Current-ticket checks. All aligned meters are read after service, never by the predictor."""
from collections import Counter

from ..credit.ledger import learning
from ..switching.policy import forecast
from ..probes.worker import FLOOR_NS


def audit(events, labels, proofs, code, windows):
    mode = code[0]
    # Deliberately spell out the fixed script independently of the listener.
    script = ((3, 5, 12), (3, 12, 5), (5, 3, 12), (5, 12, 3),
              (12, 3, 5), (12, 5, 3))[int(code[1])]
    assert len(proofs) == len(windows) == len(labels) and len(labels) % 12 == 0
    by_time = {k: [0]*10 for k in (3, 5, 12)}
    rows = []
    for j, (start, due, until, checked, verdict) in enumerate(windows):
        ms = script[(j % 6)//2]
        assert start < due < until and due-start == ms*1_000_000
        repeat = j % 12 >= 6
        eligible = repeat and mode not in "GZ"
        if eligible and mode in "HODNFV":
            assert start <= checked < until
            rule = (ms != 3 if mode in "FV" else due-checked >= FLOOR_NS)
            assert verdict is rule
            if proofs[j][1] is not None:
                assert proofs[j][1] <= due-checked
        else:
            assert checked is None and verdict is None
        rows.append((eligible and verdict is not False, by_time[ms], due, checked))
    if mode == "G":
        assert events is None and all(p == [0, None, 0] for p in proofs)
        assert all(label == "missing" for label in labels)
        return {}
    versions, out = [], Counter()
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
        live = {k: d for k, d in known.items() if k != 8 or i == 11}
        history = [(u, m) for _, (u, m, _) in sorted(live.items())]
        credit = sum(taken for u, m, taken in live.values())
        limited = mode in "PHFAD"
        held = sent - (credit if limited else 0)
        entry, method = event[2], event[4]
        local = forecast("R", entry, history)
        shared = forecast("Q", entry, history)
        debt = sum(int(live[j][1] == r)-int(live[j][2]) if j in live else 1
                   for j, r in loans.items())
        assert debt <= 1 and (not limited or 0 <= held <= 2)
        ok, group, due, stamp = rows[n]
        if not ok:
            offer = None
        elif limited and held == 2:
            forced += 1
            offer = None
        elif mode in "ADN" or debt == 1:
            offer = local
        else:
            offer = shared
        if offer is not None and offer != local:
            loans[i] = local
        assert event[1][1] == (entry, offer)
        label = labels[n]
        scan, room, refused = proofs[n]
        took = label == "taken"
        assert scan in (0, 1) and refused in (0, 1)
        assert bool(refused) == (room is not None and room < FLOOR_NS)
        assert not scan or room is not None and not refused
        assert offer is not None or (not scan and room is None and not took)
        assert not took or scan and offer == method
        assert not refused or label == "busy"
        if i >= 6:
            for col, value in enumerate((ok, offer is not None, offer == method, refused,
                                         scan, took, took and learning(i), stamp is not None,
                                         due-stamp if stamp is not None else 0, room is not None)):
                group[col] += int(value)
        timed += refused
        sent += int(offer is not None)
        scanned += scan
        used += int(took)
        accepted += int(took and learning(i))
        denied += int(took and not learning(i))
        worst = held+int(offer is not None)
        peak = max(peak, worst)
        assert 0 <= scanned-used <= worst
        if limited:
            assert worst <= 2
        out["accepted_used"] += int(took and learning(i))
        out["predicted_not_taken"] += int(offer == method and not took)
        out["checked"] += int(room is not None)
        if i == 11:
            versions.append([sent, scanned, used, accepted, peak, forced, denied, timed])
        pending = i, entry, method, took
        n += 1
    assert pending is None and n == len(labels)
    return dict(out, versions=versions, window=list(by_time.values()))
