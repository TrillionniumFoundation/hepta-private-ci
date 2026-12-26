"""Cross-fitted source summaries. Hold the same accounts out from every source."""
from train import *

def scores():
    for h in range(5):
        o = np.zeros((N, 4, C), dtype='f')
        for v in range(5):
            train = (K != h) & (K != v)
            ids = np.flatnonzero(K == v)
            for pos, bit in enumerate(bits):
                tr = np.flatnonzero(train & (srcbit == bit))
                W = readout(tr)
                o[ids, pos] = X[ids] @ W
        np.save(D / f'tmp{h}.npy', o)
        print('trained', h, flush=True)
if __name__ == '__main__':
    scores()
