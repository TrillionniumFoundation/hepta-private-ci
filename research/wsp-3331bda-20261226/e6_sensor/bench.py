"""Synthetic faults, training and full reachable E6 policy graph checks."""
from collections import Counter
from copy import deepcopy
from itertools import product
import sys

from sensor import (ROOT, np, e, check, EMPTY, record, TINY, MASS, J, RULES,
                    Codebook, hits, infer)
import evaluate as ev
sys.path.insert(0, str(ROOT / 'reproduction'))
from wsp4vla import protected_delta

CASES = ('clean', 'early', 'partial', 'blend', 'half', 'retained', 'invert')
METHODS = ('raw', 'static', 'point', 'line', 'box', 'rank')
ARMS = list(product(CASES, METHODS))


def upset(p, s, x, case):
    """Privileged test fixture, kept separate from sensor.Codebook."""
    check(case in CASES, 'case')
    if case == 'clean':
        return x
    before = deepcopy(s)
    if case in ('early', 'blend', 'half'):
        before = e.clock(p, s, True)
    else:
        for j, h in enumerate(before['history']):
            i = h['source_tick']
            if case == 'partial' and j % 2 == 0:
                h.update(observation_tick=i + 1, reliability=p['reliability'][i])
            if case == 'retained':
                h.update(observation_tick=i + 1)
            if case == 'invert':
                h.update(observation=1 - h['observation'])
            before.update(last_symbol=2*h['observation']-1, last_reliability=h['reliability'])
    z = e.view(e.BASE, p, before)
    if case == 'blend':
        z = x + (z - x) * (3/8)
    if case == 'half':
        z[43:] = z[43:].astype('f2').astype('f8')
    check(set(np.flatnonzero(x != z)) <= set(J + ([7] if case == 'invert' else [])),
          'fault outside declared interface')
    return z


def audit(ledger, state):
    """Read fixture history for validation only."""
    pending = state['pending']
    check(ledger == (tuple(r['source_tick'] for r in state['history']),
                     pending and pending['source_tick']), 'ledger trace')


def explorer(p, rng):
    """Observe only issued actions, current tick and completion/failure notices."""
    ledger = EMPTY
    prev = None
    for s in e.path(p, rng):
        if prev is not None:
            legal = e.CTX.legal(p, prev)
            a = 3 if legal[3] else 2 if legal[2] else 1
            pending = prev['tick'] if a == 2 else ledger[1]
            due = pending is not None and pending + p['read_delay'][pending] == s['tick']
            ledger = record(p, prev['tick'], ledger, a, (not s['broken']) if due else None)
        audit(ledger, s)
        yield s, ledger[0]
        prev = s


def calibrate():
    rng = np.random.default_rng(e.RANDOM)
    losses = np.zeros(len(RULES))
    clean, bad = [], []
    for p in e.worlds.sample(e.TRAIN, 96, 'protection'):
        for s, sources in explorer(p, rng):
            x = e.view(e.BASE, p, s)
            z = upset(p, s, x, 'early')
            b = Codebook(p, s['tick'], sources, RULES[0])
            m = b.targets[:, 1:34]
            ids = list(hits(x[MASS], m, m, TINY))
            check(len(ids) == 1 and np.array_equal(x[J], b.targets[ids[0]]), 'paired training ambiguity')
            for i, rule in enumerate(RULES):
                v = b.encode(b.bits[ids[0]], b.all_mask, rule)
                losses[i] += ((v[1:34] - z[MASS]) ** 2).sum()
            clean.append(x[J])
            bad.append(z[J])
    x, z = np.stack(clean), np.stack(bad)
    rule = RULES[int(losses.argmin())]
    w = e.NET['w1'][:, J]
    patch = protected_delta(w, z, x, precision='reference')
    updated = deepcopy(e.MODEL)
    ww = e.NET['w1'].copy()
    ww[:, J] += patch
    updated['network']['w1'] = ww.tolist()
    actor = e.Actor(e.json.loads(e.pack(updated)))
    check(np.array_equal(actor.network['w1'], ww), 'static serialization')
    info = dict(n=len(x), train=e.TRAIN, paths=e.RANDOM, shape=list(x.shape),
                changed=int((x != z).any(axis=1).sum()),
                clean_sha=e.sha(x.tobytes()), fault_sha=e.sha(z.tobytes()),
                paired_mass_mse=dict(zip(RULES, (losses / (x.shape[0] * 33)).tolist())),
                rule=rule, w1_sha=e.sha(ww.tobytes()), patch_sha=e.sha(patch.tobytes()))
    return rule, actor, info


