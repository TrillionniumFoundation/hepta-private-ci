"""Rebuild R14 source heads with outer and inner account isolation."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
R14 = HERE.parents[1] / 'decentralized-cell-learning-r14-20261213' / 'circuit'
sys.path.insert(0, str(R14))
from route import C, F, K, N, X, active, bits, encode, np, readout, srcbit, test_overlap
from train import evaluate, expanded, teachers, t, d, obs, gold, idx, B, nb, g


def build(h):
    # For the outer test fold use K!=h. Within training, hold out both h and the scored fold.
    test_overlap()
    out = np.empty((N, 4, C-1), '<i2')
    for v in range(5):
        train = (K != h) & (K != v)
        ids = np.flatnonzero(K == v)
        for j, bit in enumerate(bits):
            tr = np.flatnonzero(train & (srcbit == bit))
            assert not set(g[tr]) & set(g[ids])
            out[ids, j] = encode(X[ids] @ readout(tr))
    return out
