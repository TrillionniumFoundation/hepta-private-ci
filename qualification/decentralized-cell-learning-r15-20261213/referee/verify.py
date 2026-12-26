"""Read frozen R15 outputs only. No native libraries and no upstream imports."""
import ast
from collections import Counter, defaultdict
import csv
from fractions import Fraction as Q
from hashlib import sha256
from itertools import product
import json
from math import prod
from pathlib import Path
import sys

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent


def load(key):
    return json.loads((ROOT / (key + '.json')).read_text())


def arbitration(rows, history, first, cap):
    # The HIA assignment maximizes matching size, then minimizes the column
    # vector in row order. 4 is the unmatched marker. Enumerate directly.
    count = Counter()
    pairs = Counter()
    last = [None] * 4
    for step in history:
        count.update(step)
        pairs.update(zip(last, step))
        last = step
    order = [(first+i) % 4 for i in range(4)]
    groups = defaultdict(list)
    for j in order:
        groups[last[j]].append(j)
    default = [None] * 4
    staged, staged_pairs = count.copy(), pairs.copy()

    def put(j, a):
        staged[a] += 1
        staged_pairs[last[j], a] += 1
        default[j] = a

    for prev, group in groups.items():
        cols = sorted(set().union(*(rows[i] for i in group)), key=lambda a: (count[a], a))
        opts = [[4] + [cols.index(a) for a in rows[j] if not pairs[prev, a]] for j in group]
        match = min((x.count(4), x) for x in product(*opts)
                    if len(set(x)-{4}) + x.count(4) == len(group))[1]
        for j, idx in zip(group, match, strict=True):
            if idx != 4:
                put(j, cols[idx])
    for j in order:
        if default[j] is None:
            put(j, min(rows[j], key=lambda a: (staged_pairs[last[j], a], staged[a], a)))

    def compare(xs):
        cost = dict(cap)
        for row, a in zip(rows, xs, strict=True):
            if a in cost:
                cost[a] = min(cost[a], row[a])
        return (-len(set(xs)-count.keys()), sum(cost.values()),
                -len(set(zip(last, xs))-pairs.keys()), sum(x != y for x, y in zip(xs, default)), xs)

    return min(product(*rows), key=compare)


def ferry():
    menus = ({2: 6}, {0: 5, 2: 6}, {1: 4, 2: 5})
    queue = [(s, r, (), {}, set()) for s in product(range(2), repeat=4) for r in range(4)]
    levels = [len(queue)]
    for t in range(4):
        children = []
        for state, r, hist, cap, covered in queue:
            rows = [menus[s] for s in state]
            step = arbitration(rows, hist, r+t, cap)
            updated = dict(cap)
            coverage = set(covered)
            choices = []
            for s, a in zip(state, step, strict=True):
                updated[a] = min(updated.get(a, 7), menus[s][a])
                if a != 2 or s == 2:
                    coverage.add(a)
                if a == 0 or (a == 2 and s == 2):
                    choices.append([2])
                elif a == 1 or (t == 0 and s == 0):
                    choices.append([1])
                else:
                    choices.append([0, 1])
            if t == 3:
                assert coverage == {0, 1, 2}
            children.extend((child, r, hist+(step,), updated, coverage) for child in product(*choices))
        queue = children
        levels.append(len(queue))
    assert load('focus/results')['abstract'] == {'7': levels[-1]}
    print('ferry histories including successor at depths 0..4', levels)


