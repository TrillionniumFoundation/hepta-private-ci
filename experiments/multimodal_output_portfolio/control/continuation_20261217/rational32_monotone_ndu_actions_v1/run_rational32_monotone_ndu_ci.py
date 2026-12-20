#!/usr/bin/env python3
"""Rational32/monotone whole-NDU test -> scoped fix -> format; retain original evidence."""
import argparse, hashlib, json, os, platform, resource, shutil, signal, subprocess, sys, tempfile, time
from pathlib import Path
from xml.etree import ElementTree as ET

SOURCE = "230a08cd239560cfb8340f0e3c2912bb8752e0aa"
TREE = "3d38f24f7ee38a79e86665a36e1d6890e72959b0"
BASE = "b6178b6a7310b0b705a25d91adfe8a95ff7c997c"
HISTORY_BASE = "b6178b6a7310b0b705a25d91adfe8a95ff7c997c"
GATE = "experiments/multimodal_output_portfolio/control/continuation_20261217/rational32_monotone_ndu_actions_v1"
WORKFLOW = ".github/workflows/ndu-rational32-monotone-engineering-v1.yml"
LIMITS = {"command_deadline": 2040, "test": 1200, "fix": 600, "fmt": 120, "short": 30, "cleanup": 2, "final_capture": 90}
RUST_PINS = {
    "codex-rs/hepta-ndu/src/rational32_monotone_step_shadow.rs": "3710af4a00da94ec6e82fb9f435cf82a7f3f44fc",
    "codex-rs/hepta-ndu/src/rational32_monotone_step_shadow_tests.rs": "a4bb1d4f36a354197a411caf0ece7c8022fd5c4e",
    "codex-rs/hepta-ndu/src/lib.rs": "27c37e40095a78304653b75ba5ccb355280d40c6",
}
FORMAT_RUST_PINS = {
    "codex-rs/hepta-ndu/src/rational32_monotone_step_shadow.rs": "3710af4a00da94ec6e82fb9f435cf82a7f3f44fc",
    "codex-rs/hepta-ndu/src/rational32_monotone_step_shadow_tests.rs": "a4bb1d4f36a354197a411caf0ece7c8022fd5c4e",
    "codex-rs/hepta-ndu/src/lib.rs": "27c37e40095a78304653b75ba5ccb355280d40c6",
}
ARCHIVED_RUST = {}
PACKAGES = ("codex-hepta-ndu",)
REQUIRED_TESTS = (
    "evaluator::tests::invalid_scalarization_is_rejected_for_every_frontier_shape",
    "owner::tests::owner_rejects_invalid_scalarization_before_opening_projection_store",
    "coefficient_profile::tests::solved_regression_projects_original_coordinates_for_increment_and_rate_profiles",
    "coefficient_profile::tests::solved_regression_rejects_whitened_profile_without_disabling_whitened_conversion",
    "sngr_graph_shadow::tests::maximize_legal_controls_but_integrate_chance",
    "sngr_graph_shadow::tests::mask_and_order_do_not_allow_illegal_policies",
    "sngr_graph_shadow::tests::tie_breaks_by_name_even_when_edge_order_reverses",
    "sngr_graph_shadow::tests::exact_dag_sharing_memoizes_one_descendant",
    "sngr_graph_shadow::tests::rejects_malformed_chance_even_for_zero_probability_missing_target",
    "sngr_graph_shadow::tests::rejects_cycle_even_through_ignored_branch",
    "sngr_graph_shadow::tests::malformed_illegal_actions_are_rejected_before_scoring",
    "sngr_graph_shadow::tests::reject_missing_root_broken_edges_and_node_limit",
    "sngr_graph_shadow::tests::receipts_are_deterministic_data_only_and_bind_policy_revision",
    "sngr_graph_shadow::tests::value_graph_depth_is_explicitly_bounded",
    "sngr_graph_shadow::tests::cached_unreachable_branches_still_count_towards_the_depth_limit",
    "sngr_graph_shadow::tests::legal_menu_at_declared_limit_keeps_existing_value_and_digest",
    "sngr_graph_shadow::tests::legal_menu_above_declared_limit_is_rejected_before_shape_walk",
    "sngr_graph_shadow::tests::bounded_legal_menu_preserves_root_name_and_cost_error_precedence",
    "information_action::tests::original_graph_solver_agrees_on_fee_placement",
    "three_profiles_have_distinct_analytic_values_and_linear_y_shift",
    "right_end_fees_are_inside_discount_and_unknown_never_becomes_zero",
    "fixed_profile_two_step_backup_matches_the_same_flat_law",
    "conditional_law_is_not_renormalized_and_shape_checks_bound_the_walk",
    "request_bytes_and_profile_are_bound_without_promoting_authority",
    "invalid_profile_nonfinite_payoff_and_negative_fee_are_rejected",
    "entropic_anchor_uses_positive_mass_at_the_full_numeric_boundary",
    "affine_yz_equal_marginals_keep_the_joint_innovation_pairing",
    "affine_yz_left_right_and_already_paid_costs_have_distinct_dates",
    "affine_yz_exact_mean_and_covariance_are_not_renormalized",
    "affine_yz_unsettled_fees_reject_even_zero_probability_rows",
    "affine_yz_duration_is_predictable_and_numeric_domains_are_checked",
    "affine_yz_rotation_transforms_innovation_driver_and_z_together",
    "affine_yz_three_atoms_keep_the_nonzero_orthogonal_remainder",
    "affine_yz_two_levels_enclose_the_exact_recursive_rational",
    "affine_yz_extreme_net_minus_128_fits_without_clamping",
    "affine_yz_zero_tilt_does_not_erase_unsettled_fee_obligations",
    "affine_yz_bounded_history_identity_and_deny_all_are_preserved",
    "affine_yz_saved_multimodal_tree_step_matches_fraction_reference",
    "monotone_yz_step_shadow::tests::monotone_yz_signed_analytic_roots_keep_left_fee_outside_driver",
    "monotone_yz_step_shadow::tests::monotone_yz_one_ulp_rhs_interval_gets_outward_signed_roots",
    "monotone_yz_step_shadow::tests::monotone_yz_gamma_zero_keeps_two_stage_enclosure_not_false_equality",
    "monotone_yz_step_shadow::tests::monotone_yz_extreme_rhs_and_maximal_coefficients_stay_in_domain",
    "monotone_yz_step_shadow::tests::monotone_yz_joint_z_and_two_level_values_use_actual_continuations",
    "monotone_yz_step_shadow::tests::monotone_yz_three_atoms_keep_nonzero_orthogonal_remainder",
    "monotone_yz_step_shadow::tests::monotone_yz_rejects_original_parameters_before_normalization",
    "monotone_yz_step_shadow::tests::monotone_yz_bounds_clone_inputs_and_retains_affine_rejections",
    "monotone_yz_step_shadow::tests::monotone_yz_original_beta_gamma_and_left_fee_bind_new_identity",
    "signed32_monotone_step_shadow::tests::signed32_preserves_native_receipt_and_input",
    "signed32_monotone_step_shadow::tests::signed32_zero_tilt_keeps_positive_physical_obligation",
    "signed32_monotone_step_shadow::tests::signed32_public_aliases_compare_original_continuation",
    "signed32_monotone_step_shadow::tests::signed32_checks_all_rows_and_extreme_exact_margins",
    "signed32_monotone_step_shadow::tests::signed32_keeps_sub_ulp_expectations_exact",
    "signed32_monotone_step_shadow::tests::signed32_rejects_shape_domain_and_atom_mismatch",
    "signed32_monotone_step_shadow::tests::signed32_retains_native_error_priority_and_zero_mass_fee_checks",
    "signed32_monotone_step_shadow::tests::signed32_strict_identity_binds_declared_semantics_and_public_data",
    "rational32_monotone_step_shadow::tests::rational32_preserves_native_receipt_input_and_unknown_errors",
    "rational32_monotone_step_shadow::tests::rational32_embeds_actual_62_and_75_bit_training_grids",
    "rational32_monotone_step_shadow::tests::rational32_preserves_actual_p06_image_tie_rejected_by_q32_floor",
    "rational32_monotone_step_shadow::tests::rational32_zero_tilt_keeps_positive_physical_obligation",
    "rational32_monotone_step_shadow::tests::rational32_public_aliases_use_original_continuation",
    "rational32_monotone_step_shadow::tests::rational32_checks_all_rows_and_exact_2pow96_extremes",
    "rational32_monotone_step_shadow::tests::rational32_does_not_round_expectation_back_to_the_row_grid",
    "rational32_monotone_step_shadow::tests::rational32_rejects_shape_denominator_numerator_and_atom_mismatch",
    "rational32_monotone_step_shadow::tests::rational32_keeps_native_error_priority_and_zero_mass_unknown_fees",
    "rational32_monotone_step_shadow::tests::rational32_identity_binds_each_denominator_and_declared_public_data",
)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def identity_file(path):
    size = path.stat().st_size
    sha, blob, count = hashlib.sha256(), hashlib.sha1(b"blob " + str(size).encode() + b"\0"), 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            sha.update(chunk); blob.update(chunk); count += len(chunk)
    need(count == size and path.stat().st_size == size, "stable complete file identity")
    return {"bytes": count, "sha256": sha.hexdigest(), "git_blob": blob.hexdigest()}


