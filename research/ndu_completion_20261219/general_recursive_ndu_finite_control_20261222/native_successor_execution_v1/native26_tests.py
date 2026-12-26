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
    return artifact


def _observe(raw, names, record):
    text = raw.decode("utf-8", "strict")
    rows = re.findall(r"^test (\S+) \.\.\.(.*)$", text, flags=re.MULTILINE)
    record["actual_names"] = [n for n, _ in rows]
    for name, tail in rows:
        require(name in names and record["actual_names"].count(name) == 1, "expected_unique_native_name")
        record["cases"][name] = {"ok": "passed", "FAILED": "failed", "ignored": "ignored",
                                "": "incomplete"}.get(tail.strip(), "unresolved")
    record["passed_names"] = [n for n in names if record["cases"][n] == "passed"]
    return text

def run_stage(artifact, tree, target, output, env, deadline, final_deadline, meter):
    require(STATE["stage"] is None, "one_fixed_finite_recursive26_stage")
    STATE["stage"] = "finite26"
    name, original_commands, caught = "finite_recursive26", len(checks.OBSERVED), None
    record = {"passed": False, "list_status": "not_run", "run_status": "not_run",
              "listed_names": [], "actual_names": [], "passed_names": [],
              "cases": {n: "not_run" for n in NAMES}}
    STATE["groups"][name] = record
    try:
        STATE["artifact_before"] = _artifact(artifact, tree, target, deadline)
        base, cwd = [artifact["path"], PREFIX], tree / "codex-rs/hepta-ndu"
        record["list_status"] = "started"
        streams, item = checks.command(base + ["--list", "--color", "never"],
            cwd, env, output / "commands", name + "_list", deadline, 10, 1024 ** 2, meter)
        record["list_command"] = item
        text = streams["stdout"].decode("utf-8", "strict")
        listed = re.findall(r"^(\S+): test$", text, flags=re.MULTILINE)
        record["listed_names"] = listed
        lines, summary = [line for line in text.splitlines() if line], "26 tests, 0 benchmarks"
        require(len(listed) == 26 and sorted(listed) == sorted(NAMES) and lines.count(summary) == 1 and
                len(lines) == 27 and all(line == summary or line.endswith(": test") for line in lines) and
                streams["stderr"] == b"", "complete_exact_finite_recursive26_listing")
        record["list_status"], record["run_status"] = "completed", "started"
        record["cases"] = {n: "unobserved" for n in NAMES}
        streams, item = checks.command(
            base + ["--test-threads=1", "--color", "never", "--format", "pretty"],
            cwd, env, output / "commands", name + "_run", deadline, 60, 1024 ** 2, meter)
        record["run_command"] = item
        text = _observe(streams["stdout"], NAMES, record)
        summaries = re.findall(r"^test result: ok\. 26 passed; 0 failed; 0 ignored; 0 measured; "
                               r"([0-9]+) filtered out; finished in [0-9.]+s$", text, flags=re.MULTILINE)
        require(len(record["actual_names"]) == len(record["passed_names"]) == 26 and
                len(re.findall(r"^running 26 tests$", text, flags=re.MULTILINE)) == 1 and
                len(summaries) == 1, "all_26_fixed_names_really_passed")
        record["old_tests_filtered_out"] = int(summaries[0])
        record["passed"], record["run_status"] = True, "completed"
        require(len(checks.OBSERVED) == original_commands + 2 and
                all(c["complete"] is True for c in checks.OBSERVED[original_commands:]),
                "two_original_owner_test_commands_closed")
    except BaseException as exc:
        caught = exc
        STATE["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        for phase in ("list", "run"):
            if record[phase + "_status"] == "started":
                record[phase + "_status"] = "incomplete"
        if len(checks.OBSERVED) > original_commands:
            item = checks.OBSERVED[-1]
            phase = "run" if item["name"] == name + "_run" else "list"
            record[phase + "_command"] = item
            if phase == "run" and item["stdout_pin"] is not None:
                try:
                    raw = bio.raw_file(output / "commands" / (name + "_run.stdout.bin"),
                                       final_deadline, 1024 ** 2)
                    require({"bytes": len(raw), "sha256": sha256(raw).hexdigest()} ==
                            item["stdout_pin"], "failed_run_stdout_same_original_bytes")
                    _observe(raw, NAMES, record)
                except BaseException as secondary:
                    record["failed_stdout_observation_error"] = {
                        "type": type(secondary).__name__, "message": str(secondary)}
    finally:
        try:
            STATE["artifact_after"] = _artifact(artifact, tree, target, final_deadline)
        except BaseException as exc:
            STATE["after_errors"].append({"type": type(exc).__name__, "message": str(exc)})
        STATE["passed_cases"] = len(record["passed_names"])
    if caught is not None:
        raise caught
    require(not STATE["after_errors"], "feature_stage_final_artifact_identity")
    STATE["passed"] = True
    return STATE
