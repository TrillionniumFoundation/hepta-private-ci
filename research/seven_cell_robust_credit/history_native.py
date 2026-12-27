"""Independent policy and swap implementation driven by the HIA weight return."""
from array import array
import ctypes
from hashlib import sha256
import json
from pathlib import Path
import sys

from weightmoment_check import require, reference

HERE = Path(__file__).resolve().parent
N = 4096
WIDTH = N * 25
ZERO = 12


def read(file, rows):
    values = array("i")
    require(values.itemsize == 4)
    with file.open("rb") as f:
        values.fromfile(f, WIDTH * rows)
        require(not f.read(1))
    if sys.byteorder != "little":
        values.byteswap()
    return [values[k:k + WIDTH] for k in range(0, len(values), WIDTH)]


def gain(a, b, h, p, w, mode):
    pool = range(25)
    if mode.startswith("filter"):
        pool = [p] + [x for x in pool if b[x] > b[p]]

    def key(x):
        now = a[x] + b[x]
        if mode == "robustTwo":
            now = 2 * min(a[x] - a[p], b[x] - b[p])
        return (w * now + (0 if mode == "filterNow" else h[x]), x == p, -x)

    j = max(pool, key=key)
    return j if b[j] > b[p] else p


def decide(row, names, ab, gate):
    weight = [bytearray([2] * N) for _ in range(4)]
    paths = {key: [bytearray(N) for _ in range(4)] for key in names}
    swaps = {g: [bytearray(N) for _ in range(4)] for g in (2, 3)}
    fixed = dict(two=2, one=1, three=3, robustTwo=2, filterTwo=2, filterNow=1)
    for i in range(N):
        H = [0] * 25
        D = S = 0
        last = None
        for g in range(4):
            a, b = (ab[j][25*i:25*i+25] for j in (g, 4+g))
            for name in names:
                p = paths[name][g-1][i] if g else ZERO
                w = weight[g][i] if name == "learn" else fixed[name]
                paths[name][g][i] = gain(a, b, H, p, w, name)
            if g >= 2:
                k = 0
                for parent in (g-2, g-1):
                    for update in (g-1, g):
                        swaps[g][k][i] = gain(a, b, H, paths["learn"][parent][i],
                                              weight[update][i], "learn")
                        k += 1
                require(swaps[g][3][i] == paths["learn"][g][i])
            y = [x + z for x, z in zip(a, b, strict=True)]
            noise = sum((x-z-a[ZERO]+b[ZERO])**2 for x, z in zip(a, b, strict=True))
            if g in (1, 2):
                previous, old_noise = last
                D += sum((x-z-y[ZERO]+previous[ZERO])**2 for x, z in zip(y, previous, strict=True))
                S += old_noise + noise
                require(max(D, S) <= 2**53)
                w = gate(D, S, g+2)
                require(1 <= w <= 8 and w == reference(D, S, g+2))
                weight[g+1][i] = w
            H = [x+z for x, z in zip(H, y, strict=True)]
            last = y, noise
    digest = sha256()
    for g in range(4):
        digest.update(weight[g])
        for name in names:
            digest.update(paths[name][g])
        for swap in swaps.get(g, []):
            digest.update(swap)
    require(digest.hexdigest() == row["decisions"])
    return paths, swaps


def assess(expected, paths, swaps, future):
    c, r = future[:4], future[4]
    for arm in expected["arms"]:
        trace = paths[arm["name"]]
        deltas = [(c[g][25*i+trace[g][i]] - c[g][25*i+ZERO], g, i)
                  for g in range(4) for i in range(N)]
        down = [(d, g, i) for d, g, i in deltas if d < 0]
        require(arm["declines"] == len(down))
        require(arm["loss"] == -sum(d for d, _, _ in down))
        require(arm["maximum"] == max([-d for d, _, _ in down] + [0]))
        require(arm["held"] == sum(trace[g][i] == (trace[g-1][i] if g else ZERO)
                                   for _, g, i in down))
        require(arm["C"] == sum(c[g][25*i+trace[g][i]] for g in range(4) for i in range(N)))
        require(arm["R"] == sum(r[25*i+trace[-1][i]] for i in range(N)))
    for term in expected["contrasts"]:
        g = term["generation"] - 1
        k = 0 if term["parent"] == "old" else 2
        a, b = swaps[g][k:k+2]
        ds = [c[g][25*i+y] - c[g][25*i+x] for i, (x, y) in enumerate(zip(a, b, strict=True))]
        require(term["T"] == sum(ds) and int(term["Q"]) == sum(d*d for d in ds))


def replay(library, folder):
    require(sha256(library.read_bytes()).hexdigest() ==
            "75f8ea5ff1fc2f9139ff519b5c602d20d9b13f9ca0ed942d0c3b0835b5da5dff")
    gate = ctypes.CDLL(str(library.resolve())).moment_weight
    gate.argtypes = [ctypes.c_uint64] * 3
    gate.restype = ctypes.c_uint64
    lock = json.loads((HERE / "history_lock.json").read_bytes())
    frozen = []
    for row in lock["streams"]:
        ab = read(folder / (str(row["seed"]) + ".ab"), 8)
        frozen.append(decide(row, lock["arms"], ab, gate))
    # Only after verifying both decision commitments open the score files.
    results = json.loads((HERE / "history_results.json").read_bytes())
    for (paths, swaps), result, row in zip(frozen, results, lock["streams"], strict=True):
        require(result["seed"] == row["seed"])
        panel = read(folder / (str(row["seed"]) + ".cr"), 5)
        assess(result, paths, swaps, panel)
    return dict(hia_calls=4*N, actions=2*7*4*N, swaps=2*2*4*N,
                decisions=[row["decisions"] for row in lock["streams"]])


if __name__ == "__main__":
    print(json.dumps(replay(Path(sys.argv[1]), Path(sys.argv[2])), sort_keys=True, separators=(",", ":")))