def protected_lines(raw):
    return [line.strip() for line in raw.decode("utf-8").splitlines()
            if "DENY_ALL" in line or "grants_any" in line
            or line.lstrip().startswith(("#[cfg(", "#[cfg_attr("))]


def owned(name):
    leaf = Path(name).name
    return (name.endswith(".rs") or leaf in {"justfile", "Cargo.toml", "pyproject.toml", "ruff.toml", ".ruff.toml", "rustfmt.toml", ".rustfmt.toml", "BUILD", "WORKSPACE", "MODULE.bazel"}
            or leaf.startswith(("BUILD.", "WORKSPACE.")) or name.endswith((".BUILD.bazel", ".MODULE.bazel", ".bzl", ".sky"))
            or ".bzl." in name or ".sky." in name
            or (name.startswith(("scripts/", ".github/", "sdk/python/")) and name.endswith((".py", ".pyi"))))


def main():
    parser = argparse.ArgumentParser()
    for name in ("source", "engineering", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    source, engineering, out = args.source.resolve(), args.engineering.resolve(), args.out.resolve()
    need(not out.exists() and not out.is_relative_to(source) and not out.is_relative_to(engineering), "fresh external evidence directory")
    out.mkdir(parents=True)
    for name in ("logs", "source", "engineering", "stages", "work", "work/target", "work/cargo_home", "work/tmp"):
        (out / name).mkdir()
    start = time.monotonic()
    deadline = start + LIMITS["command_deadline"]
    report = {"schema": "hepta.rational32-monotone-ndu.actions.v1", "source_commit": SOURCE, "source_tree": TREE, "format_base": BASE, "history_base": HISTORY_BASE,
              "tests_passed": False, "test_source_unchanged": False, "fix_exit_zero": False, "fmt_exit_zero": False,
              "gate_passed": False, "production_authority": False, "postprocessed_content_tested": False, "junit_original_complete": False,
              "phases": {n: {"state": "not_started", "exit_code": None} for n in ("just_test", "just_fix", "just_fmt")},
              "snapshots": {}, "commands": [], "limits": LIMITS, "gate_command_replays": 0, "scientific_trial": False,
              "physical_memory_or_aggregate_cpu_limit_claimed": False, "nextest_policy": "unchanged repository local profile"}
    env, unsafe_group = dict(os.environ), False
    cfg, capture_deadline, source_checked = None, None, False

    def save(name, raw):
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(path.name + ".preparing")
        with temporary.open("wb") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        os.replace(temporary, path)

    def save_json(name, value):
        save(name, (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode())

    def absent(pgid):
        try:
            os.killpg(pgid, 0)
            return False
        except ProcessLookupError:
            return True

    def cleanup(process, row):
        nonlocal unsafe_group
        end = time.monotonic() + LIMITS["cleanup"]
        try:
            for sig, portion in ((signal.SIGTERM, 0.5), (signal.SIGKILL, 1.5)):
                if absent(process.pid):
                    break
                try:
                    os.killpg(process.pid, sig)
                except ProcessLookupError:
                    break
                until = min(end, time.monotonic() + portion)
                while time.monotonic() < until and not absent(process.pid):
                    process.poll(); time.sleep(0.025)
            process.poll()
            row["group_absent"] = absent(process.pid)
        except OSError as exc:
            row.update(group_absent=None, cleanup_error=repr(exc))
        finally:
            unsafe_group = unsafe_group or row.get("group_absent") is not True

    def run(label, argv, cwd, seconds=30, allow_failure=False):
        need(not unsafe_group, "previous owned group cleanup unconfirmed; no further commands")
        number = len(report["commands"])
        prefix = "logs/%02d_%s" % (number, label)
        row = {"label": label, "argv": argv, "cwd": str(cwd), "start_unix": time.time()}
        report["commands"].append(row)
        row["state"] = "admission"
        if label in report["phases"]:
            report["phases"][label] = row
        try:
            remaining = min(seconds, (capture_deadline if capture_deadline is not None else deadline) - time.monotonic() - 5)
            need(remaining > 0, "command admission deadline")
            row["timeout_seconds"] = remaining
            with (out / (prefix + ".stdout")).open("xb") as stdout, (out / (prefix + ".stderr")).open("xb") as stderr:
                process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, start_new_session=True)
                row["pid"] = row["pgid"] = process.pid
                row["state"] = "running"
                try:
                    save_json(prefix + ".json", row)
                    row["exit_code"] = process.wait(timeout=remaining)
                except subprocess.TimeoutExpired:
                    row["timed_out"] = True
                finally:
                    cleanup(process, row)
                    row["exit_code"] = process.poll()
                    row["state"] = "timed_out" if row.get("timed_out") else ("completed" if row["exit_code"] is not None else "cleanup_unconfirmed")
            need(row.get("group_absent") is True, "owned group cleanup unconfirmed")
            need(not row.get("timed_out"), "command timeout")
            need(row["exit_code"] == 0 or allow_failure, "command exit %s" % row["exit_code"])
            return out / (prefix + ".stdout")
        except BaseException as exc:
            row["error"] = repr(exc)
            raise
        finally:
            row["elapsed_seconds"] = time.time() - row["start_unix"]
            for suffix in ("stdout", "stderr"):
                path = out / (prefix + "." + suffix)
                if path.is_file():
                    row[suffix] = dict(identity_file(path), path=path.relative_to(out).as_posix())
            save_json(prefix + ".json", row)

    def git(label, argv, cwd=source, allow_failure=False):
        return run(label, [tools["git"], "--no-pager", "-c", "gc.auto=0", "-c", "maintenance.auto=false", *argv], cwd, allow_failure=allow_failure)

    def text(path):
        return path.read_text().strip()

    def snapshot(stage):
        need(all(not (source / name).exists() and not (source / name).is_symlink() for name in ARCHIVED_RUST),
             "exact archived Rust copies remain unmaterialized")
        need(text(git(stage + "_head", ["rev-parse", "HEAD"])) == SOURCE, "source HEAD preserved")
        patch = git(stage + "_patch", ["diff", "--binary", "--full-index", "--no-ext-diff", "--no-textconv", "--no-renames", "HEAD", "--"]).read_bytes()
        status = git(stage + "_status", ["status", "--porcelain=v1", "-z", "--untracked-files=all"]).read_bytes()
        dirty_raw = git(stage + "_names", ["diff", "--name-only", "--no-renames", "-z", "HEAD", "--"]).read_bytes()
        untracked_raw = git(stage + "_untracked", ["ls-files", "--others", "--exclude-standard", "-z"]).read_bytes()
        dirty = [os.fsdecode(p) for p in dirty_raw.split(b"\0") if p]
        untracked = [os.fsdecode(p) for p in untracked_raw.split(b"\0") if p]
        save("stages/" + stage + "/source.patch", patch)
        save("stages/" + stage + "/status.nul", status)
        names = sorted({p["path"] for p in cfg["pins"]} | set(dirty) | set(untracked))
        need(len(names) <= 160, "bounded complete source snapshot")
        rows, total = {}, 0
        for index, name in enumerate(names):
            path, original = source / name, out / "source" / name
            need(not Path(name).is_absolute() and ".." not in Path(name).parts, "snapshot path")
            need(not path.is_symlink() and path.resolve().is_relative_to(source), "snapshot stays in source")
            if name not in untracked and not original.exists():
                save("source/" + name, git(stage + "_original_" + str(index), ["show", "HEAD:" + name]).read_bytes())
            before = identity(original.read_bytes()) if original.exists() else None
            after = None
            if path.exists():
                need(path.is_file() and path.stat().st_size <= 8 * 1024**2, "bounded source file")
                data = path.read_bytes(); total += len(data)
                need(total <= 64 * 1024**2, "bounded complete snapshot bytes")
                save("stages/" + stage + "/files/" + name, data)
                after = identity(data)
            rows[name] = {"before": before, "after": after}
            if name in RUST_PINS:
                rows[name]["protected_lines_unchanged"] = after is not None and protected_lines(original.read_bytes()) == protected_lines(data)
        result = {"files": rows, "tracked_changed": dirty, "untracked": untracked, "patch": identity(patch),
                  "worktree_clean": not status, "archived_paths_absent": True,
                  "pinned_bytes_unchanged": all(rows[p["path"]]["before"] == rows[p["path"]]["after"] for p in cfg["pins"]),
                  "allowed_fix_scope": not untracked and set(dirty) <= set(RUST_PINS)
                  and all(rows[n].get("protected_lines_unchanged") is True for n in RUST_PINS)}
        save_json("stages/" + stage + "/snapshot.json", result)
        report["snapshots"][stage] = result
        return result

    def retain_junit_original():
        path = source / "codex-rs/target/nextest/local/junit.xml"
        report["junit_original_origin"] = str(path)
        if path.is_file() and not report.get("junit_copy_attempted"):
            need(not path.is_symlink(), "regular original JUnit")
            report["junit_copy_attempted"] = True
            target = out / "junit.xml"
            temporary = out / "junit.xml.preparing"
            shutil.copyfile(path, temporary)
            observed = identity_file(path)
            need(identity_file(temporary) == observed, "exact complete original JUnit copy")
            os.replace(temporary, target)
            report["junit_original"] = observed
            report["junit_original_complete"] = True
        return path

    def retain_junit():
        path = retain_junit_original()
        need((out / "junit.xml").is_file() and (out / "junit.xml").stat().st_size <= 8 * 1024**2, "complete bounded original JUnit")
        raw = (out / "junit.xml").read_bytes()
        cases = list(ET.fromstring(raw).iter("testcase"))
        selected = {}
        for name in REQUIRED_TESTS:
            matches = [c for c in cases if c.get("name", "").split("::")[-1] == name.split("::")[-1]]
            need(len(matches) == 1 and not any(matches[0].find(tag) is not None for tag in ("failure", "error", "skipped")), "required test " + name)
            selected[name] = {"attributes": dict(matches[0].attrib), "child_tags": [node.tag for node in matches[0]]}
        report["junit"] = {**identity(raw), "origin": str(path), "observed_testcases": len(cases), "required_tests": selected,
                           "repository_retry_policy_unchanged": True, "match_rule": "unique required leaf; original name and classname retained"}
        return True

    def interrupted(signum, frame):
        raise RuntimeError("received signal %s" % signum)

    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, interrupted)
    try:
        run_name = GATE + "/RUN_ACTIONS.json"
        raw = (engineering / run_name).read_bytes()
        cfg = json.loads(raw)
        save("engineering/" + run_name, raw)
        need(cfg["schema"] == "hepta.rational32-monotone-ndu.actions.run.v1" and (cfg["source_commit"], cfg["source_tree"], cfg["base_commit"]) == (SOURCE, TREE, BASE), "fixed source contract")
        need(len(cfg["pins"]) == 80 and len({p["path"] for p in cfg["pins"]}) == 80 and len(cfg["changed_rust"]) == 3 and set(cfg["changed_rust"]) == set(RUST_PINS), "80 unique pins and three permitted rational32 Rust paths")
        need({p["path"]: p["git_blob"] for p in cfg["pins"] if p["path"] in RUST_PINS} == RUST_PINS, "frozen three rational32 NDU source identities")
        need(cfg["packages"] == list(PACKAGES) and cfg["required_tests"] == list(REQUIRED_TESTS), "exact one package and sixty-five required fixtures")
        need(cfg["history_base_commit"] == HISTORY_BASE and cfg["format_rust_pins"] == FORMAT_RUST_PINS
             and cfg["archived_rust"] == ARCHIVED_RUST
             and set(FORMAT_RUST_PINS) == set(RUST_PINS) and not ARCHIVED_RUST
             and set(FORMAT_RUST_PINS) <= set(RUST_PINS) and set(RUST_PINS).isdisjoint(ARCHIVED_RUST),
             "all three rational32 source paths are the exact format and write scope; no archived Rust in this diff")
        need(len(cfg["history_changed_rust"]) == 3 and set(cfg["history_changed_rust"]) == set(FORMAT_RUST_PINS) | set(ARCHIVED_RUST),
             "all three changed Rust paths are live source; no archived copy")
        need(len(cfg["engineering_sources"]) == 2 and {p["path"] for p in cfg["engineering_sources"]} == {GATE + "/run_rational32_monotone_ndu_ci.py", WORKFLOW}, "helper and workflow pins")
        for scope, checkout, pins in (("source", source, cfg["pins"]), ("engineering", engineering, cfg["engineering_sources"])):
            for pin in pins:
                name = pin["path"]
                need(not Path(name).is_absolute() and ".." not in Path(name).parts, "source path")
                path = checkout / name
                need(path.is_file() and not path.is_symlink(), "real pinned source " + name)
                data = path.read_bytes()
                actual = identity(data)
                save(scope + "/" + name, data)
                need(all(actual[k] == pin[k] for k in pin if k != "path"), "source identity " + name)
                report.setdefault("verified_pins", []).append(dict(actual, scope=scope, path=name))
        need(Path(__file__).resolve() == engineering / GATE / "run_rational32_monotone_ndu_ci.py", "actual helper identity")
        need(platform.system() == "Linux" and platform.machine() == "x86_64" and platform.python_version() == "3.12.16" and sys.implementation.name == "cpython", "fixed runner and Python")
        need(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize, "unmodified Python checks")
        need(env.get("GITHUB_REPOSITORY") == "TrillionniumFoundation/hepta-private-ci" and env.get("GITHUB_EVENT_NAME") == "push"
             and env.get("GITHUB_RUN_ATTEMPT") == "1" and env.get("GITHUB_REF") == "refs/heads/research/ndu-controlled-generation-20261213", "single original push event")
        need(all(env.get("NDU_" + n + "_OUTCOME") == "success" for n in ("PYTHON", "TOOLS", "RUST")), "tool setup outcomes")
        need(not any(env.get(k) for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS", "RUSTC", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "CARGO_BUILD_RUSTC", "CARGO_BUILD_TARGET", "NEXTEST_USER_CONFIG_FILE", "CLIPPY_CONF_DIR", "CLIPPY_ARGS")), "no inherited execution overrides")
        short_tmp = Path(tempfile.mkdtemp(prefix="ht-", dir="/tmp"))
        temporary_stat = short_tmp.stat()
        need(short_tmp.parent == Path("/tmp") and not short_tmp.is_symlink() and len(os.fsencode(short_tmp)) <= 24
             and temporary_stat.st_uid == os.getuid() and temporary_stat.st_mode & 0o077 == 0, "short exclusive private test temporary root")
        report["temporary_directory"] = {"path": str(short_tmp), "uid": temporary_stat.st_uid, "mode": oct(temporary_stat.st_mode & 0o777),
                                         "scope": "create-only private test TMPDIR; contents not archived; retained for CI job lifetime"}
        env.update(RUSTUP_TOOLCHAIN="1.96.0", RUSTUP_AUTO_INSTALL="0", CARGO_HOME=str(out / "work/cargo_home"), CARGO_TARGET_DIR=str(out / "work/target"),
                   CARGO_BUILD_BUILD_DIR=str(out / "work/target"), CARGO_BUILD_JOBS="1", NEXTEST_TEST_THREADS="1", RUST_TEST_THREADS="1", TMPDIR=str(short_tmp), TMP=str(short_tmp), TEMP=str(short_tmp),
                   PYTHONDONTWRITEBYTECODE="1", GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1", GIT_CONFIG_COUNT="2",
                   GIT_CONFIG_KEY_0="core.preloadIndex", GIT_CONFIG_VALUE_0="false", GIT_CONFIG_KEY_1="index.threads", GIT_CONFIG_VALUE_1="1")
        tools = {n: shutil.which(n, path=env["PATH"]) for n in ("git", "just", "cargo", "rustc", "rustfmt", "python3")}
        need(all(tools.values()), "ordinary installed tools")
        env["RUSTC"] = tools["rustc"]
        report["tools"] = tools
        report["environment"] = {k: env[k] for k in ("PATH", "RUSTUP_TOOLCHAIN", "RUSTC", "CARGO_HOME", "CARGO_TARGET_DIR", "CARGO_BUILD_JOBS", "NEXTEST_TEST_THREADS", "RUST_TEST_THREADS", "TMPDIR")}
        report["free_disk_before"] = shutil.disk_usage(out).free
        need(report["free_disk_before"] >= 8 * 1024**3, "8 GiB observed free space; not a reservation")
        for label, argv, prefix in (("python", [tools["python3"], "--version"], "Python 3.12.16"), ("just", [tools["just"], "--version"], "just 1.51.0"),
                                    ("rustc", [tools["rustc"], "--version"], "rustc 1.96.0 "), ("cargo", [tools["cargo"], "--version"], "cargo 1.96.0 "),
                                    ("nextest", [tools["cargo"], "nextest", "--version"], "cargo-nextest 0.9.143 "), ("clippy", [tools["cargo"], "clippy", "--version"], "clippy "),
                                    ("rustfmt", [tools["rustfmt"], "--version"], "rustfmt "), ("git", [tools["git"], "--version"], "git version ")):
            need(text(run(label, argv, source)).startswith(prefix), "tool version " + label)
        report["engineering_event_sha"] = text(git("event_head", ["rev-parse", "HEAD"], engineering))
        need(report["engineering_event_sha"] == env["GITHUB_SHA"] and report["engineering_event_sha"] != SOURCE, "distinct engineering event SHA")
        need(text(git("source_head", ["rev-parse", "HEAD"])) == SOURCE and text(git("source_tree", ["rev-parse", "HEAD^{tree}"])) == TREE, "fixed actual source checkout")
        git("base_ancestor", ["merge-base", "--is-ancestor", BASE, "HEAD"])
        need(text(git("base_distance", ["rev-list", "--count", BASE + "..HEAD"])) == "1", "fixed real ancestry")
        need(set(text(git("sparse_scope", ["sparse-checkout", "list"])).splitlines()) == {".cargo", "codex-rs", "docs", "scripts"}, "complete genuine workspace, compile data and scripts")
        git("complete_source_tree", ["ls-tree", "-r", "-l", "-z", "HEAD", "--", ".cargo", "codex-rs", "docs", "scripts", "AGENTS.md", "justfile"])
        for scope, checkout, pins in (("source", source, cfg["pins"]), ("engineering", engineering, cfg["engineering_sources"] + [{"path": run_name, **identity(raw)}])):
            tree = git(scope + "_pinned_tree", ["ls-tree", "-z", "HEAD", "--", *[p["path"] for p in pins]], checkout).read_bytes()
            found = {v.split(b"\t", 1)[1].decode(): v.split(b"\t", 1)[0].split()[2].decode() for v in tree.split(b"\0") if v}
            need(found == {p["path"]: p["git_blob"] for p in pins}, "real tree pinned identities " + scope)
        diff = git("full_tree_diff", ["diff", "--name-only", "--no-renames", "-z", BASE, "HEAD", "--"]).read_bytes()
        need(diff.endswith(b"\0"), "complete nonempty NUL diff")
        changed = [os.fsdecode(p) for p in diff.split(b"\0") if p]
        need(len(changed) == 16 and set(changed) == set(cfg["all_changed_paths"]), "complete fixed formatting-base diff")
        need({p for p in changed if p.endswith(".rs")} == set(FORMAT_RUST_PINS) | set(ARCHIVED_RUST), "exact three live rational32 Rust paths")
        need(all(not owned(p) or p in FORMAT_RUST_PINS or p in ARCHIVED_RUST for p in changed), "no omitted additional formatter owners")
        git("history_base_ancestor", ["merge-base", "--is-ancestor", HISTORY_BASE, "HEAD"])
        need(text(git("history_base_distance", ["rev-list", "--count", HISTORY_BASE + "..HEAD"])) == "1", "complete rational32 source ancestry")
        history_raw = git("history_full_diff", ["diff", "--name-only", "--no-renames", "-z", HISTORY_BASE, "HEAD", "--"]).read_bytes()
        need(history_raw.endswith(b"\0"), "complete nonempty history diff")
        history_paths = [os.fsdecode(p) for p in history_raw.split(b"\0") if p]
        need(len(history_paths) == 16 and set(history_paths) == set(cfg["all_history_changed_paths"]), "all historical paths retained")
        need({p for p in history_paths if p.endswith(".rs")} == set(cfg["history_changed_rust"])
             and all(not owned(p) or p in cfg["history_changed_rust"] for p in history_paths), "no omitted historical formatter owners")
        history_tree = git("history_rust_tree", ["ls-tree", "-z", "HEAD", "--", *cfg["history_changed_rust"]]).read_bytes()
        history_found = {v.split(b"\t", 1)[1].decode(): v.split(b"\t", 1)[0].split()[2].decode() for v in history_tree.split(b"\0") if v}
        need(history_found == {**FORMAT_RUST_PINS, **ARCHIVED_RUST}, "all live and archived Rust identities; archives are not write permission")
        report["history_rust_git_identities"] = history_found
        source_checked = True
        need(snapshot("before_test")["worktree_clean"], "clean fixed source before tests")
        need(not (source / "codex-rs/target/nextest/local/junit.xml").exists(), "no preexisting JUnit report")
        run("just_test", [tools["just"], "test", "--locked", "-p", PACKAGES[0]], source / "codex-rs", LIMITS["test"])
        report["tests_passed"] = True
        after_test = snapshot("after_test")
        report["test_source_unchanged"] = after_test["worktree_clean"] and after_test["pinned_bytes_unchanged"]
        need(report["test_source_unchanged"], "tests preserved the fixed source")
        retain_junit()
        run("just_fix", [tools["just"], "fix", "-p", PACKAGES[0]], source / "codex-rs", LIMITS["fix"], allow_failure=True)
        report["fix_exit_zero"] = report["phases"]["just_fix"]["exit_code"] == 0
        need(snapshot("after_fix")["allowed_fix_scope"], "fix preserves protected lines and only the three permitted rational32 Rust paths")
        run("just_fmt", [tools["just"], "fmt", "--base", BASE], source / "codex-rs", LIMITS["fmt"], allow_failure=True)
        report["fmt_exit_zero"] = report["phases"]["just_fmt"]["exit_code"] == 0
        need(snapshot("after_fmt")["allowed_fix_scope"], "format preserves protected lines and only the three permitted rational32 Rust paths")
        need(report["fix_exit_zero"] and report["fmt_exit_zero"], "required fix and fmt exit zero")
    except BaseException as exc:
        report["error"] = repr(exc)
    finally:
        capture_deadline = time.monotonic() + LIMITS["final_capture"]
        if source_checked and not unsafe_group:
            try:
                final = snapshot("final")
                report["final_capture_complete"] = True
                report["final_worktree_clean"] = final["worktree_clean"]
                report["patch_requires_review"] = bool(final["tracked_changed"])
                report["allowed_fix_scope"] = final["allowed_fix_scope"]
            except BaseException as exc:
                report["final_observation_error"] = repr(exc)
        else:
            report["final_observation_skipped"] = "source admission incomplete or owned group cleanup unconfirmed"
        try:
            retain_junit_original()
        except BaseException as exc:
            report["junit_retention_error"] = repr(exc)
        report["pre_publication_elapsed_seconds"] = time.monotonic() - start
        report["usage_before_publication"] = {n: {"user_cpu_seconds": r.ru_utime, "system_cpu_seconds": r.ru_stime, "maxrss_bytes": r.ru_maxrss * 1024}
            for n, r in (("self", resource.getrusage(resource.RUSAGE_SELF)), ("reaped_children", resource.getrusage(resource.RUSAGE_CHILDREN)))}
        report["aggregate_reaped_cpu_seconds"] = sum(r["user_cpu_seconds"] + r["system_cpu_seconds"] for r in report["usage_before_publication"].values())
        report["peak_RSS_values_not_additive"] = True
        report["gate_passed"] = all(report.get(k) for k in ("tests_passed", "test_source_unchanged", "fix_exit_zero", "fmt_exit_zero", "final_capture_complete", "allowed_fix_scope", "junit_original_complete")) and "junit" in report and not any(k in report for k in ("error", "final_observation_error", "junit_retention_error")) and not unsafe_group
        save_json("execution_receipt.json", report)
        files = [p for parent in (out / "source", out / "engineering", out / "logs", out / "stages") for p in parent.rglob("*") if p.is_file()]
        files += [out / name for name in ("execution_receipt.json", "junit.xml", "junit.xml.preparing") if (out / name).is_file()]
        save_json("artifact_manifest.json", {"scope": "original source, stages, logs and JUnit; excludes this manifest, work directory and outer workflow metadata", "files": {p.relative_to(out).as_posix(): identity_file(p) for p in files}})
    print(json.dumps({k: report[k] for k in ("gate_passed", "tests_passed", "fix_exit_zero", "fmt_exit_zero", "postprocessed_content_tested")}), flush=True)
    return 0 if report["gate_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
