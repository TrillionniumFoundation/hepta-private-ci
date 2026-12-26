"""Observation-prefix plans. Only the E6 policy and its learned law are visible."""
from __future__ import annotations
from edits import (BASE, CTX, MODEL, OWN, ARMS, NONE, FAIL, LABELS, PIN, Counter,
                   np, context, worlds, codec, sha256, time, F, action, logit,
                   next_state, inputs, tree, submit, force, local_belief,
                   local_dual, write_rows)

NUISANCE = worlds.sample(53419987264, 32, 'root_cf')


def initialize(edits):
    global STATIC
    STATIC = {k: write_rows(3, v)[0] for k, v in edits.items()}


def root_logit(p, check=False):
    """Interventions on schedules that cannot change the exogenous label."""
    root = CTX.initial(p)
    pred = BASE.predict(p, root)
    nuisance = [dict(q, duration=p['duration'], drive=p['drive'],
                     prior_distance=p['prior_distance']) for q in NUISANCE]
    public = np.asarray([CTX.public_features(q, root) for q in nuisance])
    suffix = np.broadcast_to(np.r_[pred['mass'], pred['bank']], (len(public), 42))
    x = np.column_stack((public, suffix))
    n = BASE.network
    h = np.tanh(x@n['w1'].T+n['b1'])
    mean = float((h@n['w2'][3]+n['b2'][3]).mean())
    if check:
        ys = [BASE.predict(q, CTX.initial(q)) for q in nuisance]
        assert all(y['bank'] == pred['bank'] for y in ys)
        assert abs(np.mean([y['logit'] for y in ys])-mean) < 1.e-13
    return mean-logit(pred['bank'][7])


def terminal(p, s, a, pred, root_delta, audit, counts):
    h = inputs(p, s, pred)
    teacher = pred['bank'][7]
    cf = 4 + int(logit(teacher)+root_delta > 0)
    opts = dict(learned=submit(teacher), counterfactual=cf)
    for k, actor in STATIC.items():
        opts[k] = submit(actor.predict(p, s)['belief'])
    for k in ('dual', 'belief'):
        opts[k] = a
        if opts['learned'] == a:
            continue
        counts[k+'_requested'] += 1
        try:
            if k == 'dual':
                b, receipt = local_dual(pred, h, teacher)
            else:
                b, receipt = local_belief(p, s, pred, h, teacher)
        except ValueError:
            counts[k+'_fallback'] += 1
            continue
        if b != opts['learned']:
            counts[k+'_rounding_fallback'] += 1
            continue
        opts[k] = b
        counts[k+'_committed'] += 1
        audit.append((k, receipt))
    opts['consensus'] = opts['belief'] if cf == opts['learned'] else a
    counts['consensus_flips'] += int(opts['consensus'] != a)
    return opts


def folded(path, leaves):
    for end in range(len(path)+1):
        if len({a for other, _, a, _ in leaves if other[:end] == path[:end]}) == 1:
            return end
    raise AssertionError('missing terminal')


def replay(p, s, block):
    fee = F(0)
    for a, event in block:
        z = next_state(p, s, a, event)
        fee += F(z['charges']-s['charges'])
        s = z
    return s, fee


def comparable(s):
    return dict(s, charges=None, history=[dict(h, source_tick=None) for h in s['history']])


def swap(p, s, original, edit, audit, counts):
    """At most one request can be delivered during a single block."""
    first, last = original[-2:]
    if (first[0], last[0]) not in ((1, 2), (2, 1)):
        return original
    i = s['tick']+len(original)-2
    if p['read_delay'][i:i+2] != [2, 1]:
        return original
    # Compare the declared prices first. Identical prices can exhibit a
    # spurious local saving from summing the same fees in a different order.
    earlier, later = p['read_price'][i:i+2]
    old_price, new_price = (earlier, later) if first[0] == 2 else (later, earlier)
    if new_price >= old_price:
        return original
    t, _ = replay(p, s, original[:-2])
    if not CTX.legal(p, t)[2]:
        return original
    alternate = ((last[0], NONE), (first[0], FAIL))
    for branch in (FAIL, 0, 1):
        u, old = replay(p, t, (first, (last[0], branch)))
        v, new = replay(p, t, (alternate[0], (first[0], branch)))
        assert comparable(u) == comparable(v)
        assert CTX.legal(p, u) == CTX.legal(p, v)
        assert BASE.predict(p, u)['q'] == BASE.predict(p, v)['q']
        if new >= old:
            return original
    if edit:
        counts['cheaper_pairs'] += 1
        staged = []
        try:
            for a, event in alternate:
                record = force(p, t, a)
                if record is not None:
                    staged.append(('schedule', record))
                t = next_state(p, t, a, event)
        except ValueError:
            counts['pair_rollback'] += 1
            return original
        assert staged
        audit.extend(staged)
        counts['pair_accepted'] += 1
        counts['schedule_patches'] += len(staged)
        counts['earlier' if last[0] == 2 else 'later'] += 1
    return original[:-2]+alternate


