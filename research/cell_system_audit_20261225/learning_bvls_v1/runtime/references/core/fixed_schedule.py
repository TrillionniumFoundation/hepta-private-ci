"""Data-independent PCG64 streams. Exact NumPy/source lock must be checked by caller."""
import numpy as np

SEEDS = tuple(range(20261223101, 20261223109))
Q = 1 << 24
NUMPY_VERSION = "2.3.5"

def require(ok, message):
    if not ok:
        raise ValueError(message)

def stream(seed, role, generation, epoch):
    require(np.__version__ == NUMPY_VERSION, "frozen NumPy version")
    require(type(seed) is int and seed in SEEDS, "fixed seed")
    require(type(role) is int and role in (0, 1, 2, 3), "stream role")
    require(type(generation) is int and generation in (0, 1, 2), "generation")
    require(type(epoch) is int and 0 <= epoch < 4, "epoch")
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence([seed, role, generation, epoch])))

def initial_head(seed):
    signs = (2 * stream(seed, 0, 0, 0).integers(0, 2, size=24, dtype=np.int64) - 1).tolist()
    plastic = (2 * stream(seed, 1, 0, 0).integers(0, 2, size=24, dtype=np.int64) - 1).tolist()
    return {
        "query_q24": [int(x) * (Q // 2) for x in signs[:12]],
        "key_q24": [int(x) * (Q // 2) for x in signs[12:]],
        "theta_q24": [int(x) * (Q // 64) for x in plastic] + [Q // 2],
    }

def epoch_permutation(seed, generation, epoch):
    require(type(generation) is int and generation in (1, 2), "learning generation")
    return [int(x) for x in stream(seed, 2, generation, epoch).permutation(256)]

def two_sided_directions(seed, generation, epoch):
    require(type(generation) is int and generation in (1, 2), "learning generation")
    require(type(epoch) is int and epoch in (0, 1), "two-sided two epochs")
    draws = stream(seed, 3, generation, epoch).integers(0, 2, size=(16, 25), dtype=np.int64)
    return [[2 * int(x) - 1 for x in row] for row in draws]

def schedule(seed):
    return {
        "schema": "hepta.learn.har.schedule.v1", "seed": seed,
        "numpy_version": NUMPY_VERSION, "bit_generator": "PCG64",
        "seed_sequence": "[seed,role,generation,epoch]",
        "initial": initial_head(seed),
        "generations": [
            {"generation": g, "permutations": [epoch_permutation(seed, g, e) for e in range(4)],
             "two_sided_directions": [two_sided_directions(seed, g, e) for e in range(2)]}
            for g in (1, 2)
        ],
        "initialization_is_label_independent": True,
        "task_data_reads": 0, "model_forwards": 0,
    }
