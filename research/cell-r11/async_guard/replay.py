"""Replay fixed actions. Future results are visible only to the scorer and scheduler."""
import collections
import gzip
import hashlib
import heapq
import importlib.util
import json

from core import CAP, TTL, HERE, sha
from ledger import Ledger

Point = collections.namedtuple("Point", "w base proposed immediate y")
MODES = ("gate", "unguarded", "immediate", "reserve12", "naive12", "reserve_mix", "naive_mix")


def sources():
    path = HERE.parent / "circuit"
    ref = HERE.parent / "native_stream/results.json"
    assert sha(ref) == "83865b994dd3bdbac60de9e8cf967e902fde98146ba74b4a7bdb84c9a921dda2"
    frozen = json.loads(ref.read_text())
    assert sha(path / "online.py") == frozen["online_sha256"]
    spec = importlib.util.spec_from_file_location("online", path / "online.py")
    online = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(online)
    for name, info in sorted(frozen["panels"].items()):
        blob = path / (name + ".json.gz")
        assert sha(blob) == info["inputs"][blob.name]
        series = []
        scores = [0] * 3
        for group, key, windows in json.loads(gzip.decompress(blob.read_bytes())):
            choices = []
            def record(raw, phase, votes, ctx, author, past, methods, final, wallet, gate, selected):
                choices.append((votes[gate], methods[author], final))
            list(online.policy(windows, recorder=record))
            labels = [(w, v >> 7) for w, (n, h, _, _) in enumerate(windows, 1)
                      for v in bytes.fromhex(h)[n:]]
            points = [Point(w, *a, y) for (w, y), a in zip(labels, choices, strict=True)]
            for j in range(3):
                scores[j] += sum(x[1 + j] == x.y for x in points)
            scope = json.dumps([name, group, key], separators=(",", ":"))
            series.append((scope, points))
        assert scores == [info["hits"][k] for k in ("gate", "inherited", "guard")]
        assert sum(len(p) for _, p in series) == info["counters"]["decisions"]
        assert len(set(s for s, _ in series)) == info["series"]
        yield name, series


def deliveries(scope, i, mode):
    if mode == "immediate":
        return [(0, "truth")]
    if mode.endswith("12"):
        return [(12, "truth")]
    # Common, label-independent schedule for the two mixed policies.
    h = hashlib.sha256(f"R11/{scope}/{i}".encode()).digest()
    if h[0] < 26:
        return [(TTL, "timeout")]
    delay = 40 if h[0] < 52 else 1 + h[1] % 24
    events = [(delay, "truth")]
    if delay >= TTL:
        events.append((TTL, "timeout"))
    if h[2] < 85:
        events.append((delay + 3, "repeat"))
    if h[3] < 16:
        events.append((delay + 5, "conflict"))
    return events


