"""Frozen E6, with local readout projections and no access to evaluation parameters."""
from __future__ import annotations
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'neuron_evidence'))
from experiment import (BASE, CTX, MODEL, OWN, codec, context, worlds, np, json,
                        Counter, F, sha256, time)

assert 'nominal_raw' not in MODEL
assert np.count_nonzero(BASE.network['w1'][:, 3]) == 0
BASE_WORDS = np.column_stack((BASE.network['w2'], BASE.network['b2']))
PIN = sha256(codec.canonical(MODEL['network'])).hexdigest()
R2 = F(25, 64)
RIDGE = 2.**-16
MARGIN = 2.**-16
NONE, FAIL = -2, -1
LABELS = (4, 5)
ARMS = ('e6', 'suffix', 'full_subtree', 'learned', 'dual', 'belief',
        'direct', 'adam', 'counterfactual', 'consensus', 'schedule',
        'schedule_decode', 'schedule_raw', 'combined')
LOG_FIELDS = ('mean', 'CVaR95', 'calls', 'J')


def action(p, s, pred):
    q = np.asarray(pred['q'])
    assert np.isfinite(q).all()
    return int(np.argmax(np.where(CTX.legal(p, s), q, -np.inf)))


def inputs(p, s, pred):
    x = np.r_[CTX.public_features(p, s), pred['mass'], pred['bank']]
    h = np.tanh(BASE.network['w1'] @ x + BASE.network['b1'])
    assert (BASE.network['w2'] @ h + BASE.network['b2'])[3] == pred['logit']
    return np.r_[h, 1.]


def submit(p):
    return 4 + int(p > .5)


def logit(p):
    assert 0. < p < 1.
    return np.log(p) - np.log1p(-p)


def receipt(old, saved):
    actual = sum(((F(float(y)) - F(float(x)))**2
                  for x, y in zip(old.flat, saved.flat, strict=True)), F(0))
    if actual > R2:
        raise ValueError('rounded parameter norm')
    return dict(saved_squared=str(actual), words=int(np.count_nonzero(
                old.view('u8') != saved.view('u8'))),
                saved_sha256=sha256(np.asarray(saved, dtype='<f8').tobytes()).hexdigest())


def write_rows(start, delta):
    """Round-trip just the edited words. Keep shared tensors immutable."""
    block = np.asarray(delta, dtype=float)
    if (start, block.shape) not in ((0, (3, 49)), (3, (1, 49))) or not np.isfinite(block).all():
        raise ValueError('wrong edit block')
    sl = slice(start, start + len(block))
    old = BASE_WORDS[sl]
    saved = old.copy()
    nz = block != 0
    saved[nz] = old[nz] + block[nz]
    saved = np.asarray(json.loads(codec.canonical(saved.tolist())))
    record = receipt(old, saved)
    net = MODEL['network'].copy()
    net['w2'], net['b2'] = list(net['w2']), list(net['b2'])
    net['w2'][sl], net['b2'][sl] = saved[:, :-1].tolist(), saved[:, -1].tolist()
    actor = CTX.deploy['NumpyPolicy'](dict(MODEL, network=net))
    words = np.column_stack((actor.network['w2'], actor.network['b2']))
    expected = BASE_WORDS.copy()
    expected[sl] = saved
    assert np.array_equal(words.view('u8'), expected.view('u8'))
    assert np.array_equal(actor.network['w1'].view('u8'), BASE.network['w1'].view('u8'))
    assert np.array_equal(actor.network['b1'].view('u8'), BASE.network['b1'].view('u8'))
    return actor, record


def rank_one(difference, h):
    return np.outer(difference, h)/(h @ h)


def local_belief(p, s, pred, h, target):
    delta = rank_one([float(logit(target))-pred['logit']], h)
    actor, record = write_rows(3, delta)
    updated = actor.predict(p, s)
    assert updated['q'][:4] == pred['q'][:4]
    assert abs(updated['belief']-target) < 2e-14
    return submit(updated['belief']), record


def local_dual(pred, h, target):
    before = np.asarray(pred['q'][4:])
    desired = np.array([1.-2*target, 2*target-1.])
    block = rank_one(desired-before, h)
    saved = np.asarray(json.loads(codec.canonical(block.tolist())))
    record = receipt(np.zeros_like(saved), saved)
    scores = before + saved @ h
    assert abs(scores-desired).max() < 2e-14
    return 4+int(np.argmax(scores)), record


def projection(q, legal, desired):
    """Euclidean projection in score space under fixed terminal scores."""
    assert desired in (1, 2, 3) and legal[desired]
    others = [a for a in (1, 2, 3) if a != desired and legal[a]]
    lo = max(q[0], q[4], q[5])+MARGIN
    x = q[desired]
    for i, u in enumerate(sorted((q[a]+MARGIN for a in others), reverse=True)):
        if x >= u:
            break
        x += (u-x)/(i+2)
    x = max(lo, x)
    d = np.zeros(3)
    d[desired-1] = x-q[desired]
    for a in others:
        d[a-1] = min(0., (x-MARGIN)-q[a])
    return d


