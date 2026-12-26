"""Check all selector ties, wire quantization and optional full reproduction."""
import json
import sys

from route import HERE, X, choose, encode, forward, np, packet, rank
from fallback import interpret, program, verify


def check():
    expected = json.loads((HERE / 'results.json').read_text())
    assert verify() == expected['hia']
    # Seven ordered levels realize every weak ordering of six gains and zero.
    # Vary which level denotes zero to cover every positive and negative split.
    lattice = np.indices((7,) * 6, dtype='i1').reshape(6, -1).T
    for zero in range(7):
        bids = lattice - zero
        packed = rank(bids)
        for mask in range(1, 8):
            actual = interpret(program(), packed | mask).astype(int) - 1
            assert np.array_equal(actual, choose(bids, np.array([1, 2, 4]) & mask > 0))
        assert not np.any(interpret(program(), packed))
    rng = np.random.default_rng(78651)
    weights = rng.normal(size=(X.shape[1], 41))
    ids = np.arange(len(X))
    for part in np.array_split(ids, 16):
        assert np.array_equal(encode(X[part] @ weights), forward(packet(part), weights))
    if '--train' in sys.argv:
        from report import run, summary
        assert summary(run()) == expected
    print('ok')


if __name__ == '__main__':
    check()
