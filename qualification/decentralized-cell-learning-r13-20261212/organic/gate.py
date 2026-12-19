"""Probe a sparse cross-source graph, with one resident teacher-specific head chosen in training."""
from train import *

def gate():
    x = np.zeros((N, C))
    base = x.copy()
    z = np.load(D / 'routes.npz')['single']
    for no, (source, h, tr, te) in enumerate(F):
        k0 = z[te, 4]
        assert len(set(k0)) == 1
        x[te] = np.load(D / f'tmp{h}.npy', mmap_mode='r')[te, np.flatnonzero(bits == k0[0])[0]]
        base[te] = np.load(D / f'v{no}.npz', allow_pickle=False)['scores']
    margin = np.sort(x[:, :-1], axis=1)
    policies = {'identity': np.array([bool(set(o[1]) & {'N', 'E', 'U'}) for o in obs]), 'args': np.array([bool(o[1]) for o in obs]), 'initial': np.isin(np.arange(N), B), 'uncertain': margin[:, -1] - margin[:, -2] <= 0.1}
    policies['union'] = policies['args'] | policies['uncertain']
    arms = {}
    for key, ask in policies.items():
        scores = x.copy()
        scores[ask] = base[ask]
        m = evaluate(np.arange(N), scores)
        edges = 1 + 2 * ask
        net = float(np.sum(m[:, 0] * 64 - m[:, 2] * 4 - edges) / 64)
        print(key, int(ask.sum()), [int(m[v, 0].sum()) for v in [np.ones(N, bool), active, multi]], int(m[~active, 1].sum()), int(m[:, 2].sum()), net)
        arms[key] = np.column_stack([m, edges])
    np.savez_compressed(D / 'gate.npz', **arms)
if __name__ == '__main__':
    gate()
