"""Replay a previously priced deployment with and without optional records."""
from io import BytesIO

from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, digest, fingerprint
from ..direct_flight_credit.replay import COMMON, update
from ..direct_flight_delay.route import SEEDS, GLOBAL, accumulate, synchronize
from ..direct_flight_stream.state import merge
from ..direct_flight_implicit.selection import inputs
from ..direct_flight_retry.policy import FIELDS, PRIMARY, path
from ..direct_flight_purchase.buy import buy
from ..direct_flight_visibility.view import Retained, Trace, INF
from ..direct_flight_visibility.experiment import buy_witness
from ..direct_flight_witness.price import Cell, encode as old_price, decode as old_read
from ..direct_flight_delta.codec import combine, indices
from ..direct_flight_bucket.bucket import WIDTH
from .codec import encode, decode, SUPPORT

VIEWS = ("local", "gate", "complete")
METHODS = ("local", "count_gate", "omit_gate", "count_complete", "omit_complete")
FIELDS_WIRE = ("up", "down", "aux_up", "aux_down", "nonempty", "records", "max_records",
               "max_block", "total", "net")
FIELDS_SCORE = ("net", "added_calls", "added_scans", "added_waits", "wire", "net_vs_local")


def sync(kind, seq, base, provisional, proposals, previous, reverse):
    """A frame carries both fields or is rejected before either is applied."""
    omit = kind.startswith("omit")
    peers = range(7, 0, -1) if reverse else range(1, 8)
    amounts = [0]*8
    active = seq % 12 != 0 and kind != "local"

    def link(mask, hints, lane):
        check(active or not hints, "expired price")
        if omit:
            msg = encode(seq, mask, hints)
            restored, prices = decode(seq, msg)
            extra = len(msg)-(2+WIDTH[indices(mask).bit_count()] if mask else 1)
            check(extra <= 6*len(hints) and bool(hints) == bool(extra), "per-message bound")
        else:
            body = SUPPORT.encode(seq, mask)
            suffix = old_price(hints) if active else b""
            msg, extra = body+suffix, len(suffix)
            restored, offset = SUPPORT.receive(seq, BytesIO(msg).read)
            check(len(msg)-offset == extra, "self-delimited support")
            prices = old_read(msg[offset:]) if active else {}
        check((restored, prices) == (mask, hints), "exact frame")
        amounts[lane] += len(msg)
        amounts[2+lane] += extra
        amounts[4] += bool(prices)
        amounts[5] += len(prices)
        amounts[6] = max(amounts[6], len(prices))
        amounts[7] = max(amounts[7], extra)
        return restored, prices

    totals = previous | proposals[0]
    up = [base ^ provisional[0]]+[None]*7
    for i in peers:
        up[i], prices = link(base ^ provisional[i], proposals[i], 0)
        for k, p in prices.items():
            totals[k] = min(totals.get(k, INF), p)
    new, _, *personal = combine(base, up)
    for i in peers:
        known = previous | proposals[i]
        lower = {k: v for k, v in totals.items() if v < known.get(k, INF)}
        answer, values = link(personal[i], lower, 1)
        check(provisional[i] ^ answer == new and known | values == totals, "endpoint state")
    return new, totals, amounts


def rollout(recorder, paid, retained, raw, reverse, clocks):
    direct = {v.batch: [] for v in recorder.direct}
    for v in recorder.direct:
        direct[v.batch].append(v)
    purchased = {e.q for e, x in zip(recorder.events, paid, strict=True) if x is not None}
    src = retained.source
    roster = {(retained.airport[u], retained.airport[v]): slot for (u, v), slot in src.roster.items()}
    earlier = dict(zip(FIELDS, raw, strict=True))
    budgets = {k: [0]*8 for k in METHODS}
    current = [src.initial]*8
    prices, baseline = {}, [0, 0]
    for j, batch in enumerate(recorder.rounds):
        if j % 48 == 0:
            day = batch[0][0].date
            cells = [Cell(roster) for _ in range(8)]
            previous = {k: {} for k in METHODS}
            seen, dirty = [{} for _ in range(8)], [set() for _ in range(8)]
            opening = published = current.copy()
        # The primary direct quote is known. Only earlier price records
        # and the recipient's own previous legs may influence a purchase.
        for e in direct.get(j, ()):
            slot = 3*src.roster[e.q.origin, e.q.dest]+e.q.profile
            local = cells[e.cell].price.get(slot, INF)
            prices[e.q] = tuple(min(local, previous[k].get(slot, INF)) for k in
                                ("local", "omit_gate", "omit_complete"))
        for i, (q, a, retry) in enumerate(batch):
            slot = 3*src.roster[q.origin, q.dest]+q.profile
            check(q.date == day and a == 1-((current[i] >> slot) & 1), "actual route and date")
            check(not (retry and q in purchased), "disjoint checks")
            facts = src.selected(q, a).facts
            if retry:
                facts = merge((facts, src.selected(q, 1-a).facts))
            current[i] = update(current[i], facts)
            accumulate(seen[i], dirty[i], facts)
            cells[i].add(retained.legs(q, a))
            if retry or q in purchased:
                cells[i].add(retained.legs(q, 1-a))
        if j % 4 != 3:
            continue
        seq = j//4+1
        target, u, d = synchronize(GLOBAL, opening, published, current, seen, dirty, reverse)
        baseline[0] += u
        baseline[1] += d
        for kind in reversed(METHODS) if reverse else METHODS:
            t = tick()
            old = previous[kind]
            proposals = [cell.proposals(old, kind.endswith("gate")) if seq % 12 and kind != "local"
                         else {} for cell in cells]
            value, previous[kind], stats = sync(kind, seq, published[0], current, proposals, old, reverse)
            clocks[kind] = [a+b for a, b in zip(clocks[kind], elapsed(t), strict=True)]
            check(value == target[0], "same support")
            for pos, n in enumerate(stats):
                if pos < 6:
                    budgets[kind][pos] += n
                else:
                    budgets[kind][pos] = max(budgets[kind][pos], n)
        for k in VIEWS[1:]:
            check(previous["count_"+k] == previous["omit_"+k], "same prices")
        published, current = target, target.copy()
        dirty = [set() for _ in range(8)]
    check(baseline == [earlier["up"], earlier["down"]] and len(recorder.rounds) == 576, "old wire")
    return prices, budgets


