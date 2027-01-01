"""Non-diagonal covariance and the risk metric under a genuine basis change."""
import argparse
import hashlib
import json
from pathlib import Path
import traceback
import numpy as np
from .finite_control import Profile, event_law, projection, roots


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(); args.output_dir.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).parent
    report = {"schema": "hepta.finite-ndu-basis-change.v1", "all_passed": False,
        "source_sha256": {n: hashlib.sha256((source/n).read_bytes()).hexdigest()
            for n in ("finite_control.py", "basis_change_check.py")}}
    try:
        p = Profile(); probability, xi = event_law(p)
        y = np.random.default_rng(291104).normal(size=(128, 8))
        a = np.diag([.5, .75, 1, 1.25, 1.5, 1.75, 2])+.15*np.diag(np.ones(6), 1)
        mean, z, _, _, _ = projection(y, probability, xi)
        transformed_mean, transformed_z, rem, covariance, _ = projection(y, probability, xi@a)
        expected_z = np.linalg.solve(a, z.T).T
        norm, corrected_norm = np.linalg.norm(z, axis=1), np.linalg.norm(transformed_z@a.T, axis=1)
        value = roots(mean, -.04, norm, p)[0]
        corrected = roots(transformed_mean, -.04, corrected_norm, p)[0]
        changed_driver = roots(transformed_mean, -.04, np.linalg.norm(transformed_z, axis=1), p)[0]
        metrics = {"covariance_error": float(abs(covariance-p.dt*a.T@a).max()),
            "maximum_off_diagonal_covariance": float(abs(covariance-np.diag(np.diag(covariance))).max()),
            "transformed_z_error": float(abs(transformed_z-expected_z).max()),
            "reconstruction_error": float(abs(rem).max()), "corrected_norm_error": float(abs(norm-corrected_norm).max()),
            "metric_corrected_value_error": float(abs(value-corrected).max()),
            "unadjusted_metric_value_change": float(abs(value-changed_driver).max())}
        assert metrics["maximum_off_diagonal_covariance"] > .1
        assert max(metrics[k] for k in ("covariance_error", "transformed_z_error", "reconstruction_error",
                   "corrected_norm_error", "metric_corrected_value_error")) < 2e-12
        assert metrics["unadjusted_metric_value_change"] > .01
        report.update(cases=128, transform=a.tolist(), metrics=metrics,
            original_diagonal_scaling_was_non_normalized_not_non_orthogonal=True,
            euclidean_z_risk_is_not_basis_invariant=True, all_passed=True)
        np.savez_compressed(args.output_dir/"BASIS_CHANGE.npz", transform=a, covariance=covariance,
            original_z=z, transformed_z=transformed_z, original_value=value,
            corrected_value=corrected, unadjusted_metric_value=changed_driver)
    except Exception:
        report["failure"] = traceback.format_exc()
        raise
    finally:
        (args.output_dir/"BASIS_QUALIFICATION.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps(report["metrics"], sort_keys=True))


if __name__ == "__main__":
    main()
