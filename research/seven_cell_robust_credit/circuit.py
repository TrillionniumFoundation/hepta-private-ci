"""A/B selection and C decisions with seven HIA kernels and a host KNN front end."""
from collections import Counter
import ctypes
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from evaluate import MAX, THRESHOLDS, require
from labels import FILES
from paid import neighbors, vote, write

HERE = Path(__file__).resolve().parent
OFFSET = 131072


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


class Circuit:
    def __init__(self, libraries):
        self.calls = Counter()
        self.libs = {}
        self.ops = {}
        for name, funcs in (
            ("roles", ("perceive", "remember", "predict", "control", "verify")),
            ("credit", ("local_credit",)), ("read", ("read_gate",)),
        ):
            path = libraries/(name+".so")
            self.libs[name] = digest(path)
            api = ctypes.CDLL(str(path.resolve()))
            for op in funcs:
                f = getattr(api, op)
                f.argtypes = [ctypes.c_uint64]*(5 if op == "local_credit" else 3 if op == "predict" else 4)
                f.restype = ctypes.c_uint64
                self.ops[op] = f

    def call(self, name, *args):
        self.calls[name] += 1
        value = self.ops[name](*args)
        require(value != MAX, name)
        return value

    def score(self, table, mask):
        score = OFFSET
        for group, state in enumerate(table):
            score = self.call("predict", score, state, (mask >> group) & 1)
        return score

    def select(self, a, b):
        utilities = [self.score(a, mask) for mask in THRESHOLDS]
        best = 0
        for j in range(1, 8):
            best = self.call("control", best, utilities[best], j, utilities[j])
        parent = THRESHOLDS[best]
        proposal = 0
        for group, state in enumerate(a):
            n, w, l, d = [(state >> shift) & 65535 for shift in (0, 16, 32, 48)]
            old = (parent >> group) & 1
            k = min(1, d-(w if old else l))
            bit = self.call("local_credit", n, w, l, old, k)
            proposal |= bit << group
        chosen = self.call("verify", parent, self.score(b, parent), proposal, self.score(b, proposal))
        return [parent, proposal, chosen]


