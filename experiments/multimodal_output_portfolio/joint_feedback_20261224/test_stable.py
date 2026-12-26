"""Test all competitor directions, single-quantum boundaries, conservative ties and tree limits."""
from itertools import product
import numpy as np
from debit import UNIT
from stable import stable, workload
from stable_guard import allowance, gate, postpone, schedule_limit
from resource_opt import require


def run():
    rng = np.random.default_rng(144212)
    total = 0
    for k in range(12):
        n = 128
        prior = rng.dirichlet(np.full(27, .35), size=(n, 8))
        head = rng.dirichlet(np.full(27, .12), size=(n, 8))
        units = rng.integers(0, UNIT+1, (n, 1, 1))
        now = prior+(head-prior)*(units/UNIT)
        if k == 0:
            prior[:] = now[:] = 1./27.
        x = now.reshape(n, -1)
        lim = allowance(x, prior.reshape(n, -1))
        if k == 0:
            require((lim == 0).all(), "tied positions")
        live = np.minimum(lim, UNIT-units.ravel())
        win = now.argmax(-1)
        # Maximum shift to every individual challenger, simultaneously at every position.
        for letter in np.eye(27):
            after = now+(letter-prior)*live[:, None, None]/UNIT
            require(np.array_equal(after.argmax(2), win), "robust text")
            total += n*8
        left = rng.integers(0, 15*UNIT+1, n)
        ok = gate(0, np.zeros(n, int), x, prior.reshape(n, -1), units.ravel(), left)
        exact = [stable(a, b, c) for a, b, c in zip(units.ravel(), left, lim, strict=True)]
        require(np.array_equal(ok, exact), "capacity")
    for bits in product((0, 1), repeat=3):
        indices = postpone(np.array([list(bits)+[1]], bool))[0]
        for i in range(4):
            require(indices[i] == next(j for j in range(i, 4) if j == 3 or bits[j]), "earliest")
    for _ in range(128):
        z = rng.integers(0, UNIT//5, (30, 4))
        c = schedule_limit(z/UNIT)
        for t in range(3):
            for j in range(2**(t+1)):
                seq = range(j << (3-t), (j+1) << (3-t))
                exact = max(sum(z[2**(s+1)-2+(q >> (3-s)), 0] for s in range(t+1, 4)) for q in seq)
                require(c[2**(t+1)-2+j] == exact, "all completions")
    for v in workload()["cases"]:
        a, b, limit = v["arguments"]
        if max(a, limit) <= UNIT and b <= 15*UNIT:
            require(stable(a, b, limit) == int(a+limit >= UNIT or b < 4*(limit+1)), "frontier")
    print(total)


if __name__ == "__main__":
    run()
