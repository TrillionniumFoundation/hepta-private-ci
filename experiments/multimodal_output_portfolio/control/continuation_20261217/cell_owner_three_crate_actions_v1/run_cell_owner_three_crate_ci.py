#!/usr/bin/env python3
"""Fixed-source CLI build -> whole Neuron/NDU/Agentd tests -> scoped fix -> format."""
import argparse, hashlib, json, os, platform, resource, shutil, signal, subprocess, sys, tempfile, time
from pathlib import Path
from xml.etree import ElementTree as ET

SOURCE = "645aa9e4724c38eda9284b0ce0ed22b5d16152ff"
TREE = "52291311fcac6799fb66983468d6cd070b746f33"
BASE = "856d7e28dbc5bc5a542535f05688f4f2808e360e"
GATE = "experiments/multimodal_output_portfolio/control/continuation_20261217/cell_owner_three_crate_actions_v1"
WORKFLOW = ".github/workflows/ndu-cell-owner-three-crate-engineering-v1.yml"
LIMITS = {"command_deadline": 4500, "build_codex": 1800, "test": 1800, "fix": 600, "fmt": 120, "short": 30, "cleanup": 2, "final_capture": 90}
CRATES = ("codex-rs/hepta-neuron/", "codex-rs/hepta-ndu/", "codex-rs/hepta-agentd/")
REQUIRED = {
    "codex-hepta-agentd": (
        "native_original_sink_to_bound_training_publication_load_and_current_use",
        "reported_process_budget_counts_old_peak_and_rejects_missing_or_regressed_observation",
        "status_parser_refuses_ambiguous_units_identity_overflow_and_missing_fields",
        "final_is_read_back_without_a_new_fit_or_write",
        "started_without_final_remains_unknown_and_consumes_no_automatic_retry",
        "partial_suffix_is_preserved_and_does_not_prove_an_absent_attempt_unexecuted",
        "missing_witnessed_history_or_wrong_owner_never_becomes_a_new_store",
        "completed_unwitnessed_final_is_read_only_and_never_claims_ack",
        "eight_attempts_reserve_a_final_record_and_fail_closed_at_capacity",
        "native_terminal_attempt_success_cancel_partial_and_read_only_recovery",
        "native_config_attaches_durable_training_storage_without_an_extra_opt_in",
        "native_config_recovers_attempt_history_and_rejects_missing_history_after_running",
        "v2_sixteen_attempts_preserve_caps_and_read_only_versioned_recovery",
        "v2_header_cannot_be_downgraded_to_a_v1_witness_scope",
        "clear_turn_preserves_pending_nonfinal_and_final_history_across_reopen",
        "v3_roll_is_explicit_retains_old_ids_and_recovers_held",
        "v3_does_not_upgrade_explicit_read_only_or_old_versions",
        "v3_pending_unwitnessed_or_partial_never_resumes_or_acknowledges",
        "v3_retained_bytes_and_stale_checkpoint_are_checked_before_resume",
        "v3_unwitnessed_boundary_is_preserved_and_never_replayed_as_success",
        "v3_sixteen_segments_keep_global_id_and_witness_caps",
        "v3_byte_reservation_can_reject_before_the_segment_count_cap",
        "native_attempt_v3_rollover_and_explicit_resume_preserve_actual_results",
        "native_source_memory_preserves_a_complete_reloadable_fleet",
        "prepared_numeric_facts_do_not_admit_a_run",
        "admitted_result_retains_original_utility_checkpoint_and_calibration_requirement",
        "mismatched_numeric_predecessor_still_fails_before_admission",
    ),
    "codex-hepta-ndu": (
        "evaluator::tests::invalid_scalarization_is_rejected_for_every_frontier_shape",
        "owner::tests::owner_rejects_invalid_scalarization_before_opening_projection_store",
    ),
    "codex-hepta-neuron": (
        "f32_word_stem::tests::exact_word_rounding_keeps_halfway_even_signs_and_boundaries",
        "f32_word_stem::tests::invalid_words_reject_before_any_rounding_or_clamping",
        "f32_word_stem::tests::actual_stem_truncates_negative_dot_product_and_omits_missing_bias",
        "f32_word_stem::tests::original_words_kind_and_declared_identities_survive_equal_quantization",
        "f32_word_stem::tests::changed_frozen_projector_changes_binding_even_when_slot_is_missing",
        "f32_word_stem::tests::wrong_slot_empty_identity_shape_and_all_missing_never_make_output",
        "f32_word_stem::tests::existing_stem_output_range_failure_is_preserved",
        "f32_cell_owner_consumes_state_mask_and_replays_without_dispatch",
        "f32_cell_indeterminate_dispatch_keeps_pending_and_reads_only_original",
        "f32_cell_bytes_and_wide_clock_values_are_real_features_not_only_digests",
        "f32_cell_deadline_mask_and_byte_limits_reject_without_discarding_input",
        "f32_cell_old_layout_and_changed_owner_frontier_never_dispatch",
        "post_control_owner_failures_preserve_both_results_without_resolving_missing_cost",
        "later_batch_owner_failure_keeps_the_complete_original_return_without_redispatch",
        "single_queue_cost_and_policy_survive_errors_and_lost_measurement_ack",
        "batch_queue_cost_and_policy_survive_native_errors_and_lost_measurement_ack",
    ),
}
PIN_COUNT = 280
CHANGED_RUST_COUNT = 69
SOURCE_BASE_DISTANCE = 66
ALL_CHANGED_COUNT = 2022
ARCHIVED_RUST_COUNT = 18
SNAPSHOT_PATH_LIMIT = 320


