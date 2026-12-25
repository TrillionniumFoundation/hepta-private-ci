"""Enumerate all deterministic two-branch policies, including a binding margin."""
from tree_policy import np, itertools, GRID, K, FLAT, Law, solve, indices, require, lattice
from tree_risk import Tree


def exhaustive():
    # At dates 0 and 1 there is only one signal. At date 2 it separates into two.
    bits = np.array([[0, 1, 0, 1], [0, 1, 0, 1], [0, 1, 0, 0],
                     [0, 1, 1, 0], [0, 1, 1, 1]], np.float32)
    law = Law(Tree(bits[..., None], bits, "cpu"))
    xy = np.random.default_rng(2311).normal(size=(4, 5))
    y = np.zeros((K, 5, 4))
    for t in range(4):
        y[:, :, t] = .5+.1*xy[t]
        for j in range(min(t+1, 3)):
            target = np.where(bits[:, 2], 4, 0) if j == 2 else 2
            y[:, :, t] -= .02*(GRID[:, j, None]-target)**2
    good = np.ones((K, 4, 4), bool)
    good[:, law.tree.raw[2][law.tree.first] == 0, 2] &= ((GRID[:, 1]-GRID[:, 2]) <= 1)[:, None]
    # A different child can invalidate a whole calendar. All five fixed fractions survive.
    good[:, -1, 3] &= (GRID[:, 2] <= GRID[:, 0]+1)
    for moving in (False, True):
        answer = solve(law, y, good, moving)
        rows = []
        for q0, q1, l, h in itertools.product(range(5), repeat=4):
            ix = indices([[q0], [q1], [l, h]], law)
            if not good[ix, np.arange(4)].all():
                continue
            val = law.price(y[ix[law.leaf], np.arange(5)], moving)
            rows.append((val, l == h, l == h == q0 == q1))
        expected = (max(a for a, _, _ in rows), max(a for a, b, _ in rows if b),
                    max(a for a, b, c in rows if c))
        for k, target in zip(("value", "calendar_value", "fixed_value"), expected):
            require(abs(answer[k]-target) < 1.e-13, "exhaustive")
        require(answer["count"] == sum(b for _, b, _ in rows) and expected[0] > expected[1], "fit")
        print("policies", len(rows), "calendars", answer["count"], moving, expected)
        # Impossible futures can be overpriced arbitrarily without changing the root.
        y2 = y.copy()
        y2[~np.logical_and.accumulate(good[:, law.leaf], axis=2)] = 100.
        check = solve(law, y2, good, moving)
        require(check["choices"] == answer["choices"] and check["value"] == answer["value"], "mask")
    try:
        future = y.copy()
        future[-1, 0, 0] += 1.
        solve(law, future, good, True)
        raise AssertionError("accepted future action")
    except ValueError as e:
        require(str(e) == "future", "wrong error")


def trades():
    off = np.full((1, 4, 4), 100, np.int64)
    move = np.array([[89, -89, -91, 91], [78, -41, -78, 41], [4, 7, -7, -4],
                     [0, 0, 0, 0]], np.int64)
    on = off+np.diff(move, axis=0, prepend=np.zeros((1, 4), np.int64))
    require((on >= 0).all(), "initial")
    cap, good = lattice(on, off, [(0, 1, 2, 3), (0, 2, 1, 3), (0, 3, 1, 2)])
    require((cap[FLAT] >= 0).all() and (cap.sum(3) == 400).all() and good.all(), "lattice")
    for i, row in enumerate(GRID):
        d = (cap[i]-off).cumsum(1)[0]
        require((d[:3] == np.trunc(move[:3]*row[:, None]/4.)).all(), "signed")


if __name__ == "__main__":
    exhaustive()
    trades()