def audit_focus():
    # Two local alternatives per source. Test distributivity after a shared
    # update, then the existential condition for all pairs of source traces.
    for a, b, c, d, pre, other in product(range(4), repeat=6):
        merged = ((a | b) & pre) & ((c | d) & other)
        brute = 0
        for u, v in product([a, b], [c, d]):
            brute |= u & pre & v & other
        assert merged == brute
    assert {u & v for u, v in product([0, 1], [1])} == {0, 1}
    print('two-fact merge identities', 4**6)
    focus = load('focus/results')
    target = load('chain/equivalence')['domains']
    reduced, stress, recover = [load('focus/' + name) for name in ('exhaust', 'stress', 'recover')]
    assert set(reduced) == set(stress) == set(focus['panel']) == set(target)
    assert set(recover) == {'blocks', 'miconic'}
    roots = Counter()
    for group in product(range(8), repeat=4):
        rank = len(set(group))
        roots['sorted' if rank == 4 and tuple(sorted(group)) == group else str(rank)] += 4
    assert sum(roots.values()) == 16384
    for domain, row in stress.items():
        panel = focus['panel'][domain]
        assert panel['models'] == {target[domain]['fingerprint']: 4480}
        assert panel['compose'] == {str(panel['n']): 4480}
        assert reduced[domain]['roots'] == roots['sorted'] and not reduced[domain]['bad_frame_leaves']
        assert row['roots'] == sum(roots.values())
        bins = row['groups']
        assert {k: b['roots'] for k, b in bins.items()} == roots
        for b in bins.values():
            assert 0 <= b['all_good_2'] <= b['all_good_3'] <= b['all_good_4'] <= b['roots']
            assert all(b['all_bad_'+str(t)] + b['all_good_'+str(t)] <= b['roots'] for t in (2, 3, 4))
        distinct = [sum(bins[k]['all_good_'+str(t)] for k in ('sorted', '4')) for t in (3, 4)]
        assert distinct[1] == 6720
        good = [sum(b['all_good_'+str(t)] for b in bins.values()) for t in (2, 3, 4)]
        if domain in recover:
            ext = recover[domain]
            assert all(ext[k] == row[k] for k in ('groups', 'bad_frame_leaves', 'frame_leaves', 'concrete_paths'))
            assert ext['unresolved_4'] == row['bad_frame_leaves']
            assert sum(v for k, v in ext.items() if k.startswith('worst_unresolved_')) == row['roots']
            unresolved = [ext.get('unresolved_'+str(i), 0) for i in range(4, 8)]
            assert unresolved[-2:] == [0, 0]
            assert ext['menu_nodes'] - row['menu_nodes'] >= sum(unresolved)
            last = max(int(k.split('_')[-1]) for k in ext if k.startswith('worst_unresolved_'))
            assert ext['worst_unresolved_'+str(last)] == row['roots'] - good[-1]
            print(domain, 'unresolved histories 4..7', unresolved, 'last bad round', last)
        else:
            assert good[-1] == row['roots'] and row['bad_frame_leaves'] == 0
        print(domain, 'distinct good 3..4', distinct, 'all good 2..4', good)
    assert sum(int(next(iter(r['baseline']))) for r in focus['panel'].values()) == 84
    assert sum(r['n'] for r in focus['panel'].values()) == 127
    print('increasing frames and paths', *(sum(x[k] for x in reduced.values()) for k in ('frame_leaves', 'concrete_paths')))


def match_panel(groups):
    # Find all subsequences of the full anonymized order agreeing with the
    # archived (cards, correct-without-action) sequence. No external identity.
    users = defaultdict(list)
    with (ROOT/'retail/accounts.csv').open() as f:
        for row in csv.DictReader(f):
            if row['method'] == 'keep':
                users[int(row['anonymous_account'])].append(int(row['equal']))
    profile = {u: (len(v), sum(v)) for u, v in users.items()}
    assert len(profile) == 53 and sum(n for n, b in profile.values()) == 114
    sets, orders = [], []
    for seed, rows in enumerate(groups):
        order = sorted(profile, key=lambda u: sha256(f'retail/order/{seed}/{u}'.encode()).digest())
        wanted = [(r['n'], r['keep'][0]) for r in rows]

        def align(i, j):
            if j == len(wanted):
                yield frozenset()
            elif len(order)-i >= len(wanted)-j:
                yield from align(i+1, j)
                if profile[order[i]] == wanted[j]:
                    for suffix in align(i+1, j+1):
                        yield suffix | {order[i]}

        sets.append(set(align(0, 0)))
        orders.append(order)
    active, = set.intersection(*sets)
    assert len(active) == 42 and len(sets[0] & sets[1]) == 1
    assert all(n == b for u, (n, b) in profile.items() if u not in active)
    fixed = {}
    for order, rows in zip(orders, groups, strict=True):
        for u, row in zip((i for i in order if i in active), rows, strict=True):
            assert profile[u] == (row['n'], row['keep'][0])
            assert fixed.setdefault(u, row['keyword_reason']) == row['keyword_reason']
    print('anonymous panel alignments', list(map(len, sets)), 'common subsets', 1)