def need(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def binary_identity(path, cutoff):
    need(path.is_file() and not path.is_symlink() and os.access(path, os.X_OK), "actual regular executable codex binary")
    before = path.stat()
    sha256 = hashlib.sha256()
    blob = hashlib.sha1(b"blob " + str(before.st_size).encode() + b"\0")
    size = 0
    with path.open("rb") as stream:
        while block := stream.read(256 * 1024):
            need(time.monotonic() < cutoff, "binary identity observation deadline")
            size += len(block); sha256.update(block); blob.update(block)
    after = path.stat()
    need(size == before.st_size and (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
         == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "binary unchanged during full-byte identity read")
    return {"bytes": size, "sha256": sha256.hexdigest(), "git_blob": blob.hexdigest()}


def owned(name):
    leaf = Path(name).name
    return (name.endswith(".rs") or leaf in {"justfile", "Cargo.toml", "pyproject.toml", "ruff.toml", ".ruff.toml", "rustfmt.toml", ".rustfmt.toml", "BUILD", "WORKSPACE", "MODULE.bazel"}
            or leaf.startswith(("BUILD.", "WORKSPACE.")) or name.endswith((".BUILD.bazel", ".MODULE.bazel", ".bzl", ".sky"))
            or ".bzl." in name or ".sky." in name
            or (name.startswith(("scripts/", ".github/", "sdk/python/")) and name.endswith((".py", ".pyi"))))


def main():
    need(all(type(v) is str and len(v) == 40 and all(c in "0123456789abcdef" for c in v)
             for v in (SOURCE, TREE, BASE)) and all(type(v) is int and v > 0
             for v in (PIN_COUNT, CHANGED_RUST_COUNT, SOURCE_BASE_DISTANCE)), "reviewed actual source binding required")
    parser = argparse.ArgumentParser()
    for name in ("source", "engineering", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    source, engineering, out = args.source.resolve(), args.engineering.resolve(), args.out.resolve()
    need(not out.exists() and not out.is_relative_to(source) and not out.is_relative_to(engineering), "fresh external evidence directory")
    out.mkdir(parents=True)
    for name in ("logs", "source", "engineering", "stages", "work", "work/target", "work/cargo_home"):
        (out / name).mkdir()
    start = time.monotonic()
    deadline = start + LIMITS["command_deadline"]
    report = {"schema": "hepta.cell-owner-three-crate.actions.v1", "source_commit": SOURCE, "source_tree": TREE, "format_base": BASE,
              "codex_build_passed": False, "codex_binary_unchanged": False, "tests_passed": False, "test_source_unchanged": False, "fix_exit_zero": False, "fmt_exit_zero": False,
              "gate_passed": False, "production_authority": False, "postprocessed_content_tested": False,
              "phases": {n: {"state": "not_started", "exit_code": None} for n in ("build_codex", "just_test", "just_fix", "just_fmt")},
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
                    row[suffix] = dict(identity(path.read_bytes()), path=path.relative_to(out).as_posix())
            save_json(prefix + ".json", row)

    def git(label, argv, cwd=source, allow_failure=False):
        return run(label, [tools["git"], "--no-pager", "-c", "gc.auto=0", "-c", "maintenance.auto=false", *argv], cwd, allow_failure=allow_failure)

    def text(path):
        return path.read_text().strip()

    def archives_absent():
        for pin in cfg["unmaterialized_archived_rust"]:
            name = pin["path"]
            need(name.startswith("experiments/multimodal_output_portfolio/control/continuation_20261217/") and name.endswith(".rs")
                 and not Path(name).is_absolute() and ".." not in Path(name).parts, "fixed archive Rust path")
            path = source / name
            need(not path.exists() and not path.is_symlink(), "archived Rust stays outside sparse worktree: " + name)

    def snapshot(stage):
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
        need(len(names) <= SNAPSHOT_PATH_LIMIT, "bounded complete source snapshot")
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
        result = {"files": rows, "tracked_changed": dirty, "untracked": untracked, "patch": identity(patch),
                  "worktree_clean": not status,
                  "pinned_bytes_unchanged": all(rows[p["path"]]["before"] == rows[p["path"]]["after"] for p in cfg["pins"]),
                  "allowed_fix_scope": not untracked and all(any(n.startswith(crate + "src/") for crate in CRATES) and n.endswith(".rs") for n in dirty)}
        save_json("stages/" + stage + "/snapshot.json", result)
        report["snapshots"][stage] = result
        archives_absent()
        return result

    def retain_junit():
        path = source / "codex-rs/target/nextest/local/junit.xml"
        need(path.is_file() and path.stat().st_size <= 8 * 1024**2, "complete bounded original JUnit")
        raw = path.read_bytes()
        save("junit.xml", raw)
        cases = list(ET.fromstring(raw).iter("testcase"))
        need(cases and all(not any(c.find(tag) is not None for tag in ("failure", "error", "skipped")) for c in cases),
             "all reported tests passed and were not skipped")
        selected = {}
        for binary, names in REQUIRED.items():
            need(any(c.get("classname") == binary for c in cases), "actual whole selected crate unit results: " + binary)
            for name in names:
                matches = [c for c in cases if c.get("classname") == binary and c.get("name", "").split("::")[-1] == name.split("::")[-1]]
                need(len(matches) == 1, "unique required test " + binary + "::" + name)
                selected[binary + "::" + name] = dict(matches[0].attrib)
        by_binary = {}
        for case in cases:
            binary = case.get("classname", "")
            by_binary[binary] = by_binary.get(binary, 0) + 1
        report["junit"] = {**identity(raw), "origin": str(path), "observed_testcases": len(cases),
                           "observed_by_binary": by_binary, "required_tests": selected,
                           "repository_retry_policy_unchanged": True,
                           "all_attempts_success_claimed": False}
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
        need(cfg["schema"] == "hepta.cell-owner-three-crate.actions.run.v1" and (cfg["source_commit"], cfg["source_tree"], cfg["base_commit"]) == (SOURCE, TREE, BASE), "fixed source contract")
        need(len(cfg["pins"]) == PIN_COUNT and len({p["path"] for p in cfg["pins"]}) == PIN_COUNT and len(set(cfg["changed_rust"])) == CHANGED_RUST_COUNT, "fixed unique original pins and exact Rust changes")
        need(cfg["required_tests"] == {k: list(v) for k, v in REQUIRED.items()}, "fixed complete required test bindings")
        need(len(cfg["all_changed_paths"]) == len(set(cfg["all_changed_paths"])) == ALL_CHANGED_COUNT, "complete fixed source/base changed paths")
        archived = cfg["unmaterialized_archived_rust"]
        need(len(archived) == len({p["path"] for p in archived}) == ARCHIVED_RUST_COUNT, "unique exact archived Rust catalog")
        archive_names = {p["path"] for p in archived}
        materialized = set(cfg["materialized_changed_rust"])
        need(materialized.isdisjoint(archive_names) and materialized | archive_names == set(cfg["changed_rust"]) and len(materialized) == 51
             and materialized <= {p["path"] for p in cfg["pins"]}, "all active changed Rust is pinned")
        archives_absent()
        need({p["path"] for p in cfg["engineering_sources"]} == {GATE + "/run_cell_owner_three_crate_ci.py", WORKFLOW}, "helper and workflow pins")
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
        need(Path(__file__).resolve() == engineering / GATE / "run_cell_owner_three_crate_ci.py", "actual helper identity")
        need(platform.system() == "Linux" and platform.machine() == "x86_64" and platform.python_version() == "3.12.16" and sys.implementation.name == "cpython", "fixed runner and Python")
        need(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize, "unmodified Python checks")
        need(env.get("GITHUB_REPOSITORY") == "TrillionniumFoundation/hepta-private-ci" and env.get("GITHUB_EVENT_NAME") == "push"
             and env.get("GITHUB_RUN_ATTEMPT") == "1" and env.get("GITHUB_REF") == "refs/heads/research/ndu-controlled-generation-20261213", "single original push event")
        need(all(env.get("NDU_" + n + "_OUTCOME") == "success" for n in ("PYTHON", "TOOLS", "RUST")), "tool setup outcomes")
        need(not any(env.get(k) for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS", "RUSTC", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "CARGO_BUILD_RUSTC", "CARGO_BUILD_TARGET", "NEXTEST_USER_CONFIG_FILE", "CLIPPY_CONF_DIR", "CLIPPY_ARGS", "CARGO_BIN_EXE_codex", "CODEX_RELEASE_SOURCE_SHA", "CODEX_BUILD_SOURCE_DIRTY")), "no inherited execution overrides")
        need(not any(k in env for k in ("CARGO_BIN_EXE_codex", "CODEX_RELEASE_SOURCE_SHA", "CODEX_BUILD_SOURCE_DIRTY",
                                       "RUNFILES_MANIFEST_ONLY", "RUNFILES_DIR", "RUNFILES_MANIFEST_FILE")), "no inherited binary or Bazel runfiles binding")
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
        need(text(git("base_distance", ["rev-list", "--count", BASE + "..HEAD"])) == str(SOURCE_BASE_DISTANCE), "fixed real ancestry")
        need(set(text(git("sparse_scope", ["sparse-checkout", "list"])).splitlines()) == {".cargo", "codex-rs", "docs", "scripts"}, "complete genuine workspace, compile data and scripts")
        git("complete_source_tree", ["ls-tree", "-r", "-l", "-z", "HEAD", "--", ".cargo", "codex-rs", "docs", "scripts", "AGENTS.md", "justfile"])
        for scope, checkout, pins in (("source", source, cfg["pins"]), ("engineering", engineering, cfg["engineering_sources"] + [{"path": run_name, **identity(raw)}])):
            tree = git(scope + "_pinned_tree", ["ls-tree", "-z", "HEAD", "--", *[p["path"] for p in pins]], checkout).read_bytes()
            found = {v.split(b"\t", 1)[1].decode(): v.split(b"\t", 1)[0].split()[2].decode() for v in tree.split(b"\0") if v}
            need(found == {p["path"]: p["git_blob"] for p in pins}, "real tree pinned identities " + scope)
        archive_tree = git("unmaterialized_archived_rust_tree", ["ls-tree", "-z", "HEAD", "--", *[p["path"] for p in archived]]).read_bytes()
        archive_found = {v.split(b"\t", 1)[1].decode(): tuple(x.decode() for x in v.split(b"\t", 1)[0].split()) for v in archive_tree.split(b"\0") if v}
        need(archive_found == {p["path"]: (p["mode"], "blob", p["git_blob"]) for p in archived}, "all nonmaterialized archive modes and identities belong to fixed source")
        report["unmaterialized_archived_rust"] = archived
        report["snapshot_path_limit"] = SNAPSHOT_PATH_LIMIT
        diff = git("full_tree_diff", ["diff", "--name-only", "--no-renames", "-z", BASE, "HEAD", "--"]).read_bytes()
        need(diff.endswith(b"\0"), "complete nonempty NUL diff")
        changed = [os.fsdecode(p) for p in diff.split(b"\0") if p]
        need(len(changed) == ALL_CHANGED_COUNT and set(changed) == set(cfg["all_changed_paths"]), "complete source/base NUL path set")
        need({p for p in changed if p.endswith(".rs")} == set(cfg["changed_rust"]), "exact active and archived changed Rust sources")
        need(all(not owned(p) or p in cfg["changed_rust"] for p in changed), "no omitted additional formatter owners")
        source_checked = True
        need(snapshot("before_build")["worktree_clean"], "clean fixed source before binary build")
        run("build_codex", [tools["cargo"], "build", "--locked", "-p", "codex-cli", "--bin", "codex"], source / "codex-rs", LIMITS["build_codex"])
        codex = out / "work/target/debug/codex"
        report["codex_binary"] = {"path": str(codex), "before_test": binary_identity(codex, deadline),
                                  "source_commit": SOURCE, "source_tree": TREE, "build_label": "build_codex",
                                  "embedded_release_identity": "ordinary unbound build; source linkage is the actual pinned checkout and command"}
        report["codex_binary"]["reported_version"] = text(run("codex_version", [str(codex), "--version"], source, LIMITS["short"]))
        need(0 < len(report["codex_binary"]["reported_version"]) <= 4096, "observed CLI version output")
        report["codex_build_passed"] = True
        env["CARGO_BIN_EXE_codex"] = str(codex)
        report["environment"]["CARGO_BIN_EXE_codex"] = str(codex)
        need(snapshot("before_test")["worktree_clean"], "binary build preserved clean fixed source before tests")
        need(not (source / "codex-rs/target/nextest/local/junit.xml").exists(), "no preexisting JUnit report")
        run("just_test", [tools["just"], "test", "--locked", "-p", "codex-hepta-neuron", "-p", "codex-hepta-ndu", "-p", "codex-hepta-agentd", "--success-output", "immediate"], source / "codex-rs", LIMITS["test"])
        report["tests_passed"] = True
        after_test = snapshot("after_test")
        report["test_source_unchanged"] = after_test["worktree_clean"] and after_test["pinned_bytes_unchanged"]
        need(report["test_source_unchanged"], "tests preserved the fixed whole Neuron/NDU/Agentd source")
        retain_junit()
        run("just_fix", [tools["just"], "fix", "-p", "codex-hepta-neuron", "-p", "codex-hepta-ndu", "-p", "codex-hepta-agentd"], source / "codex-rs", LIMITS["fix"], allow_failure=True)
        report["fix_exit_zero"] = report["phases"]["just_fix"]["exit_code"] == 0
        need(snapshot("after_fix")["allowed_fix_scope"], "fix changes limited to the three declared crate Rust sources")
        run("just_fmt", [tools["just"], "fmt", "--base", BASE], source / "codex-rs", LIMITS["fmt"], allow_failure=True)
        report["fmt_exit_zero"] = report["phases"]["just_fmt"]["exit_code"] == 0
        need(snapshot("after_fmt")["allowed_fix_scope"], "format changes limited to the three declared crate Rust sources")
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
        if "codex_binary" in report and not unsafe_group:
            try:
                report["codex_binary"]["final"] = binary_identity(Path(report["codex_binary"]["path"]), capture_deadline)
                report["codex_binary_unchanged"] = report["codex_binary"]["final"] == report["codex_binary"]["before_test"]
            except BaseException as exc:
                report["codex_binary_final_observation_error"] = repr(exc)
        junit = source / "codex-rs/target/nextest/local/junit.xml"
        report["junit_original_origin"] = str(junit)
        if junit.is_file() and not (out / "junit.xml").exists():
            save("junit.xml", junit.read_bytes())
        report["pre_publication_elapsed_seconds"] = time.monotonic() - start
        report["usage_before_publication"] = {n: {"user_cpu_seconds": r.ru_utime, "system_cpu_seconds": r.ru_stime, "maxrss_bytes": r.ru_maxrss * 1024}
            for n, r in (("self", resource.getrusage(resource.RUSAGE_SELF)), ("reaped_children", resource.getrusage(resource.RUSAGE_CHILDREN)))}
        report["aggregate_reaped_cpu_seconds"] = sum(r["user_cpu_seconds"] + r["system_cpu_seconds"] for r in report["usage_before_publication"].values())
        report["peak_RSS_values_not_additive"] = True
        report["gate_passed"] = all(report.get(k) for k in ("codex_build_passed", "codex_binary_unchanged", "tests_passed", "test_source_unchanged", "fix_exit_zero", "fmt_exit_zero", "final_capture_complete", "allowed_fix_scope")) and "junit" in report and not any(k in report for k in ("error", "final_observation_error")) and not unsafe_group
        save_json("execution_receipt.json", report)
        files = [p for parent in (out / "source", out / "engineering", out / "logs", out / "stages") for p in parent.rglob("*") if p.is_file()]
        files += [out / name for name in ("execution_receipt.json", "junit.xml") if (out / name).is_file()]
        save_json("artifact_manifest.json", {"scope": "original source, stages, logs and JUnit; excludes this manifest, work directory and outer workflow metadata", "files": {p.relative_to(out).as_posix(): identity(p.read_bytes()) for p in files}})
    print(json.dumps({k: report[k] for k in ("gate_passed", "tests_passed", "fix_exit_zero", "fmt_exit_zero", "postprocessed_content_tested")}), flush=True)
    return 0 if report["gate_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
