"""Recreate each stored trajectory and report generalization by task and cluster."""
from atoms import *
new = np.zeros(N, bool)
composed = np.zeros(N, bool)
internal_pairs = np.zeros(N, bool)
for s, h, tr, te in F:
    new[te] = novel(tr, te)
    alphabet = {u for r in tr for u, _ in gold[r]}
    pairs = {e for r in tr for e in itertools.pairwise((a for a, _ in gold[r]))}
    for r in te:
        tokens = [op for op, _ in gold[r]]
        composed[r] = bool(new[r] and len(tokens) > 1 and (len(set(tokens)) > 1) and (set(tokens) <= alphabet))
        internal_pairs[r] = composed[r] and set(itertools.pairwise(tokens)) <= pairs
assert new.sum() == 985

def rowcheck(p):
    for e in ep:
        m = {}
        for r in range(e[5], e[5] + e[6]):
            seen = set()
            assert len(p[r]) <= 32
            for tool, raw in p[r]:
                j = symbols.index(inverse[tool])
                a = canonical(raw)
                assert a is not None and a == next((x for x in induced(m, r)[j] if (j, x) not in seen), None)
                seen.add((j, a))
                execute(m, r, j, a)

def count(p):
    hit = np.array([x == y for x, y in zip(p, gold, strict=True)])
    nc = np.array([len(y) for y in p])
    z = np.flatnonzero(hit & new)
    ids = [int(r) for r in z]
    return dict(hit=int(hit.sum()), active=int((hit & active).sum()), multi=int((hit & multi).sum()), false=int(((nc > 0) & ~active).sum()), calls=int(nc.sum()), novel=int((hit & new).sum()), mixed=int((hit & composed).sum()), seen_bigrams=int((hit & internal_pairs).sum()), teacher=[int((hit & (t == s)).sum()) for s in teachers], new_accounts=len(set(g[z])), new_tasks=len(set(q[z])), new_patterns=len(set((patterns[r] for r in ids))), novel_rows=[dict(row=r, source=t[r], user=g[r], task=q[r], program=patterns[r]) for r in ids])

def audit():
    out = {}
    for file in sorted(ROOT.glob('*.json.gz')):
        policy = json.loads(gzip.decompress(file.read_bytes()))
        rowcheck(policy)
        key = file.name.split('.')[0]
        out[key] = count(policy)
        print(key, [out[key][k] for k in ('hit', 'active', 'multi', 'false', 'calls', 'novel', 'new_accounts', 'new_tasks', 'mixed')])
    support = {}
    for label, z in [('novel', new), ('composed', composed), ('seen_bigrams', internal_pairs)]:
        support[label] = dict(rows=int(z.sum()), tasks=len(set(q[z])), accounts=len(set(g[z])), patterns=len(set((patterns[r] for r in np.flatnonzero(z)))))
    print(support)
    (ROOT / 'evaluation.json').write_text(json.dumps(dict(support=support, policies=out), indent=1))
if __name__ == '__main__':
    audit()
