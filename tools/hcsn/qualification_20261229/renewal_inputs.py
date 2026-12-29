"""Required historical inputs for the unchanged renewal-risk qualification."""
import hashlib
from pathlib import Path


PATH_SET_ORIGIN = {
    "commit": "10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0",
    "path": "tools/hcsn/renewal_risk_20261229/RESULTS.local.v1.json",
    "sha256": "87b884726bfe0c5cf079982603f5a821edbc83a0f4f94d9a9fcab9e1f70f6030",
    "field": "frozen_before_sha256",
}
# An explicit path set, not a directory scan or a historical pass imported as a new result.
# Current bytes are observed below; historical hashes are not imposed on future checkouts.
REQUIRED_PATHS = (
    "research/hcsn_rollover_theta_20261229/STOCHASTIC_RENEWAL_LIFT_ZH.md",
    "research/hcsn_rollover_theta_20261229/cloud_analytic_portable/CONTROL_OBSERVATIONS.json",
    "research/hcsn_rollover_theta_20261229/cloud_analytic_portable/DERIVED_COMPARISON.json",
    "research/hcsn_rollover_theta_20261229/cloud_analytic_portable/EXECUTION.json",
    "research/hcsn_rollover_theta_20261229/cloud_analytic_portable/FORMAT_FINAL.json",
    "research/hcsn_rollover_theta_20261229/cloud_analytic_portable/README.md",
    "research/hcsn_rollover_theta_20261229/cloud_analytic_portable/RESULTS.json",
    "research/hcsn_rollover_theta_20261229/cloud_analytic_portable/SHA256SUMS",
    "research/hcsn_rollover_theta_20261229/cloud_analytic_portable/SOURCE_MANIFEST.json",
    "research/hcsn_rollover_theta_20261229/cloud_analytic_portable/driver.py",
    "research/hcsn_rollover_theta_20261229/cloud_analytic_portable/job.py.gz",
    "research/hcsn_rollover_theta_20261229/cloud_analytic_portable/replay.py",
    "research/hcsn_rollover_theta_20261229/cloud_analytic_portable/stderr.log",
    "research/hcsn_rollover_theta_20261229/cloud_analytic_portable/stdout.log",
    "research/hcsn_rollover_theta_20261229/cloud_three_qualification/EVALUATION.json",
    "research/hcsn_rollover_theta_20261229/cloud_three_qualification/EXECUTION.json",
    "research/hcsn_rollover_theta_20261229/cloud_three_qualification/README.md",
    "research/hcsn_rollover_theta_20261229/cloud_three_qualification/RESULTS.json",
    "research/hcsn_rollover_theta_20261229/cloud_three_qualification/SHA256SUMS",
    "research/hcsn_rollover_theta_20261229/cloud_three_qualification/SOURCE_MANIFEST.json",
    "research/hcsn_rollover_theta_20261229/cloud_three_qualification/driver.py",
    "research/hcsn_rollover_theta_20261229/cloud_three_qualification/job.py.gz",
    "research/hcsn_rollover_theta_20261229/cloud_three_qualification/replay.py",
    "research/hcsn_rollover_theta_20261229/cloud_three_qualification/stderr.log",
    "research/hcsn_rollover_theta_20261229/cloud_three_qualification/stdout.log",
    "research/hcsn_rollover_theta_20261229/torch_qualification/BUNDLE.json",
    "research/hcsn_rollover_theta_20261229/torch_qualification/EXECUTION.json",
    "research/hcsn_rollover_theta_20261229/torch_qualification/MANIFEST.json",
    "research/hcsn_rollover_theta_20261229/torch_qualification/README.md",
    "research/hcsn_rollover_theta_20261229/torch_qualification/REFERENCE.json",
    "research/hcsn_rollover_theta_20261229/torch_qualification/RESULTS.json",
    "research/hcsn_rollover_theta_20261229/torch_qualification/SHA256SUMS",
    "research/hcsn_rollover_theta_20261229/torch_qualification/reference_builder.executed.py",
    "research/hcsn_rollover_theta_20261229/torch_qualification/replay.py",
    "research/hcsn_rollover_theta_20261229/torch_qualification/runner.py",
    "research/hcsn_rollover_theta_20261229/torch_qualification/stderr.log",
    "research/hcsn_rollover_theta_20261229/torch_qualification/stdout.log",
    "tools/hcsn/stochastic_renewal_20261229/RESULTS.local.v1.json",
    "tools/hcsn/stochastic_renewal_20261229/qualify.py",
)


def preflight(root):
    """Observe every required file, including legitimate empty historical logs."""
    observed, errors = {}, {}
    for relative in REQUIRED_PATHS:
        try:
            observed[relative] = hashlib.sha256((root / relative).read_bytes()).hexdigest()
        except OSError as error:
            errors[relative] = f"{type(error).__name__}: {error}"
    return {
        "schema": "hepta.hcsn.renewal-input-preflight.v1",
        "path_set_origin": PATH_SET_ORIGIN,
        "preflight_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "required_count": len(REQUIRED_PATHS),
        "observed_count": len(observed),
        "observed_sha256": observed,
        "errors": errors,
        "passed": not errors and len(observed) == len(REQUIRED_PATHS),
    }


def receipt_matches(preflight_report, result):
    """Bind both legacy identity observations to this execution's complete preflight."""
    expected = preflight_report["observed_sha256"]
    return preflight_report["passed"] and all(
        isinstance(result.get(field), dict)
        and all(result[field].get(path) == digest for path, digest in expected.items())
        for field in ("frozen_before_sha256", "frozen_after_sha256")
    )
