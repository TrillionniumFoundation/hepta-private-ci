"""Differential tests against a separate scalar 73-state backward pass."""
import hashlib
import math
import random
import subprocess
import sys

PRICES = (4, 8, 8, 16)


def encode(rows):
    return "".join(" ".join((key, repr(q), *cache)) + "\n" for key, q, cache in rows).encode()


def run(binary, rows, budget=216, should_fail=False):
    proc = subprocess.run([binary, str(budget)], input=encode(rows), capture_output=True, timeout=10)
    if should_fail:
        if proc.returncode == 0 or proc.stdout or b"panicked" in proc.stderr:
            raise AssertionError("invalid input must fail without a partial result or panic")
        return
    if proc.returncode != 0:
        raise ValueError(proc.stderr.decode()[:1024])
    val, used, *routes = proc.stdout.decode().split()
    return float(val), int(used), list(map(int, routes))


def structural_units(rows):
    # One joint atom per distinct successor at this state and action.
    # The immediate fee is identical across both innovations.
    return 3*sum(len({rows[j][0],rows[j+1][0]}) for j in range(1,73,2))


def oracle(gross):
    # E64 order. The comparison scan visits Emit, text, audio, image, video.
    vals, choice = list(gross), {}
    for i in reversed(range(9)):
        best, choice[i] = vals[i] - 1 / 256, -1
        for m in (0, 2, 1, 3):
            left = 8 * i + 2 * m + 1
            v = -math.log((math.exp(-vals[left]) + math.exp(-vals[left + 1])) / 2)
            v -= (PRICES[m] + 8 * (i == 0)) / 256
            if v > best + 1e-12:
                best, choice[i] = v, m
        vals[i] = best
    routes = []
    for code in range(4):
        i = 0
        for depth in (0, 1):
            if choice[i] == -1:
                break
            i = i * 8 + 1 + choice[i] * 2 + ((code >> depth) & 1)
        routes.append(i)
    return vals[0] - 1 / 8, routes


def check(binary):
    def word(k):
        return hashlib.sha256(str(k).encode()).hexdigest()
    rng = random.Random(20261224)
    hits, max_error = set(), 0.
    for case in range(160):
        rows = []
        for i in range(73):
            cache = [word(-k-1) for k in range(4)] if not i else rows[(i-1)//8][2].copy()
            if i:
                cache[((i-1)//2) % 4] = word(i)
            rows.append([word(1000+i), rng.random(), cache])
        if case == 0:
            for row in rows:
                row[1] = 1.0
        if case == 1:
            for i, row in enumerate(rows):
                row[1] = float(i in (3, 4, 5, 6))
        expected, paths = oracle([r[1] for r in rows])
        value, used, actual = run(binary, rows)
        max_error = max(max_error, abs(value-expected))
        if used != 216 or max_error > 2e-14 or paths != actual:
            raise AssertionError((case, expected, value, paths, actual))
        for i in actual:
            if i >= 9:
                i = (i-1)//8
            hits.add((i-1)//2 if i else -1)
    if len(hits) != 5:
        raise AssertionError("root action coverage")
    alias = rows.copy()
    for j in range(9,73,2):
        alias[j+1] = rows[j]
    val, units, ends = run(binary, alias)
    want, paths = oracle([r[1] for r in alias])
    if units != structural_units(alias) or units != 120 or ends != paths or abs(val-want)>2e-14:
        raise AssertionError("merged successors")
    run(binary, rows, 215, True)
    run(binary, rows[:-1], should_fail=True)
    rows[1][1] = float("nan")
    run(binary, rows, should_fail=True)
    rows[1][1] = 0.5
    rows[1][2][2] = word(111)
    run(binary, rows, should_fail=True)
    rows[1][2][2] = rows[0][2][2]
    rows[1][0] = rows[2][0]
    run(binary, rows, should_fail=True)
    print(dict(cases=160, routes=640, negative=5, max_error=max_error, root_coverage=len(hits)))


if __name__ == "__main__":
    check(sys.argv[1])
