"""Evidence for reliability damage and gain per unit of active mixture."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import product

import refine as r
from refine import (e, ev, np, check, CASES, HERE, WORLDS, GROUPS, table, bounds, exact)
from sensor import MASS, hits, infer, Codebook

SEED = 2012168273
METHODS = ('raw', 'veto', 'strict')
ARMS = list(product(CASES, METHODS))
ACTIVE = ('early', 'partial', 'half', 'r_only', 'varied')
PROTECTED = tuple(c for c in CASES if c not in ACTIVE)
SEAL = HERE / 'strict_seal.json'
RESULTS = HERE / 'strict_results.json'


def plausible(book, v, top):
    """Outer interval test for an unrounded or once rounded blend."""
    u, w, _ = book.geometry(False)
    check((u >= 0).all() and (w >= 0).all() and (u <= 1).all() and (w <= 1).all(),
          'probability domain')
    end = u + top * (w - u)
    if np.array_equal(v, r.half(v)):
        low = v.astype('f2')
        prev = np.nextafter(low, np.float16(-np.inf)).astype('f8')
        nxt = np.nextafter(low, np.float16(np.inf)).astype('f8')
        width = np.maximum(v - prev, nxt - v) / 2
        check((width >= 2. ** -25).all() and (width <= 2. ** -11).all(), 'FP16 halfwidth')
        return next(hits(v / width, u / width, end / width, 1. + 2. ** -20), None) is not None
    return next(hits(v, u, end, r.MARGIN), None) is not None


class StrictGrid(r.Grid):
    def repair(self, v):
        state, target, bits = self.estimate(v, False)
        if state != 'edit':
            return state, target, bits
        if not hasattr(self, 'retained'):
            self.retained = Codebook(self.p, self.tick, self.done, 'retained')
        if plausible(self.retained, v, 1.):
            return 'possible_intact_rate', None, None
        if plausible(self, v, 63/64):
            return 'possible_blend', None, None
        return state, target, bits


class StrictTrial(r.Extended):
    def decide(self, tick, sources, z, legal, method):
        if method != 'strict':
            return super().decide(tick, sources, z, legal, method)
        idx = 'strict', tick, sources
        addr = idx, z[MASS].tobytes()
        if addr not in self.estimates:
            if idx not in self.books:
                self.books[idx] = StrictGrid(self.p, tick, sources, self.rule)
            self.estimates[addr] = self.books[idx].repair(z[MASS])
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
                    r.diagnostics(row, x, z, self.tree.states[k], status, target, bits)
                plans[case, method] = tuple(sorted(act.items()))
        return plans


def q_high(b):
    """First 5% crossing using only already assigned mass."""
    m = 0
    for value, weight in sorted(b.hist.items()):
        m += weight
        if 20 * m >= b.n * exact.Q:
            return value
    raise ValueError('unresolved upper quantile')


def certify(pairs, active):
    """Global lower & upper bounds, valid for every joint case/law mixture."""
    laws = {}
    upper_q = []
    for name, (base, edit) in pairs.items():
        if name not in active:
            check(vars(base) == vars(edit), 'protected distribution changed')
        laws[name] = base.law(), edit.law()
        upper_q.append(q_high(base))
    lo = min(a.quantile for a, _ in laws.values())
    hi = max(upper_q)
    knots = sorted({v for pair in laws.values() for l in pair for v, _ in l.items if lo <= v <= hi})
    check(knots[0] == lo and knots[-1] == hi, 'missing quantile enclosure')
    lower, upper, by_name = [], [], {}
    for name in sorted(active):
        a, c = laws[name]
        check(a.total == c.total, 'different populations')
        den = 100 * exact.U * a.total
        d, i = min((v - u, i) for i, (u, v) in
                   enumerate(zip(a.hinge(knots), c.hinge(knots), strict=True)))
        # Each endpoint objective is pessimistic. Only raw error is needed below.
        low = F(d, den) - a.error
        all_knots = sorted({v for obj in (a, c) for v, _ in obj.items})
        high = F(max(c.hinge(all_knots)) - max(a.hinge(all_knots)), den) + c.error
        check(low <= high, 'slope bounds')
        lower.append((low, name))
        upper.append((high, name))
        by_name[name] = dict(floor=exact.floor(low), upper=exact.ceil(high),
                             at_reward=float(F(knots[i], exact.U)))
    m, at = min(lower)
    u, witness = min(upper)
    return dict(m=exact.box(m, u), lower_by=at, upper_by=witness, positive=m > 0,
                n_knots=len(knots), raw_quantile_range=[float(F(x, exact.U)) for x in (lo, hi)],
                endpoints=by_name)


def joint(blocks, skip=None):
    pairs = {}
    for case in CASES:
        for li, law in enumerate(ev.LAWS):
            row = []
            for method in ('raw', 'strict'):
                b = exact.Bucket()
                for j, item in enumerate(blocks[case, method][li]):
                    if j != skip:
                        b.append(item)
                row.append(b)
            pairs[case + '/' + law] = row
    return certify(pairs, {v + '/' + law for v in ACTIVE for law in ev.LAWS})


def frozen(info):
    check(r.SEAL.read_bytes() == r.frozen(info), 'round two seal')
    files = [HERE / f for f in ('strict.py', 'STRICT.md', 'refine_seal.json', 'refine_results.json')]
    return e.pack(dict(sha={f.name: e.sha(f.read_bytes()) for f in files}, seed=SEED,
                       n=WORLDS, groups=GROUPS, active=ACTIVE, protected=PROTECTED, methods=METHODS,
                       roundoff=r.MARGIN, relative=2. ** -20, fit=info)) + b'\n'


def study():
    rule, _, info = r.calibrate()
    doc = frozen(info)
    check(SEAL.read_bytes() == doc and rule == 'early', 'unsealed')
    laws = ev.load_scoring()
    report, n_unique, graph = defaultdict(Counter), 0, sha256()
    blocks = {arm: [[exact.Bucket() for _ in range(GROUPS)] for _ in laws] for arm in ARMS}
    same = defaultdict(lambda: True)
    for i, p in enumerate(e.worlds.sample(SEED, WORLDS, 'strict')):
        group = i // (WORLDS // GROUPS)
        trial = StrictTrial(p, rule, None)
        plans = trial.policies(report)
        graph.update(e.pack(list(plans.values())))
        unique = list(dict.fromkeys(plans.values()))
        n_unique += len(unique)
        for case in CASES:
            same[case, group] &= plans[case, 'raw'] == plans[case, 'strict']
        for j, law in enumerate(laws):
            oracle = e.CTX.Oracle(p, law, e.MODEL['confusion'])
            result = {k: exact.Bucket().put(*ev.payoff(trial.tree, oracle, k)) for k in unique}
            for arm in ARMS:
                blocks[arm][j][group].append(result[plans[arm]])
    out = {}
    for case in CASES:
        arms = [(case, m) for m in METHODS]
        t = table(blocks, arms)
        rows = {}
        for i, arm in enumerate(arms):
            row = dict(report[arm])
            c = t.pure(i)
            row.update(J=[float(c(0)), float(c(1))], gain=[float(c(p) - t.pure(0)(p)) for p in (0, 1)],
                       extras=t.extras(exact.unit(i, t.n)),
                       worst=bounds(t, i, 0, not row['raw_plans_changed']))
            rows[arm[1]] = row
        drops = []
        for j in range(GROUPS):
            leave = table(blocks, [(case, 'raw'), (case, 'strict')], j)
            unchanged = all(same[case, k] for k in range(GROUPS) if j != k)
            drops.append(bounds(leave, 1, 0, unchanged)['box'])
        out[case] = dict(rows=rows, leave_strict=drops, quantization_error=str(t.error))
    protected = all(not report[c, 'strict']['raw_plans_changed'] for c in PROTECTED)
    certificate = dict(protected=protected)
    if protected:
        certificate.update(all=joint(blocks), leave=[joint(blocks, j)['m'] for j in range(GROUPS)])
    return e.pack(dict(seal=e.sha(doc), n=WORLDS, tested=WORLDS * len(ARMS), unique=n_unique,
                       plan_digest=graph.hexdigest(), laws=ev.LAWS, bounds_scale=exact.S,
                       extra_columns=['calls', 'fee', 'hit', 'read', 'repair'],
                       certificate=certificate, study=out)) + b'\n'


def main():
    p = argparse.ArgumentParser()
    p.add_argument('command', choices=('seal', 'score', 'verify'))
    cmd = p.parse_args().command
    data = frozen(r.calibrate()[2])
    if cmd == 'seal' and not SEAL.exists():
        with SEAL.open('xb') as f:
            f.write(data)
    check(SEAL.read_bytes() == data, 'seal mismatch')
    print('seal', e.sha(data), flush=True)
    if cmd != 'seal':
        result = study()
        if cmd == 'score' and not RESULTS.exists():
            with RESULTS.open('xb') as f:
                f.write(result)
        check(result == RESULTS.read_bytes(), 'result mismatch')
        print('results', e.sha(result))


if __name__ == '__main__':
    main()