def replay(scope, data, mode, f, stat, transcript):
    plain = mode in ("gate", "unguarded")
    safe = not mode.startswith("naive")
    book = None if plain else Ledger(f, scope, safe)
    pnl = [0] * 7
    known = [0] * 7
    pending = [0] * 7
    choices, closed = {}, {}
    queue = []
    breached, exposed = set(), set()
    latest_receipt = 0
    stat["series"] += 1
    stat["windows"] += 6
    stat["points"] += len(data)
    transcript.update((scope + "\n").encode())

    def check(w):
        # Known includes -1 per timeout. Every still-open risk could also lose one.
        floor = 1 + known[w] - pending[w]
        assert floor <= 1 + pnl[w]
        assert book.free(w) == floor + (0 if safe else pending[w])
        assert book.live() == sum(pending) <= CAP
        if safe:
            assert floor >= 0
        if floor < 0:
            exposed.add(w)

    def flush(now, active_window):
        nonlocal latest_receipt
        while queue and queue[0][0] <= now:
            t, i, event = heapq.heappop(queue)
            p = data[i - 1]
            value = None if event == "timeout" else p.y ^ int(event == "conflict")
            status = book.receive(scope, i, p.w, t, value)
            if i in closed:
                expect = "late" if closed[i] == "expired" else (
                    "duplicate" if value == p.y else "conflict")
                assert status == expect
            else:
                assert event in ("truth", "timeout")
                assert status == ("expired" if event == "timeout" else "settled")
                closed[i] = status
                pending[p.w] -= 1
                if status == "expired":
                    known[p.w] -= 1
                else:
                    assert value == p.y
                    known[p.w] += int(choices[i] == value) - int(p.base == value)
                    stat["different_window"] += active_window != p.w
                    stat["out_of_order"] += i < latest_receipt
                    latest_receipt = max(latest_receipt, i)
            stat[status] += 1
            check(p.w)

    for i, p in enumerate(data, 1):
        w = p.w
        if plain:
            choice = p.base if mode == "gate" else p.proposed
        else:
            flush(i, w)
            choice, fresh = book.issue(scope, i, w, p.proposed, p.base)
            assert fresh
            allowance = 1 + known[w] - (pending[w] if safe else 0)
            permitted = allowance > 0 and sum(pending) < CAP
            assert choice == (p.proposed if permitted else p.base)
            if mode == "immediate":
                assert choice == p.immediate
            if choice != p.base:
                choices[i] = choice
                pending[w] += 1
                stat["peak"] = max(stat["peak"], sum(pending))
                schedule = deliveries(scope, i, mode)
                stat["never"] += len(schedule) == 1 and schedule[0][1] == "timeout"
                for delay, event in schedule:
                    heapq.heappush(queue, (i + delay, i, event))
            elif p.proposed != p.base:
                stat["cash_denied" if allowance <= 0 else "cap_denied"] += 1
        # Full labels are used here for offline scoring only, never passed to issue().
        pnl[w] += int(choice == p.y) - int(p.base == p.y)
        stat["hits"] += choice == p.y
        stat["disagree"] += choice != p.base
        stat["worst"] = min(stat["worst"], pnl[w])
        stat["bad_prefix"] += pnl[w] < -1
        if pnl[w] < -1:
            breached.add(w)
        transcript.update(bytes([w, choice]))
        if not plain:
            check(w)
            if mode == "immediate":
                flush(i, w)
    if not plain:
        flush(len(data) + TTL + 64, 6)
        assert not queue and not any(pending) and len(closed) == len(choices)
        assert book.db.execute("SELECT count(*) FROM ticket").fetchone()[0] == len(data)
        for w in range(1, 7):
            check(w)
        # Final partial-identification bounds with the expired labels hidden.
        lost = sum(state == "expired" for state in closed.values())
        lower = sum(known)
        assert lower <= sum(pnl) <= lower + 2 * lost
        stat["net_lower"] += lower
        stat["net_upper"] += lower + 2 * lost
        if safe:
            assert not breached and not exposed
        else:
            assert breached <= exposed
        book.db.close()
        stat["exposed_windows"] += len(exposed)
    stat["bad_windows"] += len(breached)


def combine(all_stats):
    merged = {}
    for mode in MODES:
        totals = collections.Counter()
        for stats in all_stats.values():
            for k, value in stats[mode].items():
                if k == "worst":
                    totals[k] = min(value, totals[k])
                elif k == "peak":
                    totals[k] = max(value, totals[k])
                elif k != "actions_sha256":
                    totals[k] += value
        merged[mode] = dict(totals)
    return merged


def run(f):
    panels = {}
    for panel, series in sources():
        print(panel, flush=True)
        panels[panel] = {}
        for mode in MODES:
            stat = collections.Counter()
            stamp = hashlib.sha256()
            for scope, points in series:
                replay(scope, points, mode, f, stat, stamp)
            if mode not in ("gate", "unguarded"):
                assert stat["settled"] + stat["expired"] == stat["disagree"]
                assert stat["disagree"] + stat["cash_denied"] + stat["cap_denied"] == (
                    panels[panel]["unguarded"]["disagree"])
            panels[panel][mode] = dict(stat, actions_sha256=stamp.hexdigest())
    totals = combine(panels)
    for mode in ("naive12", "naive_mix", "unguarded"):
        assert totals[mode]["bad_windows"] > 0
    for mode in ("reserve_mix", "naive_mix"):
        for key in ("different_window", "out_of_order", "never", "expired", "duplicate", "late", "conflict"):
            assert totals[mode][key] > 0
    return dict(panels=panels, totals=totals)
