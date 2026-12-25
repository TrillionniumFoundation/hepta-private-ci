"""Algebra qualification, not a VLA or Hepta performance experiment."""
from pathlib import Path
import hashlib
import json
import math
import resource
import time

import numpy as np
from threadpoolctl import threadpool_limits

from paired_projection import fit_projection


def run():
    started = time.monotonic()
    cpu0 = time.process_time()
    rng = np.random.default_rng(12252026)
    records = []
    with threadpool_limits(limits=1):
        for d, o, n, q in [(7, 3, 18, 1), (19, 5, 30, 3), (64, 11, 96, 2)]:
            w = rng.normal(size=(o, d)) / math.sqrt(d)
            x = rng.normal(size=(n, d))
            y = x + 0.3 * rng.normal(size=(n, d))
            k = rng.normal(size=(d // 2, d))
            inputs = [v.copy() for v in (w, x, y, k)]
            lam, alpha = 0.7, 2.3
            soft = fit_projection(w, x, y, k, copies=q, ridge=lam, protection=alpha)
            target = (y - x) @ w.T
            design = np.vstack((x / math.sqrt(q), math.sqrt(alpha) * k,
                                math.sqrt(lam) * np.eye(d)))
            targets = np.vstack((target / math.sqrt(q), np.zeros((k.shape[0] + d, o))))
            reference = np.linalg.lstsq(design, targets, rcond=None)[0]
            err = float(np.max(np.abs(reference.T - soft.delta)))
            assert err < 1e-11 and soft.normal_residual < 1e-10
            # Duplicate changed-clean pairs AND q; keep protected rows unchanged.
            duplicate = fit_projection(w, np.tile(x, (2, 1)), np.tile(y, (2, 1)), k,
                                       copies=q * 2, ridge=lam, protection=alpha)
            duplication_error = float(np.max(np.abs(duplicate.delta - soft.delta)))
            assert duplication_error < 1e-12
            hard = fit_projection(w, x, y, k, copies=q, ridge=lam,
                                  hard_protection=True)
            assert hard.protected_error < 1e-24
            radius = soft.edit_norm * 0.4
            budgeted = fit_projection(w, x, y, k, copies=q, ridge=lam,
                                      protection=alpha, radius=radius)
            assert budgeted.edit_norm <= radius * (1 + 1e-13)
            assert abs(budgeted.edit_norm - radius) < 1e-12
            assert budgeted.normal_residual < 1e-9
            assert all(np.array_equal(a, b) for a, b in zip(inputs, (w, x, y, k)))
            records.append({"d": d, "outputs": o, "paired_rows": n, "copies": q,
                            "augmented_lstsq_max_error": err,
                            "duplication_max_error": duplication_error,
                            "soft_objective": soft.objective,
                            "hard_protected_error": hard.protected_error,
                            "radius": radius, "actual_edit_norm": budgeted.edit_norm,
                            "radius_multiplier": budgeted.multiplier,
                            "normal_residual": budgeted.normal_residual})
        # A full-rank protected space leaves only zero, despite an attractive target.
        full = fit_projection(np.eye(3), np.eye(3), 2 * np.eye(3), np.eye(3),
                              ridge=1e-3, hard_protection=True)
        assert np.array_equal(full.delta, np.zeros((3, 3))) and full.feasible_nullity == 0
        zero = fit_projection(np.eye(3), np.eye(3), 2 * np.eye(3), np.eye(3), radius=0)
        assert np.array_equal(zero.delta, np.zeros((3, 3)))
        assert zero.multiplier is None and zero.normal_residual is None
        for invalid_radius in (-1.0, math.nan, math.inf):
            try:
                fit_projection(np.eye(3), np.eye(3), 2 * np.eye(3), np.eye(3),
                               hard_protection=True, radius=invalid_radius)
            except ValueError:
                pass
            else:
                raise AssertionError("full-rank nullspace skipped radius validation")
        # With mixed correlated features the right-hand operator order matters.
        x = np.array([[1., 2.], [2., 1.], [-1., 3.]])
        k = np.array([[2., 1.], [0., 3.]])
        w = np.array([[0.5, -0.7]])
        y = x + np.array([[1., -1.], [2., 1.], [0., 0.5]])
        right = fit_projection(w, x, y, k, ridge=0.4, protection=1.5)
        a = x.T @ x + 1.5 * k.T @ k + 0.4 * np.eye(2)
        b = x.T @ ((y - x) @ w.T)
        assert np.max(np.abs(a @ right.delta.T - b)) < 1e-13
        # Paired and permuted targets use identical marginals but disagree.
        paired = fit_projection(np.eye(2), x, y, k, ridge=0.4, protection=1.5)
        shuffled = fit_projection(np.eye(2), x, y[[2, 0, 1]], k, ridge=0.4, protection=1.5)
        paired_vs_shuffled = float(np.linalg.norm(paired.delta - shuffled.delta))
        assert paired_vs_shuffled > 0.1
        # Candidate validation failures are input-contract checks, not benchmark trials.
        invalid = []
        for key, bad in [("ridge", 0.0), ("protection", -1.0), ("copies", True),
                         ("radius", -1.0), ("nullspace_rtol", 0.0)]:
            kwargs = {key: bad}
            try:
                fit_projection(np.eye(2), x, y, k, **kwargs)
            except ValueError:
                invalid.append(key)
            else:
                raise AssertionError(key)
    return {"schema": "hepta-paired-projection-algebra-qualification-v1",
            "completed": True, "seed": 12252026,
            "scope": "synthetic algebra; no robot rollout or model-quality reproduction",
            "implementation_source": "independent NumPy implementation of the cited objective",
            "primary_paper": "https://arxiv.org/html/2612.41035v1",
            "upstream_inspected_commit": "d3696207de5e49d9a8e63f15f443beb96e433306",
            "upstream_code_imports": 0, "actual_model_forward_calls": 0,
            "gradient_training_steps": 0, "new_Hepta_worlds": 0,
            "cases": records, "full_rank_protection_forces_zero": True,
            "full_rank_invalid_radius_rejections": 3,
            "zero_radius_reports_nonregular_KKT_boundary": True,
            "paired_vs_permuted_target_edit_distance": paired_vs_shuffled,
            "invalid_inputs_rejected": invalid,
            "CPU_seconds": time.process_time() - cpu0,
            "wall_seconds": time.monotonic() - started,
            "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}


if __name__ == "__main__":
    result = run()
    root = Path(__file__).resolve().parent
    result["source_pins"] = {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
                             for name in ("paired_projection.py", "qualify_projection.py")}
    target = root / "PROJECTION_ALGEBRA_QUALIFICATION_V2.json"
    with target.open("x") as out:
        out.write(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
