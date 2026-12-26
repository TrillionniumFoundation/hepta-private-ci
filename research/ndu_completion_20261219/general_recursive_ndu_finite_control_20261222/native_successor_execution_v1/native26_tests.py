"""One actual feature lib-test, exact 26-name discovery/run, original bounded Owner."""
from pathlib import Path
from hashlib import sha256
import json
import re
import byte_inputs as bio
from byte_inputs import require, check_time
import worker_checks as checks

PACKAGE, PREFIX, FEATURE = "codex-hepta-ndu", "finite_recursive::tests::", "finite-recursive-v1"
NAMES = [
    "finite_recursive::tests::c01_affine_zero_noise",
    "finite_recursive::tests::c02_z_weights_keep_physical_law",
    "finite_recursive::tests::c03_nonlinear_relu_all_slopes",
    "finite_recursive::tests::c04_next_z_is_not_euler_z",
    "finite_recursive::tests::c05_nonzero_orthogonal_residual",
    "finite_recursive::tests::c06_noise_coordinate_conversion",
    "finite_recursive::tests::c07_clip_order_changes_utility",
    "finite_recursive::tests::c08_q32_positive_half_even",
    "finite_recursive::tests::c09_q32_negative_half_even",
    "finite_recursive::tests::c10_existing_ndu_gv001_arithmetic",
    "finite_recursive::tests::c11_bellman_and_all_eight_maps",
    "finite_recursive::tests::c12_clipping_only_weak_consistency",
    "finite_recursive::tests::c13_reject_lipschitz_noncomparison",
    "finite_recursive::tests::c14_reject_singular_designated_noise",
    "finite_recursive::tests::c15_reject_uncentered_increment",
    "finite_recursive::tests::c16_reject_false_full_representation",
    "finite_recursive::tests::c17_expected_cost_cannot_hide_bad_branch",
    "finite_recursive::tests::c18_reject_wrong_remaining_budget",
    "finite_recursive::tests::c19_fail_before_unbudgeted_integer",
    "finite_recursive::tests::c20_reject_noncanonical_fraction",
    "finite_recursive::tests::p01_reject_result_outside_small_numeric_profile",
    "finite_recursive::tests::p02_reject_limit_expansion_before_work",
    "finite_recursive::tests::p03_encoding_budget_is_reserved_first",
    "finite_recursive::tests::p04_failed_second_action_keeps_prefix_work",
    "finite_recursive::tests::p05_bind_scope_and_all_coefficients",
    "finite_recursive::tests::p06_oversized_law_rejected_before_hash_or_math"
]
STATE = {"stage": None, "passed": False, "first_error": None, "groups": {},
         "artifact_before": {}, "artifact_after": {}, "after_errors": []}


def _artifact(artifact, tree, target, deadline, initial=False):
    row, path = artifact["compiler_artifact"], Path(artifact["path"])
    directory = tree / "codex-rs/hepta-ndu"
    require(row["reason"] == "compiler-artifact" and
            row["manifest_path"] == str(directory / "Cargo.toml") and
            row["target"]["name"] == "codex_hepta_ndu" and row["target"]["kind"] == ["lib"] and
            row["target"]["src_path"] == str(directory / "src/lib.rs") and row["profile"]["test"] is True and
            row["features"] == [FEATURE] and row["executable"] == str(path) and str(path) in row["filenames"] and
            path.parent == target / "x86_64-unknown-linux-gnu/ci-test/deps" and
            path.resolve(strict=True) == path, "fixed_opt_in_feature_lib_test")
    before = list(bio.stamp(path.lstat()))
    pin = checks.artifact_pin(path, target, deadline)
    require(list(bio.stamp(path.lstat())) == before, "stable_feature_artifact_metadata")
    if initial:
        require(artifact["pin"] is None, "fresh_feature_artifact_from_actual_Cargo")
        artifact["pin"], artifact["metadata"] = pin, before
    else:
        require(pin == artifact["pin"] and before == artifact["metadata"],
                "same_feature_artifact_bytes_and_metadata")
    return {"pin": pin, "metadata": before}


def select_feature_lib_test(stdout, tree, target, deadline):
    finished, artifacts = [], []
    for line in stdout.splitlines():
        check_time(deadline)
        row = json.loads(line)
        if row.get("reason") == "build-finished":
            finished.append(row)
        if (row.get("reason") == "compiler-artifact" and
            row["target"]["name"] == "codex_hepta_ndu" and
            row["target"]["kind"] == ["lib"] and row["profile"]["test"] is True):
            require(type(row.get("executable")) is str and bool(row["executable"]),
                    "nonempty_actual_feature_test_executable")
            artifacts.append({"path": row["executable"], "pin": None, "compiler_artifact": row})
    require(len(finished) == 1 and finished[0]["success"] is True and len(artifacts) == 1,
            "one_successful_feature_lib_test_from_this_compile")
    artifact = artifacts[0]
    path = Path(artifact["path"])
    require(path.parent == target / "x86_64-unknown-linux-gnu/ci-test/deps" and
            path.resolve(strict=True) == path, "canonical_feature_artifact")
    size = path.stat().st_size
    require(type(size) is int and 0 < size <= 512 * 1024 ** 2, "feature_artifact_read_reservation")
    _artifact(artifact, tree, target, deadline, initial=True)
    require(artifact["pin"]["bytes"] == size, "reserved_feature_size_unchanged")
