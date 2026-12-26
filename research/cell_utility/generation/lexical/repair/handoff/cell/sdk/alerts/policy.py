"""Trial-prefix false-alert limits with fixed, empirical and live rules."""
from collections import Counter

WIDTH = 14
U = WIDTH-1
SPACES = 2*WIDTH
BASE = ("none", "first", "unknown", "repeat", "either", "role", "fallback", "feedback", "open")
TRAINED = ("L", "LL", "LA", "LAB", "LBA", "P", "LP", "static")
ARMS = BASE+TRAINED
FIELDS = ("trials", "empty", "opportunity", "calls", "errors", "alerts", "hits", "false",
          "blocked", "blocked_hit", "first_error_hit", "prefix_peak")
SCOPED = ("role", "fallback", "P", "LP")


def cell(method, earlier):
    return 2*method + int(method in earlier)


def frequency(events):
    stats = [0]*(2*SPACES)
    for trial in events:
        previous = set()
        for batch in trial:
            for m, y in batch:
                i = cell(m, previous)
                stats[2*i] += 1
                stats[2*i+1] += int(y == 0)
            previous.update(m for m, y in batch if y == 0)
    return tuple(stats)


def match_config(code):
    if code in range(8):
        return bool(code & 1)
    return None


class Monitor:
    def __init__(self, name, step=16, role=None, totals=None):
        self.name = "feedback" if name in ("role", "fallback") and role is None else name
        self.step = step
        self.profile = totals
        self.solo = role
        self.entries = [0]*(2*SPACES)
        self.count = Counter({k: 0 for k in FIELDS})
        self.pending = None
        self.used = self.suppressed = self.nonempty = self.bad = False
        self.previous = set()

    def open(self):
        assert self.pending is None
        self.count.update(trials=1, empty=1)
        self.used = self.suppressed = self.nonempty = self.bad = False
        self.previous.clear()

    def candidate(self, method):
        outside, failed = method == U, method in self.previous
        k = self.name
        if k == "role":
            return failed or (outside and not self.solo)
        if k in ("none", "first", "unknown", "repeat", "either"):
            return {"none": False, "first": True, "unknown": outside, "repeat": failed,
                    "either": outside or failed}[k]
        if not (k == "open" or outside or failed):
            return False
        idx = 2*cell(method, self.previous)
        n, errors = self.entries[idx:idx+2]
        if self.profile is None:
            return 2*errors >= n
        available, prior = self.profile[idx:idx+2]
        if k == "static":
            return 2*prior >= available
        # Jeffreys counts for current feedback, add eight pseudo-observations from smoothed source.
        return (2*errors-n)*(available+1)+8*(2*prior-available) >= 0

    def capacity(self):
        return 1+(self.count["trials"]-1)//self.step if self.step else self.count["trials"]

    def propose(self, methods):
        assert self.pending is None and self.count["trials"] and methods
        if not self.nonempty:
            self.count["empty"] -= 1
            self.nonempty = True
        self.count["calls"] += len(methods)
        chosen = blocked = 0
        if not self.used and not self.suppressed:
            for i, method in enumerate(methods, 1):
                if self.candidate(method):
                    if self.count["false"] < self.capacity():
                        chosen, self.used = i, True
                        self.count["alerts"] += 1
                    else:
                        blocked, self.suppressed = i, True
                        self.count["blocked"] += 1
                    break
        self.pending = (methods, chosen, blocked)
        return chosen

    def update(self, results):
        methods, chosen, blocked = self.pending
        assert len(methods) == len(results)
        self.pending = None
        for i, (method, error) in enumerate(zip(methods, results), 1):
            idx = 2*cell(method, self.previous)
            self.entries[idx] += 1
            self.entries[idx+1] += int(error)
            if i == chosen:
                self.count["false"] += int(not error)
                self.count["hits"] += int(error)
                self.count["first_error_hit"] += int(error and not self.bad)
            if i == blocked:
                self.count["blocked_hit"] += int(error)
            if error:
                self.count["errors"] += 1
                self.count["opportunity"] += int(not self.bad)
                self.bad = True
        self.previous.update(m for m, e in zip(methods, results) if e)
        assert self.count["false"] <= self.capacity()
        self.count["prefix_peak"] = max(self.count["prefix_peak"],
                                         self.count["false"]-self.capacity()+1)
