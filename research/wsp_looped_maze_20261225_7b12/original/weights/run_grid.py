"""A faster runner for the maze network (networks/maze.npz), numpy only. Same weights and the same block as run.py, two
shortcuts that leave the answer unchanged:

1. Each cell attends only to the cells within 2 rows and 2 columns of it (a 5x5 square). In the written weights every
   head scores a cell by -100 x its squared distance to one neighbor of the query, so any cell outside the square
   scores at least 400 below the best one: its attention weight is below e^-400 (about 1e-174), too small to change
   a 64-bit sum.
2. It stops as soon as one loop leaves the whole state unchanged. The block is a fixed function, so the state can
   never change again, and the answer is the one the full R = 2 x (number of cells) loops give.

  python run_grid.py maze.txt
  python run_grid.py --random 30
A maze file has one row per line ("#" wall, " " open, "S", "G"); any side up to 128 (the size of the position tables).
"""
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run  # noqa: E402  (maze_check, random_input)


def load():
    z = np.load(os.path.join(HERE, "networks", "maze.npz"))
    W = {}
    for k in sorted({f.rsplit(".", 1)[0] for f in z.files}):
        shape = tuple(int(s) for s in z[k + ".shape"])
        a = np.zeros(math.prod(shape))
        a[z[k + ".idx"].astype(np.int64)] = z[k + ".val"]
        W[k] = a.reshape(shape)
    return W


def solve(W, rows, heads=((8, 8),) * 4, charset="# SGo"):
    """rows: n strings of n characters. Returns (answer rows, loops run)."""
    n = len(rows)
    r, c = np.divmod(np.arange(n * n), n)
    ch = np.array([charset.index(x) for row in rows for x in row])
    h = W["emb.row"][r] + W["emb.col"][c] + W["emb.char"][ch]
    dr, dc = np.meshgrid(np.arange(-2, 3), np.arange(-2, 3), indexing="ij")
    rr, cc = r[:, None] + dr.ravel()[None], c[:, None] + dc.ravel()[None]          # (cells, 25) window
    inside = (rr >= 0) & (rr < n) & (cc >= 0) & (cc < n)
    nb = np.where(inside, rr * n + cc, 0)
    for t in range(1, 2 * n * n + 1):
        Q, K, V = h @ W["L0.Wq"], h @ W["L0.Wk"], h @ W["L0.Wv"]
        outs, q0, v0 = [], 0, 0
        for dk, dv in heads:
            s = np.einsum("id,ijd->ij", Q[:, q0:q0 + dk], K[nb, q0:q0 + dk]) / np.sqrt(dk)
            s = np.where(inside, s, -np.inf)
            s = s - s.max(axis=1, keepdims=True)
            e = np.exp(s)
            outs.append(np.einsum("ij,ijd->id", e / e.sum(axis=1, keepdims=True), V[nb, v0:v0 + dv]))
            q0, v0 = q0 + dk, v0 + dv
        h2 = h + np.hstack(outs) @ W["L0.Wo"]
        h2 = h2 + np.maximum(h2 @ W["L0.W1"] + W["L0.b1"], 0.0) @ W["L0.W2"] + W["L0.b2"]
        if np.array_equal(h2, h):
            break
        h = h2
    ids = (h @ W["out.W"] + W["out.b"]).argmax(axis=1)
    out = "".join(charset[i] for i in ids)
    return [out[i * n:(i + 1) * n] for i in range(n)], t


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--random":
        arg = run.random_input("maze", int(sys.argv[2]))
        print("input:\n" + arg)
    elif len(sys.argv) == 2:
        arg = open(sys.argv[1]).read() if os.path.isfile(sys.argv[1]) else sys.argv[1]
        arg = arg[:-1] if arg.endswith("\n") else arg
    else:
        sys.exit(__doc__)
    rows = arg.split("\n")
    n = len(rows)
    rows = [row.ljust(n) for row in rows]
    t0 = time.time()
    ans, loops = solve(load(), rows)
    print("\n".join(ans))
    valid, shortest, smallest = run.maze_check("".join(rows), "".join(ans), n)
    print(f"check: valid path {valid}, shortest {shortest}, the D<L<R<U-smallest shortest path (dataset tie-break) "
          f"{smallest}; {loops} loops, {time.time() - t0:.1f} s")


if __name__ == "__main__":
    main()
