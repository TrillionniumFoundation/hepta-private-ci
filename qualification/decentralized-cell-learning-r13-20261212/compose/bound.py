"""Exact trajectory optimum with freely chosen tools but a fixed first-unused argument pointer."""
from audit import *

def freeze(m):
    return tuple(sorted(((k, tuple(v)) for k, v in m.items() if v)))

def thaw(key):
    return {k: list(v) for k, v in key}

def first(avail, j, used):
    return next((u for u in avail[j] if (j, u) not in used), None)

def follow(parent, r, target):
    m = thaw(parent)
    used = set()
    if len(target) > 32:
        return None
    for t0, a in target:
        if t0 not in inverse:
            return None
        j = symbols.index(inverse[t0])
        arg = canonical(a)
        if arg is None or arg != first(induced(m, r), j, used):
            return None
        used.add((j, arg))
        execute(m, r, j, arg)
    return freeze(m)

def pack(path):
    return [[T[symbols[j]], list(a) if isinstance(a, tuple) else a] for j, a in path]

def effects(parent, r):
    # All moves that alter future states are in the first five nonzero slots.
    # Terminal actions can be erased from misses without affecting any survivor's pointer.
    frontier = collections.deque([(parent, (), frozenset())])
    seen = {(parent, frozenset())}
    outputs = {}
    while frontier:
        key, path, used = frontier.popleft()
        if key not in outputs:
            outputs[key] = path
        if len(path) == 32:
            continue
        m = thaw(key)
        avail = induced(m, r)
        for j in range(1, 6):
            a = first(avail, j, used)
            if a is None:
                continue
            u = used | {(j, a)}
            new = m.copy()
            execute(new, r, j, a)
            v = freeze(new)
            if (v, u) not in seen:
                frontier.append((v, path + ((j, a),), u))
                seen.add((v, u))
    return (outputs, len(seen))

def optimum(e):
    states = {(): ((0, 0), [])}
    nstates = nodes = effects_count = 0
    possible = []
    for r in range(e[5], e[5] + e[6]):
        future = {}
        ok = 0
        nstates += len(states)

        def record(key, reward, p):
            updated = (score[0] + reward, score[1] - len(p))
            if key not in future or updated > future[key][0]:
                future[key] = (updated, earlier + [p])
        for key, (score, earlier) in states.items():
            target = follow(key, r, gold[r])
            if target is not None:
                record(target, 1, gold[r])
                ok = 1
            proposals, n = effects(key, r)
            nodes += n
            effects_count += len(proposals)
            for successor, actions in proposals.items():
                if successor != target:
                    record(successor, 0, pack(actions))
        states = future
        possible.append(ok)
    return (max(states.values(), key=lambda z: z[0]), possible, nstates, nodes, effects_count)

def verify(path):
    for e in ep:
        state = ()
        for r in range(e[5], e[5] + e[6]):
            state = follow(state, r, path[r])
            assert state is not None
    rowcheck(path)

def compute():
    total_score = cost = states = nodes = effects_count = 0
    allout = []
    possible = []
    for i, e in enumerate(ep):
        ((h, c), p), ok, s, n, u = optimum(e)
        total_score += h
        cost -= c
        states += s
        nodes += n
        effects_count += u
        possible.extend(ok)
        allout.extend(p)
        if i % 200 == 0:
            print(i, total_score, cost, states, nodes, effects_count, flush=True)
    verify(allout)
    a = count(allout)
    assert a['hit'] == total_score and a['calls'] == cost
    a.update(states=states, nodes=nodes, effects=effects_count, possible=sum(possible), novel_possible=int(np.dot(new, possible)), mixed_possible=int(np.dot(composed, possible)), seen_bigrams_possible=int(np.dot(internal_pairs, possible)))
    print({k: v for k, v in a.items() if k != 'novel_rows'})
    (ROOT / 'bound.json').write_text(json.dumps(a, indent=1))
    (ROOT / 'bound.gz').write_bytes(gzip.compress(json.dumps([allout, possible], separators=(',', ':')).encode(), mtime=0))
if __name__ == '__main__':
    compute()