def perform(src, reverse, clocks, retry, purchase, prior):
    t = tick()
    retained = Retained(src, clocks.setdefault("replay", {}))
    cycles = {k: [0, 0] for k in METHODS}
    results = []
    for i, seed in enumerate(SEEDS):
        _, batches = inputs(src, seed)
        recorder = Trace(src)
        raw, _, _ = path(recorder, batches, 4, PRIMARY, reverse, recorder.trigger)
        check(raw == retry["panels"]["4"][i][PRIMARY], "old route")
        first, paid = buy(src, recorder.events, 10, "first")
        check(first == purchase["panels"][i]["prices"]["10"]["first"], "old purchases")
        prices, costs = rollout(recorder, paid, retained, raw, reverse, cycles)
        waiting = recorder.waiting | {e.batch for e, p in zip(recorder.events, paid, strict=True)
                                      if p is not None}
        old = prior["panels"][i]
        for j, view in enumerate(VIEWS):
            bill = 0 if not j else sum(costs["count_"+view][2:4])
            actual = buy_witness(src, recorder.direct, prices, j, waiting, bill, False)
            check(actual == old["views"][view], "same selected prices and witnesses")
            if j:
                counted, compact = costs["count_"+view], costs["omit_"+view]
                check(counted[2:4] == old["links"][j-1] and counted[4:7] == compact[4:7], "old charges")
                check(all(counted[l]-compact[l] >= 924 for l in (2, 3)), "minimal saving")
        for kind, row in costs.items():
            view = kind.split("_")[-1]
            row[1] += 14
            check([row[p]-row[p+2] for p in (0, 1)] == costs["local"][:2], "same support bytes")
            row.extend([COMMON+row[0]+row[1], 9000*old["views"][view][1]-row[2]-row[3]])
        results.append(costs)
    check(fingerprint(retained.tool) == src.expected and len(retained.cache) == prior["replay_calls"]
          and retained.scans == prior["replay_scans"], "same paid inputs")
    clocks["cycles"] = cycles
    clocks["rollout"] = elapsed(t)
    return dict(fields=list(FIELDS_WIRE), panels=results, replay_calls=len(retained.cache),
                replay_scans=retained.scans)


def summarize(observed, prior):
    results = {}
    for kind in METHODS:
        sessions = [row[kind] for row in observed["panels"]]
        view = kind.split("_")[-1]
        contrasts = []
        for row, old in zip(sessions, prior["panels"], strict=True):
            local = old["views"]["local"]
            selected = old["views"][view]
            diff = [selected[j]-local[j] for j in (1, 2, 3)]
            extra = row[2]+row[3]
            net = 9000*diff[0]-extra
            check(net == row[-1]-local[5], "relative net")
            contrasts.append([row[-1], *diff, extra, net])
        values = contrasts[1:]
        results[kind] = dict(total=list(map(sum, zip(*values, strict=True))), original=contrasts[0],
                             wins=sum(v[-1] > 0 for v in values), ties=sum(v[-1] == 0 for v in values),
                             worst=min(v[-1] for v in values), max_block=max(r[7] for r in sessions[1:]),
                             max_records=max(r[6] for r in sessions[1:]))
    return dict(fields=list(FIELDS_SCORE), methods=results)
