"""Exhaustive direct sorting, exact CPU optima, optional comparison with a CUDA matrix."""
import json
from pathlib import Path
import sys

import numpy as np

from circuit import HERE, digest
from evaluate import require
from shared import FIELD, optimal, robust, terms
from shared_cuda import K, extra


def generate(a, out):
    require(digest(a) == json.loads((HERE/"shared_lock.json").read_bytes())["audit"], "A digest")
    src = b"A_ONLY = "+a.read_bytes()+b"\n"+(HERE/"shared_cuda.py").read_bytes()
    with out.open("xb") as f:
        f.write(src)
    return digest(out)


def check(a, policy, target, gpu=None):
    pin = json.loads((HERE/"shared_lock.json").read_bytes())
    require(digest(a) == pin["audit"] and digest(policy) == pin["selection"], "binding")
    data = json.loads(a.read_bytes())
    selection = json.loads(policy.read_bytes())["rows"]
    vals = []
    analytic = []
    visits = 0
    for j, rows in enumerate(data+extra()):
        packed = [sum(t*FIELD**i for i, t in enumerate(terms(row))) for row in rows]
        expected = []
        for k in K:
            bits, value, price = optimal(packed, k)
            require(value == robust(rows, bits, k) >= 0, "best value")
            expected.append(value)
            if k == 1 and j < len(data):
                require(value == selection[j]["value"] and price == selection[j]["price"], "original")
        if j < len(data):
            # Direct enumeration of all surviving subsets with a sorted per-row loss list.
            exhaustive = [-1]*len(K)
            for bits in range(1<<len(rows)):
                visits += 1
                for i, k in enumerate(K):
                    exhaustive[i] = max(exhaustive[i], robust(rows, bits, k))
            require(exhaustive == expected, "subset optimum")
            vals.append(exhaustive)
        analytic.append(expected)
    require(len(vals) == 256 and visits == pin["subsets"], "coverage")
    matrix = np.array(analytic, dtype="<i8")
    with target.open("xb") as f:
        np.save(f, matrix, allow_pickle=False)
    if gpu is not None:
        other = np.load(gpu, allow_pickle=False)
        require(matrix.shape == other.shape and matrix.dtype == other.dtype and
                np.array_equal(matrix, other), "GPU")
    return dict(real_subsets=visits, budgets=K, active_tasks=len(data),
                maximum_groups=max(map(len, data)), cpu_optima=len(vals)*len(K),
                stress_subsets=sum(1<<len(rows) for rows in extra()), shape=list(matrix.shape),
                synthetic_optima=matrix.size-len(vals)*len(K), expected_sha256=digest(target),
                checked_against_gpu=gpu is not None)


if __name__ == "__main__":
    job = {"generate": generate, "check": check}[sys.argv[1]]
    print(json.dumps(job(*map(Path, sys.argv[2:])), sort_keys=True, indent=2))
