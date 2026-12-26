"""Moving-boundary identifiability and genuine Torch gradient qualification."""
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import torch

from persistent import Grid, Observation, PersistentWrite
from torch_reference import TorchWrite


def fisher(model, weights):
    value, derivative, _ = model.state(weights, gradient=True)
    total = value.sum(axis=(1, 2))
    positive = value[:, 1, :].sum(axis=1)
    dtotal = derivative.sum(axis=(1, 2))
    dpositive = derivative[:, 1, :, :].sum(axis=1)
    probability = positive/total
    jacobian = dpositive/total[:, None]-positive[:, None]*dtotal/total[:, None]**2
    information = jacobian.T @ (jacobian/(probability*(1-probability))[:, None])
    return probability, jacobian, np.linalg.eigvalsh(information)


def run():
    started = time.perf_counter()
    torch.set_num_threads(1)
    rng = np.random.default_rng(249713)
    grid = Grid(.1, 16, .3, .45, 1.2)
    features = rng.uniform(-.5, .5, (12, 4, 3))
    features[:, :, 0] = .5
    symbols = rng.choice([-1., 1.], (12, 5))
    symbols[:, 0], symbols[:, 1], symbols[:, 2] = -1, 1, -1
    durations = rng.uniform(.2, .65, (12, 4))
    observation = Observation(features, durations, symbols, np.ones(12))
    parity = []
    for memory in ("persistent", "restart"):
        model = PersistentWrite(observation, grid, memory=memory)
        ad = TorchWrite(model)
        for weights in [np.zeros(3), np.array([.1, -.2, .3]), np.array([-.3, .2, -.1]),
                        np.full(3, .6), np.full(3, -.6), np.array([.10125, 0., 0.])]:
            fa, ga = model.objective_gradient(weights)
            fb, gb = ad.objective_gradient(weights)
            error = float(np.max(np.abs(ga-gb)))
            assert abs(fa-fb) < 1e-11 and error < 5e-11
            parity.append({"memory": memory, "weights": weights.tolist(),
                           "objective_error": abs(fa-fb), "maximum_gradient_error": error})
    model = PersistentWrite(observation, grid)
    p, jacobian, eigenvalues = fisher(model, [.2, -.1, .3])
    assert eigenvalues.min() > 1e-4 and np.linalg.matrix_rank(jacobian) == 3
    redundant = np.stack((features[:, :, 0], -features[:, :, 0]), axis=-1)
    confounded = PersistentWrite(Observation(redundant, durations, symbols, np.ones(12)), grid)
    w = np.array([.2, .1])
    p0, j0, e0 = fisher(confounded, w)
    p1 = fisher(confounded, w+np.array([.15, .15]))[0]
    gauge_error = float(np.max(np.abs(p0-p1)))
    gauge_derivative = float(np.max(np.abs(j0 @ np.ones(2))))
    assert gauge_error < 1e-12 and gauge_derivative < 1e-12 and abs(e0[0]) < 1e-12
    root = Path(__file__).resolve().parent
    result = {"schema": "hcsn.persistent_passage.learning_checks.v1", "torch_version": torch.__version__,
              "dtype": "float64", "real_ad_parity": parity,
              "identified_fixture": {"fisher_eigenvalues": eigenvalues.tolist(),
                                     "probability_jacobian_singular_values": np.linalg.svd(jacobian, compute_uv=False).tolist(),
                                     "probability_range": [float(p.min()), float(p.max())]},
              "exact_gauge_fixture": {"fisher_eigenvalues": e0.tolist(), "probability_difference": gauge_error,
                                      "null_direction_jacobian_error": gauge_derivative,
                                      "gauge_direction": [1., 1.]},
              "scope": "fixed finite grid, conditional truncated law; local identified fixture is not a global theorem",
              "source_sha256": {name: hashlib.sha256((root/name).read_bytes()).hexdigest()
                                 for name in ("persistent.py", "torch_reference.py", "check_learning.py")},
              "elapsed_seconds": time.perf_counter()-started}
    (root/"CHECKS_LEARNING.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    run()
