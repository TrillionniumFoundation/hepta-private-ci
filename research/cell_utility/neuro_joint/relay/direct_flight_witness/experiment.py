from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, digest, fingerprint
from ..direct_flight_delay.route import SEEDS
from ..direct_flight_implicit.selection import inputs
from ..direct_flight_purchase.buy import buy
from ..direct_flight_retry.policy import path, PRIMARY
from ..direct_flight_visibility.view import Retained, Trace, INF
from ..direct_flight_visibility.experiment import visibility, buy_witness
from .price import Cell, publish

VIEWS = ("local", "gate", "complete", "full")
FIELDS = ("witnesses", "calls", "scans", "new_waits", "wire", "net", "trace")
LOSS = ("missed_witness", "missing_paid", "later_paid", "capped", "paired_match")


def compact(recorder, paid, retained, previous, reverse):
    direct = {e.batch: [] for e in recorder.direct}
    for event in recorder.direct:
        direct[event.batch].append(event)
    purchases = {e.q for e, v in zip(recorder.events, paid, strict=True) if v is not None}
    roster = {(retained.airport[a], retained.airport[b]): j for (a, b), j in retained.source.roster.items()}
    communication = [[0, 0] for _ in range(2)]
    table = {}
    for j, batch in enumerate(recorder.rounds):
        if j % 48 == 0:
            public = [{}, {}]
            cells = [Cell(roster) for _ in range(8)]
            day = batch[0][0].date
        for e in direct.get(j, []):
            slot = 3*retained.source.roster[e.q.origin, e.q.dest]+e.q.profile
            local = cells[e.cell].price.get(slot, INF)
            gate, complete = [min(local, index.get(slot, INF)) for index in public]
            full = previous[e.q][1]
            check(previous[e.q][0] == local and full <= complete <= gate <= local, "price ordering")
            table[e.q] = (local, gate, complete, full)
        for cell, (q, arm, retry) in zip(cells, batch, strict=True):
            check(q.date == day, "expiration")
            cell.add(retained.legs(q, arm))
            if retry or q in purchases:
                cell.add(retained.legs(q, 1-arm))
        if j % 4 == 3 and j % 48 != 47:
            for i, gate in enumerate((True, False)):
                public[i], up, down = publish(cells, public[i], gate, reverse)
                communication[i][0] += up
                communication[i][1] += down
    return table, communication


def compare(events, table, j):
    eligible, selected, used = set(), set(), set()
    for e in events:
        if table[e.q][j] < e.primary:
            eligible.add(e.q)
            if e.allowance not in used:
                used.add(e.allowance)
                selected.add(e.q)
    return eligible, selected


def perform(src, reverse, times, retry, purchase, prior, paired):
    t = tick()
    retained = Retained(src, times.setdefault("replay", {}))
    panels = []
    for i, seed in enumerate(SEEDS):
        _, batches = inputs(src, seed)
        recorder = Trace(src)
        raw, _, _ = path(recorder, batches, 4, PRIMARY, reverse, recorder.trigger)
        check(raw == retry["panels"]["4"][i][PRIMARY], "base")
        first, paid = buy(src, recorder.events, 10, "first")
        check(first == purchase["panels"][i]["prices"]["10"]["first"], "first check")
        old = prior["panels"][i]
        prev, _, info = visibility(recorder, paid, retained, reverse, False)
        check(all(old[k] == v for k, v in info.items()) and
              old["trace"] == digest([prev[e.q] for e in recorder.direct]), "visibility prior")
        start = tick()
        table, communication = compact(recorder, paid, retained, prev, reverse)
        times.setdefault("compact", []).append(elapsed(start))
        waiting = recorder.waiting | {e.batch for e, p in zip(recorder.events, paid, strict=True)
                                      if p is not None}
        row = dict(links=communication, trace=digest([table[e.q] for e in recorder.direct]),
                   views={}, differences={})
        full, bought = compare(recorder.direct, table, 3)
        billing = (0, sum(communication[0]), sum(communication[1]), info["up"]+info["down"])
        for j, key in enumerate(VIEWS):
            result = buy_witness(src, recorder.direct, table, j, waiting, billing[j], paired)
            if j in (0, 3):
                check(result == old["views"]["local" if j == 0 else "sync"], "anchor")
            eligible, selected = compare(recorder.direct, table, j)
            check(result[:2] == [len(eligible), len(selected)] and eligible <= full, "paid set")
            row["views"][key] = result
            row["differences"][key] = [len(full-eligible), len(bought-selected), len(selected-bought),
                                       len(eligible-selected), int(full == eligible and bought == selected)]
        panels.append(row)
    check(fingerprint(retained.tool) == src.expected and len(retained.cache) == prior["replay_calls"]
          and retained.scans == prior["replay_scans"], "same retained observations")
    times["rollout"] = elapsed(t)
    return dict(fields=list(FIELDS), loss=list(LOSS), seeds=list(SEEDS), panels=panels,
                replay_calls=len(retained.cache), replay_scans=retained.scans)


def summarize(observed):
    controls = {}
    for key in VIEWS:
        rows = [panel["views"][key] for panel in observed["panels"]]
        changes = [panel["differences"][key] for panel in observed["panels"]]
        total = [sum(v) for v in zip(*(row[:6] for row in rows[1:]), strict=True)]
        amounts = [sum(v) for v in zip(*changes[1:], strict=True)]
        diff = [p["views"][key][5]-p["views"]["local"][5] for p in observed["panels"][1:]]
        n, c, s, r, b, net = total
        check(net == 9000*c-b and c <= n, "pooled checks")
        controls[key] = dict(original=rows[0][:6], totals=total, above_local=sum(v > 0 for v in diff),
                             ties_local=diff.count(0), worst_vs_local=min(diff), no_switch=sum(v[1] == 0 for v in rows[1:]),
                             losses=amounts, old_losses=changes[0], fees=[9500*c-b, net, 8000*c-b])
    local, gate = controls["local"]["totals"], controls["gate"]["totals"]
    kept = controls["gate"]["losses"][-1] == 16 and controls["gate"]["old_losses"][-1] == 1
    return dict(views=controls, passed=gate[-1] > local[-1] and gate[1] > local[1], same_as_full=kept)