class Trial:
    """One public calendar. Decisions are cached only on permitted observations."""
    def __init__(self, p, rule, static):
        self.p, self.rule, self.static = p, rule, static
        self.tree = ev.Plans(p, {})
        self.traces = {self.tree.root: EMPTY}
        self.books = {}
        self.estimates = {}
        self.head = {}
        self.fixture = {}

    def observe(self, key, case):
        if (key, case) not in self.fixture:
            t = self.tree
            if key not in t.raw:
                t.raw[key] = e.view(e.BASE, self.p, t.states[key])
            self.fixture[key, case] = upset(self.p, t.states[key], t.raw[key], case)
        return self.fixture[key, case]

    def decide(self, tick, sources, z, legal, method):
        target = bits = None
        status = 'none'
        if method not in ('raw', 'static'):
            mode = 'box' if method == 'rank' else method
            idx = tick, sources
            addr = idx, mode, z[MASS].tobytes()
            if addr not in self.estimates:
                if idx not in self.books:
                    self.books[idx] = Codebook(self.p, tick, sources, self.rule)
                self.estimates[addr] = self.books[idx].decode(z[MASS], mode)
            status, target, bits = self.estimates[addr]
        static = method == 'static'
        rank = method == 'rank' and target is not None
        idx = static, rank, z.tobytes(), None if target is None else target.tobytes()
        if idx not in self.head:
            self.head[idx] = infer(self.static if static else e.BASE, z, target, rank)
        q = self.head[idx]
        return e.action(q, legal), q, status, target, bits

    def infer(self, key, case, method):
        t = self.tree
        return self.decide(t.states[key]['tick'], self.traces[key][0],
                           self.observe(key, case), t.mask[key], method)

    def walk(self, case, method):
        t = self.tree
        actions = {}
        def rec(k):
            if k in actions:
                return
            actions[k] = a = self.infer(k, case, method)[0]
            if a in e.STOP:
                return
            children = t.children(k, a)
            flags = (None,) if len(children) == 1 else (False, True, True)
            for child, success in zip(children, flags, strict=True):
                trace = record(self.p, t.states[k]['tick'], self.traces[k], a, success)
                check(self.traces.setdefault(child, trace) == trace, 'trace conflict')
                audit(trace, t.states[child])
                rec(child)
        rec(t.root)
        return actions

    def policies(self, report):
        plans = []
        clean = self.walk('clean', 'raw')
        for case in CASES:
            raw = self.walk(case, 'raw')
            for method in METHODS:
                actions = self.walk(case, method)
                row = report[case, method]
                row['clean_plans_changed'] += int(actions != clean)
                row['raw_plans_changed'] += int(actions != raw)
                row['own_states'] += len(actions)
                for k in actions:
                    _, q, status, target, bits = self.infer(k, case, method)
                    x, z = self.tree.raw[k], self.observe(k, case)
                    diagnostics(row, x, z, self.tree.states[k], status, target, bits)
                    if method == 'rank':
                        other, q0, *_ = self.infer(k, case, 'box')
                        row['rank_q_max'] = max(row['rank_q_max'], float(np.max(abs(q - q0))))
                        row['rank_flips'] += int(actions[k] != other)
                flips = 0
                for k in clean:
                    a, q, *_ = self.infer(k, case, method)
                    diff = abs(q - self.infer(k, 'clean', 'raw')[1])
                    row['clean_prefixes'] += 1
                    row['belief_abs'] += float(diff[5] / 2)
                    mask = self.tree.mask[k][1:4]
                    row['legal_cont'] += int(mask.sum())
                    row['q_abs'] += float(diff[1:4][mask].sum())
                    flips += int(a != clean[k])
                row['flips'] += flips
                check(bool(flips) == (actions != clean), 'policy mismatch')
                if case == 'clean' and method != 'static':
                    check(actions == clean and not (row['q_abs'] or row['belief_abs'] or row['edit']),
                          'clean protection')
                plans.append(tuple(sorted(actions.items())))
        return plans


def diagnostics(row, x, z, state, status, target, bits):
    """Offline audit, never fed back to a later estimate."""
    row[status] += 1
    row['sensed_changed'] += int(not np.array_equal(z, x))
    v = z.copy()
    if status == 'edit':
        v[J] = target
        row['edit_wrong_history'] += int(bits != tuple(h['observation'] for h in state['history']))
        row['edit_wrong_target'] += int(not np.array_equal(v, x))
    row['remaining'] += int(not np.array_equal(v, x))
    row['multi'] += int(len(state['history']) >= 2)


def explore(p, rng, rule, report, witness):
    """Diagnostic trace and an exact alias with opposite first success."""
    for s, done in explorer(p, rng):
        x = e.view(e.BASE, p, s)
        book = Codebook(p, s['tick'], done, rule)
        for case in CASES:
            z = upset(p, s, x, case)
            for method in ('point', 'line', 'box'):
                row = report[case, method]
                status, target, bits = book.decode(z[MASS], method)
                diagnostics(row, x, z, s, status, target, bits)
                row['states'] += 1
        if len(done) == 1 and done[0] + p['read_delay'][done[0]] == s['tick']:
            other = deepcopy(s)
            other['history'][0]['observation'] = 1 - other['history'][0]['observation']
            other['last_symbol'] *= -1
            same = e.view(e.BASE, p, other)
            z = upset(p, s, x, 'invert')
            legal = e.CTX.legal(p, s)
            check(np.array_equal(same, z) and legal == e.CTX.legal(p, other), 'alias')
            a, b = (e.action(infer(e.BASE, v), legal) for v in (x, z))
            witness['identical_interface_pairs'] += 1
            witness['opposite_clean_action'] += int(a != b)
            witness['different_clean_features'] += int(not np.array_equal(x, z))
