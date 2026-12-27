"""Seal the calibration and scripts before generating the held-out test."""
from collections import Counter, defaultdict
from hashlib import sha256
import argparse
import sys

from sensor import e, np, check, ROOT, HERE, TINY, HALF
from bench import CASES, METHODS, ARMS, Trial, explore, calibrate, ev
sys.path.insert(0, str(ROOT / 'e6_uncertainty'))
import exact

SEED, EXPLORE = 2012168073, 2012168074
WORLDS, TRACE, GROUPS = 1024, 256, 16
FILES = [HERE / name for name in ('PROTOCOL.md', 'sensor.py', 'bench.py', 'run.py')]
FILES.extend([ROOT / name for name in ('e6_protect/pairs.py', 'e6_protect/evaluate.py',
                                        'e6_uncertainty/exact.py', 'reproduction/wsp4vla.py')])
FILES.extend([e.PINS, e.FILE])
SEAL, RESULTS = HERE / 'seal.json', HERE / 'results.json'


def seal(info):
    src = {path.relative_to(ROOT).as_posix(): e.sha(path.read_bytes()) for path in FILES}
    return e.pack(dict(sources=src, fit=info, cases=CASES, methods=METHODS, epsilon=[TINY, HALF],
                       seed=SEED, explore_seed=EXPLORE, n=WORLDS, trace=TRACE, groups=GROUPS)) + b'\n'


def combined(groups, exclude=None):
    b = exact.Bucket()
    for i, group in enumerate(groups):
        if i != exclude:
            b.append(group)
    return b.law()


def table(blocks, arms, exclude=None):
    return exact.Table([[combined(g, exclude) for g in blocks[arm]] for arm in arms])


def bounds(t, i, j, identical):
    a, b = t.pure(i), t.pure(j)
    if identical:
        check((a.lines, a.starts) == (b.lines, b.starts), 'equal plans, differing laws')
        b = a
    return exact.gap_box(a, b, t.error)


def describe(case, blocks, diagnostics, same):
    arms = [(case, m) for m in METHODS]
    t = table(blocks, arms)
    rows = {}
    for i, arm in enumerate(arms):
        row = dict(diagnostics[arm])
        row['belief_mae'] = row.pop('belief_abs') / row['clean_prefixes']
        row['q_mae'] = row.pop('q_abs') / row['legal_cont']
        c = t.pure(i)
        row.update(J=[float(c(0)), float(c(1))],
                   gain=[float(c(p) - t.pure(0)(p)) for p in (0, 1)],
                   extras=t.extras(exact.unit(i, t.n)), n_knots=len(c.knots),
                   worst=bounds(t, i, 0, not row['raw_plans_changed']))
        if arm[1] == 'box':
            row['vs_static'] = bounds(t, i, 1, same[case, 'static'])
            row['identical_to_rank'] = same[case, 'rank']
        rows[arm[1]] = row
    drops = []
    for j in range(GROUPS):
        leave = table(blocks, [(case, 'raw'), (case, 'box')], j)
        same_excluding = all(same[case, b] for b in range(GROUPS) if b != j)
        d = bounds(leave, 1, 0, same_excluding)
        drops.append(d['box'])
    return dict(rows=rows, leave_box=drops, quantization_error=str(t.error))


def study(rule, static, digest):
    frozen = seal(calibrate()[2])
    fit = e.json.loads(frozen)['fit']
    check(WORLDS % GROUPS == 0 and SEAL.read_bytes() == frozen and digest == e.sha(frozen),
          'unsealed')
    check(rule == fit['rule'] and e.sha(static.network['w1'].tobytes()) == fit['w1_sha'],
          'unsealed estimator')
    blocks = {a: [[exact.Bucket() for _ in range(GROUPS)] for _ in ev.LAWS] for a in ARMS}
    rng = np.random.default_rng(EXPLORE)
    report, diag, alias = defaultdict(Counter), defaultdict(Counter), Counter()
    scores = ev.load_scoring()
    graph = sha256()
    n_unique = 0
    same = defaultdict(lambda: True)
    original = e.sha(e.NET['w1'].tobytes())
    for i, p in enumerate(e.worlds.sample(SEED, WORLDS, 'sensor')):
        b = i // (WORLDS // GROUPS)
        tr = Trial(p, rule, static)
        plans = tr.policies(report)
        by_arm = dict(zip(ARMS, plans, strict=True))
        for case in CASES:
            for idx, other in [(b, 'raw'), ('static', 'static'), ('rank', 'rank')]:
                same[case, idx] &= by_arm[case, 'box'] == by_arm[case, other]
        graph.update(e.pack(plans))
        n_unique += len(set(plans))
        for l, law in enumerate(scores):
            oracle = e.CTX.Oracle(p, law, e.MODEL['confusion'])
            vals = {plan: exact.Bucket().put(*ev.payoff(tr.tree, oracle, plan))
                    for plan in dict.fromkeys(plans)}
            for arm, plan in by_arm.items():
                blocks[arm][l][b].append(vals[plan])
        if i < TRACE:
            explore(p, rng, rule, diag, alias)
    check(original == e.sha(e.NET['w1'].tobytes()) and
          np.array_equal(e.NET['w1'], e.MODEL['network']['w1']), 'base changed')
    return dict(seal=digest, n=WORLDS, tested=WORLDS * len(ARMS), unique=n_unique,
                plan_digest=graph.hexdigest(), laws=ev.LAWS, alias=alias,
                bounds_scale=exact.S, extra_columns=['calls', 'fee', 'hit', 'read', 'repair'],
                diagnostic_paths={'/'.join(k): v for k, v in diag.items()},
                study={case: describe(case, blocks, report, same) for case in CASES})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['seal', 'score', 'verify'])
    cmd = parser.parse_args().command
    rule, static, info = calibrate()
    b = seal(info)
    if cmd == 'seal' and not SEAL.exists():
        with SEAL.open('xb') as f:
            f.write(b)
    check(b == SEAL.read_bytes(), 'seal mismatch')
    print('seal', e.sha(b), flush=True)
    if cmd != 'seal':
        data = e.pack(study(rule, static, e.sha(b))) + b'\n'
        if cmd == 'score' and not RESULTS.exists():
            with RESULTS.open('xb') as f:
                f.write(data)
        check(data == RESULTS.read_bytes(), 'result mismatch')
        print('results', e.sha(data))


if __name__ == '__main__':
    main()
