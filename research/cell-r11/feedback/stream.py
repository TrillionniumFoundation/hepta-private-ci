"""Independently reconstruct the two asynchronous mixed action traces."""
import gzip
import hashlib
import heapq
import json
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASYNC = HERE.parent / "async_guard"
sys.path.insert(0, str(ASYNC))
from replay import sources

MODES = ("reserve_mix", "naive_mix")
VIEWS = ("ttl", "settled", "adjacent", "both")


@dataclass(frozen=True)
class Ticket:
    scope: str
    i: int
    window: int
    status: str
    delta: int
    adjacent: int | None


def linked(raw):
    """Reveal only bit 6 of the *following* observation inside this audit window."""
    return [((v & 127) >> 6) for v in raw[1:]] + [None]


def next_bits(tag):
    seen = {}
    path = HERE.parent / "circuit" / (tag + ".json.gz")
    for group, key, windows in json.loads(gzip.decompress(path.read_bytes())):
        scope = json.dumps([tag, group, key], separators=(",", ":"))
        seen[scope] = [a for n, h, _, _ in windows for a in linked(bytes.fromhex(h)[n:])]
    return seen


def trace(series, bits, reserve):
    tickets = []
    digest = hashlib.sha256()
    for scope, points in series:
        digest.update((scope + "\n").encode())
        funds = [1] * 7
        queue = []
        for i, (p, y_next) in enumerate(zip(points, bits[scope], strict=True), 1):
            while queue and queue[0][0] <= i:
                _, _, w, credit = heapq.heappop(queue)
                funds[w] += credit
            w = p.w
            choice = p.proposed if funds[w] > 0 and len(queue) < 8 else p.base
            digest.update(bytes([w, choice]))
            assert y_next is None or y_next == p.y
            if choice == p.base:
                continue
            funds[w] -= int(reserve)
            h = hashlib.sha256(f"R11/{scope}/{i}".encode()).digest()
            kind = "never" if h[0] < 26 else "late" if h[0] < 52 else "timely"
            wait = 1 + h[1] % 24 if kind == "timely" else 32
            d = 1 if choice == p.y else -1
            known = d if kind == "timely" else -1
            heapq.heappush(queue, (i + wait, i, w, known + int(reserve)))
            indirect = None if y_next is None else (1 if y_next == choice else -1)
            tickets.append(Ticket(scope, i, w, kind, d, indirect))
    return tickets, digest.hexdigest()


def split(tickets, view):
    """See on-time truths, optionally trusted late truths or adjacent previous signs."""
    assert view in VIEWS
    observed, hidden = [], []
    for t in tickets:
        if t.status == "timely" or (view in ("settled", "both") and t.status == "late"):
            observed.append(t.delta)
        elif view in ("adjacent", "both") and t.adjacent is not None:
            observed.append(t.adjacent)
        else:
            hidden.append(t)
    return sum(observed), hidden


def summaries(tickets):
    out = {}
    for view in VIEWS:
        d, hidden = split(tickets, view)
        m = len(hidden)
        k = sum(t.delta == 1 for t in hidden)
        assert d - m + 2 * k == sum(t.delta for t in tickets)
        out[view] = dict(D=d, m=m, lower=d-m, upper=d+m, hindsight_K=k,
                         hindsight_net=d-m+2*k)
    return out


def collect():
    raw = (ASYNC / "results.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "cf49069070ecfabe575111808eaecdd535e102437a555747a4a0def4e0dc6c1b"
    ref = json.loads(raw)
    assert (ref["cap"], ref["deadline"]) == (8, 32)
    all_tickets = {key: [] for key in MODES}
    panels = {}
    for tag, series in sources():
        bits = next_bits(tag)
        panel = ref["panels"][tag]
        panels[tag] = {}
        for mode in MODES:
            tickets, h = trace(series, bits, mode == "reserve_mix")
            full = summaries(tickets)
            s = panel[mode]
            assert h == s["actions_sha256"]
            assert len(tickets) == s["disagree"]
            assert len({(t.scope, t.i) for t in tickets}) == len(tickets)
            assert full["ttl"]["hindsight_net"] == s["hits"] - panel["gate"]["hits"]
            assert full["ttl"]["lower"] == s["net_lower"]
            assert full["ttl"]["upper"] == s["net_upper"]
            assert full["ttl"]["m"] == s["expired"]
            assert full["settled"]["m"] == s["never"]
            all_tickets[mode].extend(tickets)
            panels[tag][mode] = full
    panels["all"] = {mode: summaries(ts) for mode, ts in all_tickets.items()}
    return panels, all_tickets


if __name__ == "__main__":
    for tag, panel in collect()[0].items():
        print(tag)
        for mode in MODES:
            print(mode, panel[mode])
