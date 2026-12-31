"""Independent NumPy controls for the projection theorem, not Torch qualification."""
import json
from pathlib import Path
import numpy as np


def main():
    w = np.zeros((32, 64), dtype=np.float64)
    w[:, :32] = np.eye(32)
    cases = []
    for n in (1, 16, 32, 33, 48, 64):
        wn = w[:, :n]
        _, s, vh = np.linalg.svd(wn, full_matrices=False)
        threshold = max(wn.shape) * np.finfo(np.float64).eps * s[0]
        basis = vh[s > threshold]
        p = basis.T @ basis
        q = np.eye(n) - p
        expected = np.diag([1.] * min(n, 32) + [0.] * max(n - 32, 0))
        assert np.array_equal(p, expected) and np.array_equal(wn @ q, np.zeros_like(wn))
        x = (np.arange(n) % 11 - 5) / 8.
        r = np.full(n, .3)
        repaired = p @ r + q @ x
        assert np.allclose(repaired - x, p @ (r - x), rtol=0, atol=2**-50)
        assert np.sum((repaired - x)**2) <= np.sum((r - x)**2) + 2**-40
        assert np.sum((q @ x - x)**2) <= np.sum(x*x) + 2**-40
        cases.append(n)
    # A dense two-coordinate subspace where the correction exits [-1,1].
    p = np.array([[.5, .5], [.5, .5]])
    x, r = np.array([.75, -.75]), np.array([1., 1.])
    y = p @ r + (np.eye(2) - p) @ x
    assert np.array_equal(y, np.array([1.75, .25]))
    clipped = np.clip(y, -1., 1.)
    assert np.sum((clipped - x)**2) <= np.sum((y - x)**2) <= np.sum((r - x)**2)
    # If the full 64-D projector were incorrectly used on a one-valid-sample frame,
    # x_padding could leak into the valid coordinate. The prefix matrix avoids it.
    assert np.array_equal(p @ np.array([0., 1.]), np.array([.5, .5]))
    prefix = np.array([[1.]])
    assert np.array_equal(prefix, np.eye(1))
    report = {"schema": "hepta.speech-representation.independent-local-algebra.v1", "status": "PASSED",
              "known_prefix_projection_sizes": cases, "dense_clipping_case_passed": True,
              "padding_leakage_counterexample_checked": True, "numpy_version": np.__version__,
              "production_Torch_code_executed": False, "real_checkpoint_loads": 0, "real_samples": 0,
              "scope": "independent public algebraic controls only; does not replace six frozen Torch controls"}
    target = Path(__file__).resolve().parent / "LOCAL_ALGEBRA_RESULT.json"
    with target.open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