def fit(folder, libraries, out, evidence=None):
    api = Circuit(libraries)
    actions = []
    summaries = []
    observations = 0
    for i, (name, expected) in enumerate(FILES.items()):
        raw = (folder/(name+".csv")).read_bytes()
        require(sha256(raw).hexdigest() == expected, "training source")
        data = np.loadtxt(raw.splitlines(), delimiter=",", dtype=str)
        labels = np.unique(data[:, -1], return_inverse=True)[1]
        ref, a, b = (len(data)*p//100 for p in (40, 65, 80))
        for seed in range(32):
            rng = np.random.default_rng(658450+100*i+seed)
            rows = rng.permutation(len(data))[:b]
            cols = rng.permutation(data.shape[1]-1)
            # Training has public metadata (including the label vocabulary),
            # reference rows and A/B only. No C loss, posteriors or paid suffix.
            x = data[rows][:, cols].astype(float)
            y = labels[rows]
            unscaled = x-x[:ref].min(0)
            span = unscaled[:ref].max(0)
            scaled = np.divide(unscaled, span, out=np.zeros_like(x), where=span > 0)
            z = np.floor(np.clip(scaled, 0, 1)*255+0.5).astype(np.uint8)
            cut = z.shape[1]//2
            for metric in (0, 1):
                light, radius = neighbors(z[ref:, :cut], z[:ref, :cut], metric)
                full, _ = neighbors(z[ref:], z[:ref], metric)
                low, votes = vote(y[:ref], light)
                high, _ = vote(y[:ref], full)
                median = int(np.sort(radius[:a-ref])[(a-ref-1)//2])
                tables = [[0]*32 for _ in range(2)]
                hits = [0]*32
                for j in range(b-ref):
                    g = api.call("perceive", int(votes[j]), int(y[light[j, 0]] == low[j]),
                                 int(radius[j]), median)
                    if j < a-ref:
                        hits[g] += int(low[j] == y[ref+j])
                    tab = tables[int(j >= a-ref)]
                    tab[g] = api.call("remember", tab[g], int(low[j]), int(high[j]), int(y[ref+j]))
                    observations += 1
                actions.append(api.select(*tables))
                if evidence is not None:
                    a_rows, b_rows = [], []
                    for k, (av, bv) in enumerate(zip(*tables, strict=True)):
                        n, w, l, d = [(av >> shift) & 65535 for shift in (0, 16, 32, 48)]
                        a_rows.append([n, w, l, hits[k], d])
                        b_rows.append([(bv >> shift) & 65535 for shift in (0, 16, 32)])
                    summaries.append([a_rows, b_rows])
    if evidence is not None:
        write(evidence, encode(summaries))
    write(out, encode(dict(libraries=api.libs, actions=actions, calls=api.calls,
                           training_rows=observations)))


def request(visible, frozen, pin, libraries, out):
    require(digest(frozen) == str(pin), "selected policies")
    obj = json.loads(frozen.read_bytes())
    api = Circuit(libraries)
    require(obj["libraries"] == api.libs, "version")
    orders = []
    with np.load(visible, allow_pickle=False) as data:
        for (i, seed, m), (_, _, selected) in zip(np.ndindex(4, 32, 2), obj["actions"], strict=True):
            key = f"{i}_{seed}"
            bank, y = data[key], data[key+"_y"]
            a, c = data[key+"_a"], data[key+"_c"]
            cut = c.shape[1]
            width = bank.shape[1]-cut
            _, ra = neighbors(a, bank[:, :cut], m)
            median = int(np.sort(ra)[(len(a)-1)//2])
            near, r = neighbors(c, bank[:, :cut], m)
            pred, count = vote(y, near)
            picks = []
            left = len(c)*width
            for j in range(len(c)):
                g = api.call("perceive", int(count[j]), int(y[near[j, 0]] == pred[j]),
                             int(r[j]), median)
                payment = api.call("read_gate", selected, g, width, left)
                require(payment in (0, width) and payment <= left, "amount")
                if payment:
                    left -= payment
                    picks.append(j)
            orders.append([key, m, int(data[key+"_offset"]), width, pred.tolist(), picks])
    write(out, encode(orders))
    print(json.dumps(api.calls))


def run(folder, libraries, live, previous, out):
    out.mkdir(mode=0o700)
    frozen, order, delivery, pred = [out/k for k in ("selected", "orders", "delivered", "prediction")]

    def job(script, *args):
        return subprocess.check_output([sys.executable, "-B", HERE/script, *args], text=True)

    job("circuit.py", "fit", folder, libraries, frozen)
    pin = digest(frozen)
    actions = json.loads(frozen.read_bytes())
    calls = json.loads(job("circuit.py", "request", live/"visible.npz", frozen, pin, libraries, order))
    job("paid.py", "provide", live/"features.bin", order, delivery)
    job("paid.py", "predict", live/"visible.npz", order, delivery, pred)
    scores = json.loads(job("paid.py", "score", live/"answers.npz", pred, "label"))
    # Only the final audit reads earlier decisions and expected digests.
    ref = HERE/"locks.json"
    require(digest(previous) == json.loads(ref.read_bytes())["labels"]["actions_sha256"], "reference")
    reference = [[m[0], p[-1], m[-1]] for m, p in json.loads(previous.read_bytes())["rows"]]
    require(actions["actions"] == reference, "A parent, local proposal or B selection")
    expected = json.loads((HERE/"meter.json").read_bytes())["arms"]["label"]
    products = {k: digest(path) for k, path in
                (("order", order), ("delivered", delivery), ("prediction", pred))}
    for key, value in products.items():
        require(value == expected[key+"_sha256"], key)
    total = np.sum(list(scores.values()), axis=0).tolist()
    require(total == expected["totals"], "totals")
    print(json.dumps(dict(training_calls=actions["calls"], serving_calls=calls,
                          training_rows=actions["training_rows"], totals=total,
                          libraries=actions["libraries"], freeze_sha256=pin, matched=products,
                          panels=len(scores), tasks=len(reference),
                          adopted=sum(p != s for p, _, s in reference)), sort_keys=True, indent=2))


if __name__ == "__main__":
    {"fit": fit, "request": request, "run": run}[sys.argv[1]](*map(Path, sys.argv[2:]))