def force(p, s, desired):
    pred = BASE.predict(p, s)
    if action(p, s, pred) == desired:
        return None
    d = projection(pred['q'], CTX.legal(p, s), desired)
    actor, record = write_rows(0, rank_one(d, inputs(p, s, pred)))
    updated = actor.predict(p, s)
    assert updated['q'][4:] == pred['q'][4:]
    if action(p, s, updated) != desired:
        raise ValueError('post-write replay')
    return record


def next_state(p, s, a, event):
    due = CTX.due_request(p, s, a)
    if due is None:
        assert event == NONE
        return CTX.successor(p, s, a)
    assert event in (FAIL, 0, 1)
    completion = dict(failure=True) if event == FAIL else dict(observation=event)
    return CTX.successor(p, s, a, dict(completion, observation_tick=due))


def probabilities(p, oracle, s):
    i = s['tick']
    r = oracle.belief(s) @ oracle.transitions[i] @ oracle.emissions[i]
    f = p['failure_probability']
    w = [F(f), F(float((1-f)*r[0])), F(float((1-f)*r[1]))]
    assert abs(float(sum(w))-1.) < 1e-11 and min(w) >= 0
    return [x/sum(w) for x in w]


def tree(p):
    """Each row retains the state and trace prefix ending at an E6 terminal."""
    out = []
    def walk(s, path):
        pred = BASE.predict(p, s)
        a = action(p, s, pred)
        if a in LABELS:
            out.append((path, s, a, pred))
            return
        assert a in (1, 2, 3)
        due = CTX.due_request(p, s, a)
        for event in ((NONE,) if due is None else (FAIL, 0, 1)):
            walk(next_state(p, s, a, event), path+((a, event),))
    walk(CTX.initial(p), ())
    return out


def leaf(p, path, oracle):
    s = CTX.initial(p)
    fee, prob = F(0), F(1)
    for a, event in path:
        if event != NONE:
            prob *= probabilities(p, oracle, s)[event+1]
        z = next_state(p, s, a, event)
        fee += F(z['charges']-s['charges'])
        s = z
    return s, fee, prob, F(oracle.posterior(s))


def example(p):
    t = time.process_time()
    law = CTX.Oracle(p, OWN, MODEL['confusion'])
    G, b = np.zeros((49, 49)), np.zeros(49)
    weight = C = 0.
    total = F(0)
    leaves = tree(p)
    for path, s, a, pred in leaves:
        state, fee, prob, target = leaf(p, path, law)
        assert state == s and abs(float(target)-pred['bank'][7]) < 2e-13
        total += prob
        h = inputs(p, s, pred)
        # Half of u(1-c)-u(-1-c), using eta=1.
        g = 1 + F(5, 2)*(fee-max(fee-2, F(0)))
        w = float(prob*g)
        y = logit(float(target))-pred['logit']
        G += w * np.outer(h, h)
        b += w * y * h
        C += w*y*y
        weight += w
    assert total == 1
    return G, b, C, weight, len(leaves), time.process_time()-t


def fit(rows):
    G, b, C, w, n, cpu = [sum(xs) for xs in zip(*rows, strict=True)]
    G, b, C = G/w+RIDGE*np.eye(49), b/w, C/w
    norm = (5/8)*(1-2.**-40)
    edits, report = {}, dict(rows=n, before=C, compile_cpu_s=cpu)
    for name in ('direct', 'adam'):
        t = time.process_time()
        if name == 'direct':
            vals, V = np.linalg.eigh(G)
            assert vals.min() > RIDGE/2
            rhs = V.T@b
            solve = lambda mu: V@(rhs/(vals+mu))
            lo, hi = 0., 1.
            if np.linalg.norm(solve(0.)) <= norm:
                hi = 0.
            else:
                while np.linalg.norm(solve(hi)) > norm:
                    hi *= 2
                for _ in range(90):
                    mid = (lo+hi)/2
                    if np.linalg.norm(solve(mid)) > norm:
                        lo = mid
                    else:
                        hi = mid
            x = solve(hi)
        else:
            x, m, v = np.zeros((3, 49))
            for j in range(1, 4097):
                g = 2*(G@x-b)
                m = .9*m+.1*g
                v = .999*v+.001*g*g
                x -= .01*(m/(1-.9**j))/(np.sqrt(v/(1-.999**j))+1.e-8)
                x *= norm/max(norm, np.linalg.norm(x))
        elapsed = time.process_time()-t
        actor, record = write_rows(3, x[None, :])
        actual = np.r_[actor.network['w2'][3], actor.network['b2'][3]]-BASE_WORDS[3]
        report[name] = dict(receipt=record, solver_cpu_s=elapsed,
                            gradients=0 if name == 'direct' else 4096,
                            objective=float(C+actual@(G@actual-2*b)))
        if name == 'direct':
            report[name].update(mu=float(hi), stationarity=float(
                np.linalg.norm(G@actual+hi*actual-b)))
        edits[name] = x[None, :]
    assert report['direct']['objective'] <= report['adam']['objective'] + 1.e-12
    return edits, report