def scheduled(p, path, cache, edit, audit, counts):
    """Choose each block before seeing its ending event. Cache by prior history."""
    out = ()
    s = CTX.initial(p)
    start = 0
    for i, (a, event) in enumerate(path):
        if event == NONE:
            continue
        past = path[:start]
        proposed = path[start:i]+((a, FAIL),)
        key = (past, edit)
        if key in cache:
            origin, block = cache[key]
            assert origin == proposed
        else:
            block = proposed
            if len(proposed) >= 2:
                block = swap(p, s, proposed, edit, audit, counts)
            cache[key] = proposed, block
        block = block[:-1]+((block[-1][0], event),)
        out += block
        s, _ = replay(p, s, block)
        start = i+1
    return out+path[start:]


def check_policy(policy, path, final):
    """Same public observation prefix implies same next action."""
    history = ()
    for a, event in path+((final, NONE),):
        assert policy.setdefault(history, a) == a
        history += (event,)


def plan(p):
    t0 = time.process_time()
    leaves = tree(p)
    cache, counts, audit, rows = {}, Counter(), [], []
    policies = {arm: {} for arm in ARMS}
    offset = root_logit(p)
    law = CTX.Oracle(p, OWN, MODEL['confusion'])
    for path, end_state, a, pred in leaves:
        counts['leaves'] += 1
        assert abs(law.posterior(end_state)-pred['bank'][7]) < 2.e-13
        first = max((i+1 for i, (_, e) in enumerate(path) if e != NONE), default=0)
        prefix = path[:first]
        full = path[:folded(path, leaves)]
        last = terminal(p, end_state, a, pred, offset, audit, counts)
        changed = scheduled(p, path, cache, True, audit, counts)
        decode = scheduled(p, path, cache, False, audit, counts)
        assert [e for _, e in path] == [e for _, e in changed] == [e for _, e in decode]
        plans = dict(e6=(path, a), suffix=(prefix, a), full_subtree=(full, a),
                     schedule=(changed[:first], a), schedule_decode=(decode[:first], a),
                     schedule_raw=(changed, a), combined=(changed[:first], last['consensus']))
        plans.update({k: (prefix, v) for k, v in last.items()})
        assert set(plans) == set(ARMS)
        fees = {}
        for block in {x for x, _ in plans.values()}:
            actual, fee = replay(p, CTX.initial(p), block)
            if len(block) >= first:
                ref, _ = replay(p, CTX.initial(p), path[:len(block)])
                assert comparable(actual) == comparable(ref)
                assert BASE.predict(p, actual)['q'] == BASE.predict(p, ref)['q']
            fees[block] = fee
        assert fees[full] <= fees[prefix] <= fees[path]
        assert fees[changed] <= fees[path]
        assert fees[decode[:first]] <= fees[changed[:first]] <= fees[prefix]
        assert first <= len(path)
        if changed != path:
            counts['rescheduled_paths'] += 1
            assert fees[changed] < fees[path] and fees[changed[:first]] < fees[prefix]
        metrics = []
        for arm in ARMS:
            trace, label = plans[arm]
            assert label in LABELS
            check_policy(policies[arm], trace, label)
            metrics.append((label, len(trace)+1, fees[trace]))
        rows.append((path, tuple(metrics)))
    frozen = [[(trace, a) for trace, a in sorted(policies[k].items())] for k in ARMS]
    token = sha256(context.canonical([p, frozen, audit]).encode()).hexdigest()
    assert sha256(codec.canonical(MODEL['network'])).hexdigest() == PIN
    return p, rows, token, counts, time.process_time()-t0
