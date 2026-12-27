"""Second, post-discovery experiment with strict discrete hypotheses and a veto."""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
from itertools import product

import run as original
from run import (e, np, ev, check, exact, HERE, WORLDS, GROUPS, table, bounds,
                 calibrate, HALF)
from bench import Trial, diagnostics, upset
from sensor import Codebook, hits, infer, MASS

CASES = original.CASES + ('r_only', 'varied', 'ramp', 'near')
METHODS = ('raw', 'box', 'grid', 'veto')
ARMS = list(product(CASES, METHODS))
SEED = 2012168173
MARGIN = 2. ** -46
SEAL = HERE / 'refine_seal.json'
RESULTS = HERE / 'refine_results.json'


def half(v):
    return v.astype('f2').astype('f8')


def central(book, v):
    """Conservative outer set for alpha in [1/8, 7/8] with optional FP16."""
    u, w, _ = book.geometry(False)
    check((0 <= u).all() and (u <= 1).all() and (0 <= w).all() and (w <= 1).all(),
          'central endpoint')
    a, b = u + (w - u) / 8, w + (u - w) / 8
    eps = MARGIN + (HALF if np.array_equal(v, half(v)) else 0.)
    return next(hits(v, a, b, eps), None) is not None


class Grid(Codebook):
    def build(self):
        """Index all point encodings, allowing multiple hidden explanations."""
        options = []
        for i in self.done:
            due = i + self.p['read_delay'][i]
            times = (i+1, due)
            rates = (self.p['reliability'][i], self.p['reliability'][due-1])
            options.append(sorted(set(product(times, rates))))
        self.index = defaultdict(set)
        for k, bits in enumerate(self.bits):
            for choices in product(*options):
                key = tuple((t, bit, r) for bit, (t, r) in zip(bits, choices, strict=True))
                if key not in self.cache:
                    history = [dict(observation_tick=t, observation=bit, reliability=r)
                               for t, bit, r in key]
                    state = dict(tick=self.tick, budget=0, elapsed=0., charges=0., pending=None,
                                 last_symbol=0, broken=False, history=history,
                                 last_reliability=history[-1]['reliability'] if history else .5)
                    m = e.view(e.BASE, self.p, state)[MASS]
                else:
                    m = self.cache[key][1:34]
                self.index[m.tobytes()].add(k)
                self.index[half(m).tobytes()].add(k)

    def estimate(self, v, veto):
        check(v.shape == (33,) and v.dtype == np.float64 and np.isfinite(v).all(), 'mass')
        if any(np.array_equal(v, z[1:34]) for z in self.targets):
            return 'protect', None, None
        if not hasattr(self, 'index'):
            self.build()
        choices = self.index.get(v.tobytes())
        if not choices:
            return 'outside', None, None
        if len(choices) != 1:
            return 'ambiguous', None, None
        if veto and central(self, v):
            return 'veto', None, None
        k, = choices
        return 'edit', self.targets[k], self.bits[k]


def fixture(p, s, x, case):
    """Blind to decoder. Only the renderer receives the fault name."""
    if case in original.CASES:
        return upset(p, s, x, case)
    check(case in CASES, 'new fixture')
    if case in ('ramp', 'near'):
        a = (s['tick'] + 1) / 8 if case == 'ramp' else 63/64
        z = x + a * (upset(p, s, x, 'early') - x)
        z[43:] = half(z[43:])
        return z
    pert = deepcopy(s)
    for j, h in enumerate(pert['history']):
        i = h['source_tick']
        if case == 'r_only' or j in (0, 2):
            h['reliability'] = p['reliability'][i]
        if case == 'varied' and j in (1, 2):
            h['observation_tick'] = i + 1
        pert['last_reliability'] = h['reliability']
    return e.view(e.BASE, p, pert)


