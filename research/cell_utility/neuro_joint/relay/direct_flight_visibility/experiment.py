from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, digest, fingerprint
from ..direct_flight_delay.route import SEEDS
from ..direct_flight_implicit.selection import inputs
from ..direct_flight_purchase.buy import buy
from ..direct_flight_retry.policy import path, PRIMARY, FIELDS as BASE
from .view import Retained, Trace, minimum, synchronize

VIEWS = ("local", "sync", "prior")
COLUMNS = ("witnesses", "calls", "scans", "new_waits", "wire", "net", "trace")
REASONS = ("own", "after_sync", "before_sync", "future", "unobserved")


def visibility(recorder, paid, retained, reverse, paired):
    direct = {e.batch: [] for e in recorder.direct}
    for event in recorder.direct:
        direct[event.batch].append(event)
    bought = {e.q for e, v in zip(recorder.events, paid, strict=True) if v is not None}
    prices, hindsight = {}, {}
    spend = scans = up = down = 0
    for j, batch in enumerate(recorder.rounds):
        if j % 48 == 0:
            local = [set() for _ in range(8)]
            previous, union = set(), set()
            day = batch[0][0].date
            today = []
        # Observe only the legs already heard before this round.
        for e in direct.get(j, []):
            u, v, k = retained.airport[e.q.origin], retained.airport[e.q.dest], e.q.profile
            personal = local[e.cell]
            a = minimum(personal, u, v, k)
            b = minimum(personal | previous, u, v, k)
            c = minimum(union, u, v, k)
            check(c <= b <= a, "nested visibility")
            prices[e.q] = (a, b, c)
            today.append((e.q, u, v, k))
        for i, (q, arm, retry) in enumerate(batch):
            check(q.date == day and not (retry and q in bought), "calendar")
            for a in ((arm, 1-arm) if retry or q in bought else (arm,)):
                legs = retained.legs(q, a)
                local[i].update(legs)
                union.update(legs)
                spend += 1
                scans += retained.source.selected(q, a).scans
        if j % 4 == 3 and j % 48 != 47:
            previous, a, b = synchronize(local, previous, reverse)
            up += a
            down += b
        if paired and j % 48 == 47:
            for q, u, v, k in today:
                hindsight[q] = minimum(union, u, v, k)
                check(hindsight[q] <= prices[q][-1], "end of day")
    check(len(prices) == len(recorder.direct), "direct roster")
    check(up >= 1848 and down >= 1848 and (up-1848) % 19 == (down-1848) % 19 == 0, "wire length")
    return prices, hindsight, dict(up=up, down=down, calls=spend+252, scans=scans+retained.source.setup["scans"])


def buy_witness(src, events, prices, index, waiting, wire, paired):
    chosen, spent, delayed = [], set(), set()
    n = scans = 0
    for e in events:
        old = prices[e.q][index]
        if old >= e.primary:
            continue
        n += 1
        if e.allowance in spent:
            continue
        spent.add(e.allowance)
        found = src.selected(e.q, 1)
        check(found.price is not None and found.price <= old < e.primary, "verified lower price")
        if paired:
            check(src.truth[e.q] == [0, 1], "independent paired price")
        scans += found.scans
        delayed.add(e.batch)
        chosen.append([e.batch, e.cell, found.signature])
    check(len(chosen) == len(spent) <= 96, "one price right")
    return [n, len(chosen), scans, len(delayed-waiting), wire, len(chosen)*9000-wire, digest(chosen)]


def classify(src, events, prices, hindsight, expected):
    out = [0]*5
    for e in events:
        views = prices[e.q]+(hindsight[e.q],)
        truth = src.truth[e.q]
        if truth[0]:
            check(views[-1] >= e.primary, "already optimal")
            continue
        check(truth[1], "feasible direct loss")
        idx = next((j for j, v in enumerate(views) if v < e.primary), 4)
        out[idx] += 1
    check(sum(out) == expected, "exact residual count")
    return out


def perform(src, reverse, times, retry, purchase, prior, scores=None):
    t = tick()
    retained = Retained(src, times.setdefault("replay", {}))
    paired = scores is not None
    panels, classifications = [], []
    for i, seed in enumerate(SEEDS):
        _, batches = inputs(src, seed)
        recorder = Trace(src)
        raw, _, _ = path(recorder, batches, 4, PRIMARY, reverse, recorder.trigger)
        check(raw == retry["panels"]["4"][i][PRIMARY], "empty checks")
        first, paid = buy(src, recorder.events, 10, "first")
        check(first == purchase["panels"][i]["prices"]["10"]["first"], "prior paid direct checks")
        old = prior["panels"][i]
        check(old["event_path"] == digest([[e.batch, e.cell, vars(e.q), e.primary]
                                          for e in recorder.direct]), "direct prices")
        prices, hindsight, row = visibility(recorder, paid, retained, reverse, paired)
        waiting = recorder.waiting | {e.batch for e, p in zip(recorder.events, paid, strict=True)
                                     if p is not None}
        base = dict(zip(BASE, raw, strict=True))
        check(row["calls"] == old["base_calls"] and row["scans"] == old["base_scans"] and
              len(waiting) == old["base_rounds"] and base["wire"] == old["base_wire"], "same actual costs")
        row["trace"] = digest([prices[e.q] for e in recorder.direct])
        row["views"] = {}
        for j, key in enumerate(VIEWS):
            wire = row["up"]+row["down"] if key == "sync" else 0
            row["views"][key] = buy_witness(src, recorder.direct, prices, j, waiting, wire, paired)
        if paired:
            counts = classify(src, recorder.direct, prices, hindsight, scores["placements"][i]["available"])
            check(all(sum(counts[:j+1]) == row["views"][key][0] for j, key in enumerate(VIEWS)), "counts")
            classifications.append(counts)
        panels.append(row)
    check(fingerprint(retained.tool) == src.expected, "read only")
    times["rollout"] = elapsed(t)
    return dict(fields=list(COLUMNS), seeds=list(SEEDS), panels=panels,
                replay_calls=len(retained.cache), replay_scans=retained.scans), classifications


def summarize(observed, reasons):
    pooled = {}
    for key in VIEWS:
        rows = [panel["views"][key] for panel in observed["panels"]]
        total = [sum(v) for v in zip(*(row[:6] for row in rows[1:]), strict=True)]
        n, c, s, r, b, net = total
        check(net == 9000*c-b and c <= n, "pooled checks")
        pooled[key] = dict(original=rows[0][:6], totals=total, wins=sum(v[5] > 0 for v in rows[1:]),
                           worst=min(row[5] for row in rows[1:]), fees=[9500*c-b, net, 8000*c-b])
    local, sync = pooled["local"]["totals"], pooled["sync"]["totals"]
    return dict(reasons=list(REASONS), placements=reasons,
                totals=[sum(v) for v in zip(*reasons[1:], strict=True)], views=pooled,
                local_pass=local[-1] > 0, sync_pass=sync[-1] > max(0, local[-1]))
