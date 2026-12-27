"""Independent batch-normal-equations reconstruction of the fixed shadow stream."""
from base64 import b64decode
from hashlib import sha256
import importlib.util
import json
from math import sqrt
from pathlib import Path
from struct import iter_unpack
import sys
import zlib
try:
    from math import sumprod
except ImportError:
    def sumprod(a, b):
        return sum(x*y for x, y in zip(a, b, strict=True))

HERE = Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location("independent_"+name, HERE/(name+".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


proj, receipts = load("projection"), load("receipts")
require = proj.require


def features(path, key, count, panel):
    pins = json.loads((HERE/"coordinates.json").read_bytes())
    require(pins["commit"] == proj.PIN, "features")
    def read(name):
        return receipts.pinned(path, name, pins["blobs"][name])
    doc = read("massive_"+key+".json")
    meta = doc["streams"]["features"]
    require(doc["key"] == key and doc["panel"] == panel and
            meta["shape"] == [count, 63], "layout")
    data = bytearray()
    for offset in range(0, meta["stored_bytes"], 33000):
        i, pin, b64 = read("massive_%s_features_%02d.json" % (key, offset//33000))
        part = b64decode(b64, validate=True)
        require(i == offset == len(data) and sha256(part).hexdigest() == pin, "part")
        data.extend(part)
    require(sha256(data).hexdigest() == meta["stored_sha256"], "shard")
    raw = zlib.decompress(data)
    require(len(raw) == count*63 and sha256(raw).hexdigest() == meta["unpacked_sha256"], "array")
    return list(iter_unpack("<63b", raw))


class Head:
    """Integer rank-additions to G. Factor G from scratch whenever its support changes."""
    def __init__(self, ridge, prior):
        n = len(prior[0])
        self.g = [[int(i == j)*ridge*31*31 for j in range(i+1)] for i in range(n)]
        self.rhs = [[ridge*31*v for v in col] for col in prior]
        self.targets = {}
        self.samples = {}
        self.prior, self.ridge = prior, ridge
        self.checks = None
        self.factors = None

    def accept(self, row, x, target):
        if row in self.targets:
            require(self.targets[row] == target, "conflicting demonstrations")
            return 0
        self.samples[row] = x
        self.targets[row] = target
        for i, a in enumerate(x):
            for j in range(i+1):
                self.g[i][j] += a*x[j]
            self.rhs[target][i] += a
        self.factors = None
        return 1

    def solve(self, x):
        if self.factors is None:
            lower = []
            for i, row in enumerate(self.g):
                line = []
                for j in range(i):
                    line.append((row[j]-sumprod(line, lower[j][:-1]))/lower[j][-1])
                line.append(sqrt(row[i]-sumprod(line, line)))
                lower.append(line)
            self.factors = lower
        y = []
        for row, a in zip(self.factors, x):
            y.append((a-sumprod(y, row[:-1]))/row[-1])
        for i in range(len(y)-1, -1, -1):
            y[i] = (y[i]-sum(self.factors[j][i]*y[j] for j in range(i+1, len(y)))) / self.factors[i][i]
        return y

    def pair(self, row, x):
        coeff = self.solve(x)
        z = [sumprod(a, coeff) for a in self.rhs]
        if row not in self.targets:
            return z, z
        h = sumprod(x, coeff)
        require(0 < h < 1, "design leverage")
        k = self.targets[row]
        drop = [(v-h*(j == k))/(1-h) for j, v in enumerate(z)]
        if self.checks is not None:
            fresh = Head(self.ridge, self.prior)
            for i, a in self.targets.items():
                if i != row:
                    fresh.accept(i, self.samples[i], a)
            check = fresh.pair(row, x)[0]
            err = max(abs(a-b) for a, b in zip(check, drop))
            require(err < 1e-11, "delete and rebuild mismatch")
            self.checks.append(err)
        return z, drop


def select(leaf, route, groups):
    def choose(options, scores):
        return max(options, key=lambda j: scores[j]-j*1e-10)
    if route is None:
        return choose(range(len(leaf)), leaf)
    return choose(groups[choose(range(len(route)), route)], leaf)


def freeze(i, x, prior, groups, leaf, route, terminal):
    z, zl = leaf.pair(i, x)
    r, rl = route.pair(i, x)
    t, tl = terminal.pair(i, x)
    base = [sumprod(v, x)/31 for v in prior]
    reference = select(base, None, groups)
    single = leaf.targets.get(i, reference)
    cached = single
    if i not in leaf.targets and i in route.targets:
        cached = max(groups[route.targets[i]], key=lambda a: base[a]-a*1e-10)
    return {"prior": reference, "memo_leaf": single, "memo_route": cached,
            "single": select(z, None, groups), "single_drop": select(zl, None, groups),
            "both": select(z, r, groups), "both_drop": select(zl, rl, groups),
            "terminal": select(z, t, groups), "terminal_drop": select(zl, tl, groups)}


def paired(votes):
    names = list(votes[0][0])
    counts = {k: sum(pred[k] == y for pred, y in votes) for k in names}
    differences = {}
    for a, b in [("single", "single_drop"), ("both", "both_drop"),
                 ("terminal", "terminal_drop"), ("both_drop", "terminal_drop"),
                 ("single_drop", "prior"), ("both_drop", "prior"),
                 ("terminal_drop", "prior"), ("single", "memo_leaf"), ("both", "memo_route")]:
        differences[a+"_vs_"+b] = [
            sum(p[a] == y and p[b] != y for p, y in votes),
            sum(p[a] != y and p[b] == y for p, y in votes),
            sum(p[a] != p[b] for p, y in votes)]
    return {"hits": counts, "first_only_second_only_any_change": differences}


CAUSAL_REF = "3311398f53e9a4bf4ed8a5e414cb248cc780c2e5"
CAUSAL_BLOB = "e3c63546a119ce7e19ae96e449f15a82ee3db791"


def shadow(path, live, projected=None, *, causal=False, refits=None):
    read = proj.reader(path)
    panel = read("massive_panel.json")
    schedule, labels = proj.assignment(panel)
    owners = panel["owners"]
    groups = proj.menus(owners)
    log = (receipts.pinned(live, "mass_causal.json", CAUSAL_BLOB) if causal else
           receipts.pinned(live, "mass_live.json", receipts.PINS["mass_live.json"]))
    cache = read("massive_cached.json")
    require(log["prior"] == cache["prior"] and log["panel"] == cache["panel"], "fixed prior")
    codes = features(path, "e", 3504, log["panel"])[:proj.N]
    words = features(path, "v", 2260, log["panel"])[-60:]
    x = [row+(31,) for row in codes]
    prior = [[v/(2*sqrt(sumprod(w, w))) for v in w]+[0.] for w in words]
    leaf = Head(64, prior)
    route = Head(4, [[0.]*64 for _ in groups])
    terminal = Head(4, [[0.]*64 for _ in groups])
    if refits is not None:
        leaf.checks = refits.setdefault("leaf", [])
        route.checks = refits.setdefault("route", [])
        if not causal:
            terminal.checks = refits.setdefault("terminal", [])
    all_votes, result = [], {}
    for j, key in enumerate(proj.KEYS):
        meta = read("massive_"+key+".json")
        require(meta["key"] == key and meta["panel"] == log["panel"], "wave")
        record = log["results"][j]
        require(record["source"] == 1 << j and len(record["order"]) == proj.N, "arrival")
        if causal:
            require(len(record["observed"]) == proj.N, "observed actions")
            guesses = dict(zip(record["order"], record["observed"], strict=True))
        elif projected is None:
            guesses = proj.reconstruct(read, meta, groups)[2]
        else:
            require(len(projected[key]) == 3504 and
                    proj.digest(projected[key]) == meta["teacher"], "external array")
            guesses = [v[1] for v in projected[key][:proj.N]]
        h = sha256()
        updates = []
        votes = []
        for step, rows in enumerate(schedule):
            decisions = {i: freeze(i, x[i], prior, groups, leaf, route, terminal) for i in rows}
            sequence = record["order"][4*step:4*step+4]
            require(sorted(sequence) == sorted(rows), "all pre-round")
            for i in sequence:
                p = decisions[i]
                a, y = guesses[i], labels[i]
                d = owners[a]
                done = a == y
                good = done if causal else d == owners[y]
                u = route.accept(i, x[i], d) if good else 0
                v = leaf.accept(i, x[i], a) if done else 0
                if done:
                    terminal.accept(i, x[i], d)
                status = "complete" if done else "prefix" if good else "reject"
                trace = [i, p["single"], p["both"], d, a, good, done, status, u, v]
                h.update((json.dumps(trace, separators=(",", ":"))+"\n").encode())
                if causal:
                    require(u == v and p["both"] == p["terminal"] and
                            p["both_drop"] == p["terminal_drop"], "terminal only")
                    updates.append([i, p["single"], p["both"], d, a, int(done), u])
                votes.append((p, y))
        event_hash = proj.digest(updates) if causal else h.hexdigest()
        require(event_hash == record["events"], "observed live event sequence")
        result[key] = paired(votes)
        result[key]["matched_event_digest"] = event_hash
        all_votes.extend(votes)
    result["all_2136_repeated"] = paired(all_votes)
    return result


def checked(path, live, projected=None, *, causal=False):
    refits = {}
    data = shadow(path, live, projected, causal=causal, refits=refits)
    data["refits_below_1e_minus_11"] = {k: len(v) for k, v in refits.items()}
    return data


if __name__ == "__main__":
    path, live, mode = sys.argv[1:]
    require(mode in ("archive", "causal"), "choose mode")
    print(json.dumps(checked(path, live, causal=mode=="causal"), sort_keys=True, indent=2))