class Extended(Trial):
    def observe(self, key, case):
        if (key, case) not in self.fixture:
            t = self.tree
            if key not in t.raw:
                t.raw[key] = e.view(e.BASE, self.p, t.states[key])
            self.fixture[key, case] = fixture(self.p, t.states[key], t.raw[key], case)
        return self.fixture[key, case]

    def decide(self, tick, sources, z, legal, method):
        if method in ('raw', 'box'):
            return super().decide(tick, sources, z, legal, method)
        check(method in ('veto', 'grid'), 'mode')
        idx = 'grid', tick, sources
        addr = idx, method, z[MASS].tobytes()
        if addr not in self.estimates:
            if idx not in self.books:
                self.books[idx] = Grid(self.p, tick, sources, self.rule)
            self.estimates[addr] = self.books[idx].estimate(z[MASS], method == 'veto')
        status, target, bits = self.estimates[addr]
        key = method, z.tobytes(), None if target is None else target.tobytes()
        if key not in self.head:
            self.head[key] = infer(e.BASE, z, target)
        q = self.head[key]
        return e.action(q, legal), q, status, target, bits

    def policies(self, report):
        clean = self.walk('clean', 'raw')
        plans = {}
        for case in CASES:
            raw = self.walk(case, 'raw')
            for method in METHODS:
                act = self.walk(case, method)
                row = report[case, method]
                row['clean_plans_changed'] += int(act != clean)
                row['raw_plans_changed'] += int(act != raw)
                row['own_states'] += len(act)
                for k in act:
                    _, _, status, target, bits = self.infer(k, case, method)
                    x, z = self.tree.raw[k], self.observe(k, case)
                    diagnostics(row, x, z, self.tree.states[k], status, target, bits)
                plans[case, method] = tuple(sorted(act.items()))
        return plans


def frozen(info):
    check(original.SEAL.read_bytes() == original.seal(info), 'original seal')
    files = [HERE / f for f in ('refine.py', 'REFINE.md', 'seal.json', 'results.json')]
    return e.pack(dict(sha={p.name: e.sha(p.read_bytes()) for p in files},
                       seed=SEED, cases=CASES, methods=METHODS, n=WORLDS, groups=GROUPS,
                       margin=MARGIN, half=HALF, fit=info)) + b'\n'


def run():
    rule, _, info = calibrate()
    doc = frozen(info)
    check(SEAL.read_bytes() == doc and rule == 'early', 'unsealed')
    rng_worlds = e.worlds.sample(SEED, WORLDS, 'sensor-refine')
    laws = ev.load_scoring()
    summary, graph, n_unique = defaultdict(Counter), sha256(), 0
    shared = defaultdict(lambda: True)
    blocks = {a: [[exact.Bucket() for _ in range(GROUPS)] for _ in laws] for a in ARMS}
    for i, p in enumerate(rng_worlds):
        group = i // (WORLDS // GROUPS)
        tr = Extended(p, rule, None)
        plans = tr.policies(summary)
        graph.update(e.pack(list(plans.values())))
        unique = list(dict.fromkeys(plans.values()))
        n_unique += len(unique)
        for case in CASES:
            shared[case, group] &= plans[case, 'veto'] == plans[case, 'raw']
        for j, law in enumerate(laws):
            oracle = e.CTX.Oracle(p, law, e.MODEL['confusion'])
            scores = {k: exact.Bucket().put(*ev.payoff(tr.tree, oracle, k)) for k in unique}
            for arm in ARMS:
                blocks[arm][j][group].append(scores[plans[arm]])
    out = {}
    for case in CASES:
        arms = [(case, m) for m in METHODS]
        t = table(blocks, arms)
        rows = {}
        for i, arm in enumerate(arms):
            row = dict(summary[arm])
            c = t.pure(i)
            row.update(J=[float(c(0)), float(c(1))],
                       gain=[float(c(p) - t.pure(0)(p)) for p in (0, 1)],
                       extras=t.extras(exact.unit(i, t.n)),
                       worst=bounds(t, i, 0, not row['raw_plans_changed']))
            rows[arm[1]] = row
        drops = []
        for j in range(GROUPS):
            leave = table(blocks, [(case, 'raw'), (case, 'veto')], j)
            same = all(shared[case, k] for k in range(GROUPS) if k != j)
            drops.append(bounds(leave, 1, 0, same)['box'])
        out[case] = dict(rows=rows, leave_veto=drops, quantization_error=str(t.error))
    return e.pack(dict(seal=e.sha(doc), n=WORLDS, tested=WORLDS * len(ARMS), unique=n_unique,
                       plan_digest=graph.hexdigest(), laws=ev.LAWS, bounds_scale=exact.S,
                       extra_columns=['calls', 'fee', 'hit', 'read', 'repair'], study=out)) + b'\n'


def main():
    p = argparse.ArgumentParser()
    p.add_argument('command', choices=('seal', 'score', 'verify'))
    cmd = p.parse_args().command
    data = frozen(calibrate()[2])
    if cmd == 'seal' and not SEAL.exists():
        with SEAL.open('xb') as f:
            f.write(data)
    check(SEAL.read_bytes() == data, 'seal mismatch')
    print('seal', e.sha(data), flush=True)
    if cmd != 'seal':
        result = run()
        if cmd == 'score' and not RESULTS.exists():
            with RESULTS.open('xb') as f:
                f.write(result)
        check(result == RESULTS.read_bytes(), 'result mismatch')
        print('results', e.sha(result))


if __name__ == '__main__':
    main()
