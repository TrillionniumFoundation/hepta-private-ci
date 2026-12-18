"""Compare terminal program completions with the original grammar on exactly the same DAG."""
from ceiling import *
from summary import novelty
from collections import Counter

def terminals(s, r, dom):
    # P,H,C,L are read-only with respect to this finite symbolic simulator.
    terms = []
    for key in ('p', 'h', 'c', 'L'):
        after = s.copy()
        terms += interp(key, obs[r], dom, after)
        assert after == s
    return terms

def dialogue(e):
    # Each mode separately stores the best matching/call-count lexicographic value at every memory state.
    modes = 3
    dom = 'O' if e[0] == 'retail' else 'R'
    states = {(): [(0, 0) for _ in range(modes)]}
    possible = []
    checked = 0
    for r in range(e[5], e[5] + e[6]):
        future = {}
        seen = [0] * modes
        target = gold[r]
        for key, scores in states.items():
            parent = {k: list(v) for k, v in key}
            proposals = []
            for c in viable(parent, r, dom):
                state = parent.copy()
                p = interp(grammar[c], obs[r], dom, state)
                after = freeze(state)
                # Choice 0 is the original program. Nonmatching extensions can never improve a continuation.
                proposals.append((after, p == target, len(p), 0))
                checked += 1
                if p == target or len(p) >= len(target) or p != target[:len(p)] or (len(target) - len(p) > 16):
                    continue
                tail = target[len(p):]
                q = terminals(state, r, dom)
                # Choice 1 allows one terminal token, 2 allows 0..16. Repetition permitted.
                if all((item in q for item in tail)):
                    proposals.append((after, True, len(target), 1 if len(tail) == 1 else 2))
            for after, hit, calls, mode in proposals:
                if after not in future:
                    future[after] = [(-1, 0)] * modes
                for ix in range(mode, modes):
                    a, b = scores[ix]
                    v = (a + int(hit), b - calls)
                    if v > future[after][ix]:
                        future[after][ix] = v
                    seen[ix] |= hit
        possible.append(seen)
        states = future
    return ([max((s[i] for s in states.values())) for i in range(modes)], possible, checked)

def main():
    scores = np.zeros((3, 2), int)
    seen = []
    checked = 0
    for i, e in enumerate(ep):
        z, w, v = dialogue(e)
        scores += z
        seen.extend(w)
        checked += v
        if i % 500 == 0:
            print(i, scores.tolist(), flush=True)
    novel = novelty()
    ids = np.asarray(seen, bool)
    assert np.array_equal(np.load(D / 'ceiling.npz')['possible'].astype(bool), ids[:, 0])
    assert ids.shape == (N, 3)
    missing = np.array([any((v is None for a, v in y)) for y in gold])
    assert np.array_equal(missing, [any((a not in inverse for a, v in y)) for y in gold])
    assert not ids[missing].any()
    assert scores[0].tolist() == [10593, -8052]
    result = dict(checked=checked, max_hits=scores[:, 0].tolist(), calls_at_max=(-scores[:, 1]).tolist(), possible=ids.sum(0).tolist(), possible_novel=ids[novel].sum(0).tolist(), absent=int(missing.sum()), absent_novel=int((missing & novel).sum()))
    np.savez_compressed(D / 'closure.npz', possible=ids, missing=missing, novel=novel)
    (D / 'closure.json').write_text(json.dumps(result, indent=1))
    print(result)
if __name__ == '__main__':
    main()