def wealth(gains):
    fixed = [prod(1+Q(4, 5*2**j)*g for g in gains) for j in range(1, 8)]
    current, total = Q(1), Q(0)
    for k, gain in enumerate(gains):
        grid = 1 << (k+1).bit_length()
        b = Q(max(0, min(grid//2, total*grid//(2*k))), grid) if k else Q(0)
        score = gain*Q(4, 5)
        current *= 1 + score*b
        total += score
    return (sum(fixed)+current)/8, fixed


def optimize(ideal, result):
    points = Counter(int(30*g) for g in ideal)
    assert {str(Q(k, 30)): n for k, n in points.items()} == result['histogram']
    values = sorted(points)
    size = tuple(points[x] for x in values)
    best = {}
    # Prefix counts only. The last account with p points contributes
    # score 2p/75. All scores here are nonnegative, the upper clip is idle.
    for seen in product(*(range(n+1) for n in size)):
        k = sum(seen)-1
        if k < 0:
            best[seen] = Q(1)
            continue
        total = sum(a*b for a, b in zip(seen, values))
        scale = 1 << (k+1).bit_length()
        options = []
        for j, p in enumerate(values):
            if seen[j]:
                old = seen[:j] + (seen[j]-1,) + seen[j+1:]
                numerator = ((total-p)*scale)//(75*k) if k else 0
                options.append(best[old]*(1+Q(2*p*numerator, 75*scale)))
        best[seen] = max(options)
    witness = list(map(Q, result['witness']))
    assert Counter(witness) == Counter(ideal)
    attained, fixed = wealth(witness)
    assert attained == (sum(fixed)+best[size])/8 == Q(result['optimum'])
    assert len(best) == result['states'] and float(attained) == result['maximum']
    loose = (sum(fixed)+fixed[0])/8
    assert attained <= loose < 20
    print('forward DP states', len(best), 'exact optimum', attained)
    print('optimum', float(attained), 'arbitrary eighth stake upper', float(loose))


def regression():
    # Check both production expressions without importing either repository.
    def expression(path, node, target):
        tree = ast.parse((ROOT/path).read_text())
        value, = (x.value for x in ast.walk(tree) if isinstance(x, node)
                  and ast.unparse(x.target if node == ast.AugAssign else x.targets[0]) == target)
        return compile(ast.Expression(value), path, 'eval')

    increment = expression('chain/power.py', ast.AugAssign, 'upper')
    ceiling = expression('online/use.py', ast.Assign, 'bound')
    context = {'__builtins__': {}, 'max': max, 'Q': Q, 'F': Q, 'prod': prod}
    probes = [[-Q(1, 3)], [Q(9, 10), -Q(1, 3)], [-Q(1), Q(0), Q(2, 7)]]
    for v in probes:
        expected = prod(1+Q(2, 5)*max(0, x) for x in v)
        a = prod(eval(increment, context, {'score': Q(4, 5)*x}) for x in v)
        b = eval(ceiling, context, {'v': v})
        assert type(a) is type(b) is Q and a == b == expected
        assert type(prod(1+2*max(x, 0)/5 for x in v)) is float
    print('signed Fraction regression paths', len(probes))


def audit_online():
    groups = load('online/groups')
    runs = load('online/results')['runs']
    use = load('online/use')
    assert len(groups) == len(runs) == len(use['rounds']) == 8
    match_panel(groups)
    checks = changed = 0
    for rows, run, scores in zip(groups, runs, use['rounds'], strict=True):
        assert len(rows) == 42 and sum(r['n'] for r in rows) == 95
        ideal = [Q(r['n']-r['keep'][0], r['n']) for r in rows]
        observations = {'perfect': ideal}
        for name in ('keep', 'host', 'reason', 'keyword_reason'):
            assert all(0 <= r[name][0] <= r['n'] and 0 <= r[name][1] <= 5 for r in rows)
            assert sum(r[name][0] for r in rows)+19 == run['totals'][name][0]
            assert sum(r[name][1] for r in rows) == run['totals'][name][2]
            if name == 'keep':
                assert run['totals'][name][2] == 0
                continue
            for price in (0, 1):
                observations[f'{name}_{price}'] = [
                    Q(32*(r[name][0]-r['keep'][0])-price*r[name][1], 32*r['n']) for r in rows]
        assert observations.keys() == scores.keys()
        for key, gains in observations.items():
            assert all(-Q(5, 4) <= x <= y for x, y in zip(gains, ideal, strict=True))
            assert Q(scores[key]['gain']) == sum(gains)/len(gains)
            assert scores[key]['capital'] == float(wealth(gains)[0])
            assert scores[key]['upper'] == float(prod(1+Q(2, 5)*max(0, g) for g in gains))
            legacy = prod(1+2*max(x, 0)/5 for x in gains)
            changed += float(legacy) != scores[key]['upper']
            checks += 1
    print('online score records', checks, 'maximum recorded writes per account',
          max(r[n][1] for rows in groups for r in rows for n in ('host', 'reason', 'keyword_reason')))
    assert changed == 12
    print('old implicit float differed in', changed, 'upper displays')
    optimize(ideal, use['all_orders'])


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    ferry()
    audit_focus()
    regression()
    audit_online()
