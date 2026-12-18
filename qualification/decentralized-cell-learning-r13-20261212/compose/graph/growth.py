"""Paired graph-only effects on fixed model outputs, with subset attribution."""
from common import *
import argparse

def check_reference(mask, plans, th, ref):
    key = {'sources7': 'partial', 'direct': 'global'}.get(mask)
    if key is not None:
        assert ref[key + str(th)] == plans

def experiment(case, th, demands):
    _, ref = json.loads(gzip.decompress((ROOT / f'indirect_{case}.gz').read_bytes()))
    paths = {}
    observations = []
    sizes = {}
    for no, (s, h, tr, te) in enumerate(F):
        ix, _ = reduced(tr, case)
        variants, messages = graph_variants(ix, s)
        observations.append(messages)
        for mask, (m, mode) in variants.items():
            model, info = graph(m, (demands[0][te], demands[1][te]), mode)
            sizes.setdefault(mask, []).append(info)
            proposal = decode(te, model, 'skip' + str(th))
            path = paths.setdefault(mask, [None] * N)
            for r, p in zip(te, proposal, strict=True):
                path[r] = p
    out = {}
    z = {}
    for mask, path in paths.items():
        check_reference(mask, path, th, ref)
        rowcheck(path)
        a = stats_matrix(path)
        z[mask] = a
        hit = a[:, 0].astype(bool)
        cost = a[:, 1]
        out[mask] = dict(hits=int(hit.sum()), active=int((hit & active).sum()), multi=int((hit & multi).sum()), false=int((~active & (cost > 0)).sum()), calls=int(cost.sum()), utility=float(hit.sum() - cost.sum() / 16), novel=int((hit & new).sum()), edge=int((hit & flags['identity_item']).sum()), edge_emitted=sum((edge(p) for p in path)), teacher=[int(sum(hit[t == s])) for s in teachers], graph_sum=np.asarray(sizes[mask]).sum(0).tolist(), trajectory=hashlib.sha256(json.dumps(path, separators=(',', ':')).encode()).hexdigest())
    means = {}
    attribution = {}
    total = z['sources7']

    def by_mask(m):
        return z['sources' + str(m)]
    for width in range(4):
        means['sources' + str(width)] = np.mean([by_mask(m) for m in range(8) if m.bit_count() == width], axis=0)
    for divisor in (8, 4, 2):
        means['coverage_1_' + str(divisor)] = np.mean([z[f'cover{divisor}_{seed}'] for seed in seeds], axis=0)
    for key in ('order', 'direct', 'local4', 'local16'):
        means[key] = z[key].astype(float)
    # Six-fold scaled Shapley contributions for every training source, summed over held-out examples.
    raw = {s: np.zeros_like(total) for s in teachers}
    for no, (s, h, tr, te) in enumerate(F):
        available = [b for b in teachers if b != s]
        for j, src in enumerate(available):
            for m in range(8):
                if m >> j & 1:
                    continue
                coeff = (2, 1, 2)[m.bit_count()]
                raw[src][te] += coeff * (by_mask(m | 1 << j)[te] - by_mask(m)[te])
    assert np.array_equal(sum(raw.values()), 6 * (total - by_mask(0)))
    for source, w in raw.items():
        assert not w[t == source].any()
        attribution[source] = dict(exposure=int((t != source).sum()), hit_x6=int(w[:, 0].sum()), calls_x6=int(w[:, 1].sum()), utility_x96=int((w[:, 0] * 16 - w[:, 1]).sum()), multi_hit_x6=int(w[multi, 0].sum()))

    def paired(a):
        hit = a[:, 0]
        net = hit - a[:, 1] / 16
        delta = total - a
        d = delta[:, 0]
        dn = d - delta[:, 1] / 16
        allrows = np.ones(N, bool)
        return dict(hit=round(float(hit.sum()), 4), multi=round(float(hit[multi].sum()), 4), net=round(float(net.sum()), 4), gain_all=round(float(d.sum()), 4), gain_interval=account(d, allrows), net_interval=account(dn, allrows), multi_interval=account(d, multi), source=[round(float(d[t == s].sum()), 3) for s in teachers])
    return dict(summary=out, means={k: paired(v) for k, v in means.items()}, source_attribution=attribution, messages=observations)

def run():
    parser = argparse.ArgumentParser()
    parser.add_argument('--train', action='store_true')
    parser.add_argument('--record', action='store_true')
    flags = parser.parse_args()
    report = {}
    for case in cases:
        demands = load(case)
        if flags.train:
            reconstructed = train(case, write=False)
            assert all((np.array_equal(a, b) for a, b in zip(demands, reconstructed)))
        for th in thresholds:
            data = experiment(case, th, demands)
            report[case + str(th)] = data
            print(case, th, [(k, v['hit']) for k, v in data['means'].items()], flush=True)
    path = HERE / 'findings.json'
    content = json.dumps(report, separators=(',', ':'))
    if flags.record:
        path.write_text(content)
    else:
        assert json.loads(content) == json.loads(path.read_text())
    print('Graph-only interventions passed', flush=True)
if __name__ == '__main__':
    run()
