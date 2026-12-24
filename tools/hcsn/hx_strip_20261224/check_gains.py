"""Independent augmented least squares tests of the block gains on small matrices."""

import numpy as np
import torch

from grow_package import forward_selection, RIDGE


def check():
    rnd = np.random.default_rng(6440)
    worst = 0.0
    total = 0
    for count in (15, 67, 211):
        X = rnd.normal(size=(count, 64))
        X[:, 40:48] = X[:, 8:16] + 1e-8 * rnd.standard_normal((count, 8))
        X[:, 48:56] = 0.0
        Y = rnd.standard_normal((count, 4))
        chosen = forward_selection(torch.tensor(X), torch.tensor(Y), 5)

        def objective(ids):
            A = np.column_stack([X[:, 8 * j : 8 * (j + 1)] for j in ids])
            D = np.vstack([A, np.sqrt(count * RIDGE) * np.eye(A.shape[1])])
            R = np.vstack([Y, np.zeros((A.shape[1], Y.shape[1]))])
            W = np.linalg.lstsq(D, R, rcond=None)[0]
            return np.sum((D @ W - R) ** 2) / count

        kept = []
        last = np.sum(Y**2) / count
        for j, gain in chosen:
            trials = {k: objective(kept + [k]) for k in range(8) if k not in kept}
            worst = max(worst, trials[j] - min(trials.values()), abs(last - trials[j] - gain))
            total += len(trials)
            kept.append(j)
            last = trials[j]
    print("direct fits", total, "largest discrepancy", worst)
    assert total == 90 and worst < 1e-10


if __name__ == "__main__":
    torch.set_num_threads(1)
    check()
