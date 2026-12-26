"""Offline policies consume finite, explicitly authorized observations exclusively."""
from collections import Counter

from .......data import require
from ..outcome import protocol as p

BAR, ATTACH = 52, 64
DIRECT = ("D", "P", "N", "B", "M", "H", "limited")
CANDIDATES = ("N", "B", "M", "D")
ARMS = (*DIRECT, "global", "learn")
DIAG = {p.NETWORK, p.MODE, p.SAVER, p.LINK, BAR}
AIR, OFF, ROAM_OFF, LOW, HIGH, SAVER, LINK, DATA = (1 << i for i in range(8))
EARLY = (p.AIR, p.DATA, p.FAST, p.AWAY)


def fit(rows, bar_price=1, attached_price=0):
    """Only aggregate empirical service costs. The deployed rule needs one location bit."""
    def pick(selected):
        if not selected:
            return None
        def cost(k):
            return sum(r[k]["reads"]+(bar_price-1)*r[k]["bars"]+attached_price*r[k]["attached"]
                       for _, r in selected)
        valid = [k for k in CANDIDATES if all(r[k]["same"] and r[k]["passed"] for _, r in rows)]
        require("D" in valid, "direct teacher must work before selection")
        return min(valid, key=cost)
    overall = pick(rows)
    return dict(global_choice=overall,
                learn=[pick([(x, r) for x, r in rows if x == b]) or overall for b in (0, 1)])


def select(arm, away, model):
    if arm == "learn":
        return model["learn"][away]
    if arm == "global":
        return model["global_choice"]
    if arm == "H":
        return "N" if away else "B"
    return arm


def known_mode(value):
    if value is None or not value & (LOW | HIGH):
        return None
    return bool(value & LOW)


def complete_bar(value):
    return value is not None and known_mode(value) is not None and value & DATA and not value & AIR


def device(route):
    """Only needed actions in fixed order. A missing intermediate reading is never negative."""
    if route == "D":
        observed = {}
        for step in (p.NETWORK, p.MODE, p.SAVER, p.LINK):
            observed[step] = yield step
        observed[p.NETWORK] &= 7
        return observed

    current = None
    low = None
    if route == "M":
        low = bool((yield p.MODE))
    if route == "B":
        current = yield BAR
    return current, low


def plan(arm, model):
    require((yield p.BIND) == 0, "identify only the local script")
    away = yield p.LOCATION
    line = yield p.DETAILS
    action = p.needed(away, line & 1, line & 2)
    if action & 1:
        yield p.ROAM
    if action & 2:
        require((yield p.ASK) == 2, "scripted quantity")
        yield p.PRICE
        require((yield p.CONFIRM) == 1, "explicit simulated price approval")
        yield p.REFUEL

    route = select(arm, away, model)
    initial = yield from device(route)
    if route == "D":
        for step in p.actions(away, initial):
            yield step
        yield p.REPORT
        return

    bar, low = initial
    saved = route not in ("P", "limited")
    standalone = route != "limited"
    # N is necessary abroad. A domestic screen may require an explicit fallback.
    n = None
    if route != "B" or away:
        n = yield p.NETWORK
    air = bool((n if n is not None else bar) & AIR)
    if air:
        # If a data correction is already known to be next, request just its final return.
        want = saved and (n is None or not n & OFF)
        response = yield p.AIR + ATTACH*want
        bar = response if want else None
    if n is None and (known_mode(bar) is None or not bar & (DATA | OFF)):
        n = yield p.NETWORK
    disabled = bool((n if n is not None else bar) & OFF)
    if disabled:
        response = yield p.DATA + ATTACH*saved
        bar = response if saved else None
    if route == "P":
        bar = yield BAR
    if low is None:
        low = known_mode(bar)
        if low is None:
            low = known_mode(n)
        if low is None:
            low = bool((yield p.MODE))
    roam = bool(away and n & ROAM_OFF)
    if low:
        want = saved and not complete_bar(bar) and not roam
        response = yield p.FAST + ATTACH*want
        if want:
            bar = response
    if roam:
        want = saved and not complete_bar(bar)
        response = yield p.AWAY + ATTACH*want
        if want:
            bar = response
    if standalone and bar is None:
        bar = yield BAR
    if complete_bar(bar):
        saver = bool(bar & SAVER)
    else:
        saver = yield p.SAVER
    if bar is None:
        link = yield p.LINK
    else:
        link = bool(bar & LINK)
    if saver:
        yield p.UNSAVE
    if link:
        yield p.NORMAL
    yield p.REPORT


class Dialogue:
    def __init__(self, arm, model):
        self.history = []
        self.flow = plan(arm, model)
        self.pending = next(self.flow)
        self.costs = Counter()

    def advance(self, value):
        code = self.pending
        self.history.append((code, value))
        raw = code % ATTACH
        self.costs.update(entered=1, reads=int(raw in DIAG), bars=int(raw == BAR),
                          attached=int(code >= ATTACH), account=int(raw in (p.ROAM, p.REFUEL)),
                          device=int(raw in p.DEVICES), report=int(raw == p.REPORT),
                          identity=int(raw == p.BIND), location=int(raw == p.LOCATION),
                          line=int(raw == p.DETAILS), quote=int(raw in (p.ASK, p.PRICE, p.CONFIRM)))
        try:
            self.pending = self.flow.send(value)
        except StopIteration:
            require(raw == p.REPORT, "final report before close")
            self.pending = None
