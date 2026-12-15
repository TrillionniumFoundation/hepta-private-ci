"""A finite controlled generator. The hidden two-state machine persists for one request."""
from itertools import product
from math import comb
import numpy as np

PROB = np.array([[.95,.90,.55,.50], [.55,.50,.95,.90]])
CAP = 4
MODES = range(4)
TIERS = list(product(range(3), repeat=4))
IDX = {s:i for i,s in enumerate(TIERS)}
EMPTY = TIERS[0]


def inc(x, m):
    return tuple(v + int(k == m) for k, v in enumerate(x))


def open_plans(service=PROB):
    """Law of completed prefixes given initial counts or an ordered retry list."""
    counts, retry = [], []
    for n in product(range(CAP+1), repeat=4):
        if sum(n) > CAP:
            continue
        row = np.zeros(len(TIERS))
        for prob in service:
            for done in product(*(range(j+1) for j in n)):
                w = np.prod([comb(j,i)*p**i*(1-p)**(j-i) for i,j,p in zip(done,n,prob)])
                row[IDX[tuple(min(i,2) for i in done)]] += .5*w
        counts.append(row)
    for n in range(CAP+1):
        for order in product(MODES, repeat=n):
            if max(order.count(m) for m in MODES)>2:
                continue
            row = np.zeros(len(TIERS))
            for prob in service:
                v = np.zeros(n+1)
                v[0] = .5
                for k in range(CAP):
                    for j in reversed(range(n)):
                        delta = v[j]*prob[order[j]]
                        v[j] -= delta
                        v[j+1] += delta
                for j,w in enumerate(v):
                    row[IDX[tuple(order[:j].count(m) for m in MODES)]] += w
            retry.append(row)
    equal = np.zeros(len(TIERS))
    for d in product(range(2), repeat=4):
        equal[IDX[d]] = np.prod(np.where(d, service, 1-service), axis=1).mean()
    return np.array(counts), np.array(retry), equal


def lattice(service=PROB):
    """Rooted DAG. Each node stores only successes and failures per head."""
    if service.shape != (2,4) or not np.isfinite(service).all() or np.any((service<0)|(service>1)):
        raise ValueError("service probabilities")
    graph = {}
    def add(x, f):
        node = (x,f)
        if node in graph:
            return node
        law = (service**x * (1-service)**f).prod(1)
        if law.sum() == 0:
            return None
        p = (law/law.sum()) @ service
        edges = []
        if sum(x)+sum(f) < CAP:
            for m in MODES:
                if x[m] < 2:
                    yes, no = add(inc(x,m), f), add(x, inc(f,m))
                    edges.append((m, p[m], yes or no, no or yes))
        graph[node] = edges
        return node
    add(EMPTY, EMPTY)
    return graph


def solve(graph, cost, actual, greedy=False, capture=0):
    """Backward induction on cost, following the chosen policy for all actual metrics."""
    n = len(cost)
    history = {}
    result = {}
    for key, edges in graph.items():
        here = IDX[key[0]]
        cur = cost[:,here].copy()
        realized = cur.copy()
        outcome = actual[:,here,:].copy()
        choice = np.full(n,-1, dtype=np.int8)
        for m,p,yes,no in edges:
            a,b = result[yes], result[no]
            nxt = p*a[0]+(1-p)*b[0]
            if greedy:
                nxt = p*cost[:,IDX[yes[0]]]+(1-p)*cost[:,IDX[no[0]]]
            better = nxt < cur-1e-14
            cur[better] = nxt[better]
            realized[better] = (p*a[0]+(1-p)*b[0])[better]
            choice[better] = m
            mix = p*a[1]+(1-p)*b[1]
            mix[:,2] += 1
            outcome[better] = mix[better]
        result[key] = (realized, outcome)
        if capture:
            history[key] = choice[:capture]
    return (*result[EMPTY,EMPTY], history)


class Decoder:
    """Compile learned bases once. A live call materializes only a purchased layer."""
    def __init__(self, tables):
        self.layers = []
        for table in tables:
            center = table.mean(0)
            u, s, vh = np.linalg.svd(table-center,full_matrices=False)
            self.layers.append((center, [(u[:,a:b]*s[a:b],vh[a:b]) for a,b in ((0,2),(2,4),(4,len(s)))]))

    def update(self, m, code, level, prev=None):
        mean, factors = self.layers[m]
        u, v = factors[level]
        return (mean if level==0 else prev) + u[code] @ v

    @staticmethod
    def finish(m, raw):
        if m:
            return np.clip(raw,-1 if m==1 else 0,1)
        out = np.maximum(raw.reshape(-1,4,8),0)+1.e-6
        return (out/out.sum(-1,keepdims=True)).reshape(raw.shape)

    def tiers(self):
        for m in MODES:
            prev = None
            values = []
            for j in range(3):
                prev = self.update(m, np.arange(64), j, prev)
                values.append(self.finish(m,prev))
            yield np.array(values)

    def run(self, code, decide, attempt):
        x, f = EMPTY, EMPTY
        media = [self.update(m,code,0) for m in MODES]
        for _ in range(CAP):
            m = decide(x,f)
            if m == -1:
                break
            if m not in MODES or x[m] >= 2:
                raise ValueError("illegal action")
            ok = attempt(m)
            if ok:
                x = inc(x,m)
                media[m] = self.update(m,code,x[m],media[m])
            else:
                f = inc(f,m)
        return [self.finish(m,media[m]) for m in MODES], x, f

