#!/usr/bin/env python3
"""Fixed-source postprocessing only; bind original passed tests without rerunning them."""
import argparse, hashlib, json, os, platform, resource, shutil, signal, subprocess, sys, tempfile, time
from pathlib import Path
from xml.etree import ElementTree as ET

SOURCE = "c911cf56783ae461e2ec4093f47adedd97829958"
TREE = "586e42cf07337bc51c2e6673ab13a70e61a28ea2"
BASE = "9d0250c8af9915117496c477f81f51f38988fd38"
GATE = "experiments/multimodal_output_portfolio/control/continuation_20261217/microbatch_worker_postprocess_c911_v1"
WORKFLOW = ".github/workflows/ndu-microbatch-worker-postprocess-c911-v1.yml"
LIMITS = {"command_deadline": 4500, "fix": 1800, "fmt": 120, "short": 30, "cleanup": 2, "final_capture": 90}
CRATES = ("codex-rs/hepta-infer-worker-host/",)
CONTROLLED_NONRUST = ()
REQUIRED = {
    "codex-hepta-infer-worker-host": (
        "native_app_server::tests::real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone",
        "neuron_microbatch::tests::reference_worker_executes_exactly_one_batch_and_commits_metrics",
        "neuron_microbatch::tests::rejects_generation_deadline_and_duplicate_reservations_before_backend",
        "neuron_microbatch::tests::adversarial_backend_reordering_fails_closed_and_never_commits_metric",
        "neuron_microbatch::tests::native_batch_authority_claims_exact_ndu_and_prevents_unauthorized_backend_use",
        "neuron_microbatch::tests::signed_backend_failure_fences_the_owner_and_freezes_the_plan_on_reopen",
        "neuron_microbatch::tests::signed_batch_expiry_must_not_outlive_plan_deadline",
        "neuron_microbatch::tests::snapshot_freeze_rejects_non_q24_features_and_accepts_exact_boundaries",
        "neuron_microbatch::tests::backend_output_extremes_fail_closed_without_metrics_ack",
        "neuron_microbatch::tests::full_metrics_wal_rejects_batch_before_backend",
        "neuron_microbatch::tests::backend_error_observation_survives_owner_error_without_authorizing_replay",
        "neuron_microbatch::tests::rejected_backend_values_remain_unvalidated_and_bound_to_the_original_plan",
        "neuron_microbatch::tests::metrics_failure_preserves_return_and_unacknowledged_proposal_across_read_only_inspection",
    ),
}
PIN_COUNT = 328
CHANGED_RUST_COUNT = 3
SOURCE_BASE_DISTANCE = 1
ALL_CHANGED_COUNT = 13
ARCHIVED_RUST_COUNT = 0
SNAPSHOT_PATH_LIMIT = 384
PRIOR_EVENT = "ecec61a30f74bc34d64e4662b3aaa673f6f5ce48"
PRIOR_RUN, PRIOR_JOB = 50479132867, 155757190587
PRIOR_FILES = {
    "execution_receipt.json": {"bytes":846888,"sha256":"6a9989d15b90e41d7e231db10b84e3dcc7e855264421b4aa19583a178e2957fe","git_blob":"26c379436af5f544f56842ebf0101d2ee81489a7"},
    "junit.xml": {"bytes":32491,"sha256":"0748fbce6ba226ed9154ab7edc47a7c94794c1f9b7f419c3a4946919889e3e56","git_blob":"43bb12c03fd149d782f7bfd6bef3370042022abe"},
    "workflow_context.json": {"bytes":208,"sha256":"eaba846fce80ccf570a3bb61eb299530fbba8b391550cf11c1485041b457b24e","git_blob":"a62135ef8710c0cbe08995b8247135af5625656e"},
    "workflow_steps.json": {"bytes":831,"sha256":"d639c2da60f274db7944a7e6e4f2b66307f43a1f3b740ce7e9ca6b350cf8632a","git_blob":"e3b53cd461dc051554844e177dbde8ea26a6f1de"},
    "RUN_ACTIONS.original.json": {"bytes":98392,"sha256":"c8b0260eeb9ebb978766206929aaf2cc09538582c482074c9aa97be9ca840715","git_blob":"08e9abb9a1e9695fb3d1ccc6ad256b3e46e949bd"},
    "normal_run.json": {"bytes":14975,"sha256":"97d02f3de6fc81f5ca69f18e4825320ad1034b29771cd8a1f6791302a140d18b","git_blob":"341d0a6e3c00ac407c0dd547ca9f77816357195d"},
    "normal_jobs.json": {"bytes":2430,"sha256":"393ca538bb823693933da211518e54408fbe6b77b84a2e7c907e0c9d9ae5da4b","git_blob":"e47154c78b09f0ca4a80a50d07d1828a90bada82"},
}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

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
    report = {"schema": "hepta.microbatch-worker-postprocess.actions.v1", "source_commit": SOURCE, "source_tree": TREE, "format_base": BASE,
              "original_evidence_verified": False, "original_tests_passed": False, "new_tests_executed": False,
              "fix_exit_zero": False, "fmt_exit_zero": False, "same_source_test_evidence_applicable": False,
              "gate_passed": False, "gate_scope": "postprocessing-only", "combined_fixed_source_validation_complete": False,
              "production_authority": False, "postprocessed_content_tested": False,
              "phases": {n: {"state": "not_started", "exit_code": None} for n in ("just_fix", "just_fmt")},
              "snapshots": {}, "commands": [], "limits": LIMITS, "gate_command_replays": 0, "scientific_trial": False,
              "physical_memory_or_aggregate_cpu_limit_claimed": False, "nextest_policy": "original evidence only; no new tests"}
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
                  "allowed_fix_scope": not untracked and all(any(n.startswith(crate + subtree) for crate in CRATES for subtree in ("src/", "tests/")) and n.endswith(".rs") for n in dirty)}
        save_json("stages/" + stage + "/snapshot.json", result)
        report["snapshots"][stage] = result
        archives_absent()
        return result

    def verify_prior_evidence():
        originals = {}
        for name, expected in PRIOR_FILES.items():
            path = engineering / GATE / "prior" / name
            need(path.is_file() and not path.is_symlink() and path.stat().st_size == expected["bytes"], "exact prior evidence " + name)
            data = path.read_bytes()
            need(identity(data) == expected, "immutable prior bytes " + name)
            originals[name] = data
        old, old_cfg = json.loads(originals["execution_receipt.json"]), json.loads(originals["RUN_ACTIONS.original.json"])
        context, steps = json.loads(originals["workflow_context.json"]), json.loads(originals["workflow_steps.json"])
        old_run, old_jobs = json.loads(originals["normal_run.json"]), json.loads(originals["normal_jobs.json"])
        need(context == {"sha": PRIOR_EVENT, "run_id": str(PRIOR_RUN), "run_attempt": "1", "source_commit": SOURCE, "format_base": BASE}, "original artifact workflow context")
        need((old_run["id"], old_run["head_sha"], old_run["run_attempt"], old_run["status"], old_run["conclusion"], old_run["event"])
             == (PRIOR_RUN, PRIOR_EVENT, 1, "completed", "failure", "push"), "normal original Actions terminal")
        jobs = old_jobs["jobs"]
        need(len(jobs) == 1 and (jobs[0]["id"], jobs[0]["run_id"], jobs[0]["status"], jobs[0]["conclusion"])
             == (PRIOR_JOB, PRIOR_RUN, "completed", "failure"), "normal original job terminal")
        need(steps["gate"]["outcome"] == "failure" and all(steps[n]["outcome"] == "success" for n in ("engineering", "source", "python", "tools", "rust")), "preserve original platform failure")
        need(old["schema"] == "hepta.microbatch-observation-worker.actions.v1" and old_cfg["schema"] == "hepta.microbatch-observation-worker.actions.run.v1"
             and (old["source_commit"], old["source_tree"], old["format_base"], old["engineering_event_sha"]) == (SOURCE, TREE, BASE, PRIOR_EVENT)
             and (old_cfg["source_commit"], old_cfg["source_tree"], old_cfg["base_commit"]) == (SOURCE, TREE, BASE), "original fixed source identity")
        need(old_cfg["pins"] == cfg["pins"] and old_cfg["required_tests"] == {k: list(v) for k, v in REQUIRED.items()}, "same complete historical pin and required sets")
        expected = {p["path"]: {k: p[k] for k in ("bytes", "sha256", "git_blob")} for p in cfg["pins"]}
        seen = [p for p in old["verified_pins"] if p["scope"] == "source"]
        need(len(seen) == PIN_COUNT and {p["path"]: {k: p[k] for k in ("bytes", "sha256", "git_blob")} for p in seen} == expected, "all original verified source pins")
        need(set(old["snapshots"]) == {"before_build", "before_test", "after_test", "final"}, "complete original snapshot stages")
        for name, snap in old["snapshots"].items():
            need(snap["worktree_clean"] is True and snap["pinned_bytes_unchanged"] is True and snap["allowed_fix_scope"] is True
                 and snap["tracked_changed"] == [] and snap["untracked"] == [] and snap["patch"] == identity(b"")
                 and snap["files"] == {p: {"before": v, "after": v} for p, v in expected.items()}, "original complete unchanged source snapshot " + name)
        need(all(old[k] is True for k in ("codex_build_passed", "codex_binary_unchanged", "tests_passed", "test_source_unchanged", "final_capture_complete", "final_worktree_clean"))
             and old["gate_passed"] is False and old["patch_requires_review"] is False and old["error"] == "ValueError('command timeout')", "original passed tests and failed postprocessing retained")
        need(old["codex_binary"]["before_test"] == old["codex_binary"]["final"] and old["codex_binary"]["source_commit"] == SOURCE
             and old["codex_binary"]["source_tree"] == TREE, "original source-built binary identity unchanged")
        for phase, command in (("build_codex", ["build", "--locked", "-p", "codex-cli", "--bin", "codex"]),
                               ("just_test", ["test", "--locked", "-p", "codex-hepta-infer-worker-host", "--success-output", "immediate"])):
            row = old["phases"][phase]
            need(row["state"] == "completed" and row["exit_code"] == 0 and row["group_absent"] is True and row["argv"][1:] == command, "original completed phase " + phase)
        failed, fmt = old["phases"]["just_fix"], old["phases"]["just_fmt"]
        need(failed["state"] == "timed_out" and failed["timed_out"] is True and failed["exit_code"] == 143 and failed["group_absent"] is True
             and failed["timeout_seconds"] == 600 and old["limits"]["fix"] == 600
             and failed["argv"][1:] == ["fix", "-p", "codex-hepta-infer-worker-host"]
             and fmt == {"state": "not_started", "exit_code": None}, "original 600-second failure and unstarted fmt")
        raw = originals["junit.xml"]
        need(identity(raw) == {k: old["junit"][k] for k in ("bytes", "sha256", "git_blob")}, "original full JUnit identity")
        root = ET.fromstring(raw)
        cases = list(root.iter("testcase"))
        need(len(cases) == 150 and all(root.get(k) == v for k, v in (("tests", "150"), ("failures", "0"), ("errors", "0"), ("skipped", "0")))
             and all(not any(c.find(tag) is not None for tag in ("failure", "error", "skipped")) for c in cases), "150 original passed XML cases")
        selected, counts = {}, {}
        for case in cases:
            binary = case.get("classname", "")
            counts[binary] = counts.get(binary, 0) + 1
        for binary, names in REQUIRED.items():
            for name in names:
                matches = [c for c in cases if c.get("classname") == binary and c.get("name") == name]
                need(len(matches) == 1, "unique exact original required test " + name)
                selected[binary + "::" + name] = dict(matches[0].attrib)
        need(counts == {"codex-hepta-infer-worker-host": 141, "codex-hepta-infer-worker-host::bin/hepta-infer-worker": 4,
                        "codex-hepta-infer-worker-host::final_use_process": 1, "codex-hepta-infer-worker-host::runtime_codex_crash_matrix": 4}
             and counts == old["junit"]["observed_by_binary"] and selected == old["junit"]["required_tests"]
             and old["junit"]["observed_testcases"] == 150, "original binary counts and complete required attributes")
        report["original_evidence_verified"] = report["original_tests_passed"] = True
        report["original_evidence"] = {"run_id": PRIOR_RUN, "job_id": PRIOR_JOB, "event": PRIOR_EVENT, "files": PRIOR_FILES,
             "observed_testcases": 150, "observed_by_binary": counts, "required_tests": selected, "original_gate_passed": False,
             "original_fix": failed, "original_fmt": fmt, "test_source_unchanged": True, "new_tests_executed": False,
             "repository_retry_policy_unchanged": True, "all_historical_attempts_success_claimed": False}

    def interrupted(signum, frame):
        raise RuntimeError("received signal %s" % signum)

    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, interrupted)
    try:
        run_name = GATE + "/RUN_ACTIONS.json"
        raw = (engineering / run_name).read_bytes()
        cfg = json.loads(raw)
        save("engineering/" + run_name, raw)
        need(cfg["schema"] == "hepta.microbatch-worker-postprocess.actions.run.v1" and (cfg["source_commit"], cfg["source_tree"], cfg["base_commit"]) == (SOURCE, TREE, BASE), "fixed source contract")
        need(len(cfg["pins"]) == PIN_COUNT and len({p["path"] for p in cfg["pins"]}) == PIN_COUNT and len(set(cfg["changed_rust"])) == CHANGED_RUST_COUNT, "fixed unique original pins and exact Rust changes")
        need(cfg["required_tests"] == {k: list(v) for k, v in REQUIRED.items()}, "fixed complete historical required test bindings")
        need(len(cfg["all_changed_paths"]) == len(set(cfg["all_changed_paths"])) == ALL_CHANGED_COUNT, "complete fixed source/base changed paths")
        archived = cfg["unmaterialized_archived_rust"]
        need(len(archived) == len({p["path"] for p in archived}) == ARCHIVED_RUST_COUNT, "unique exact archived Rust catalog")
        archive_names = {p["path"] for p in archived}
        materialized = set(cfg["materialized_changed_rust"])
        need(materialized.isdisjoint(archive_names) and materialized | archive_names == set(cfg["changed_rust"]) and len(materialized) == 3
             and materialized <= {p["path"] for p in cfg["pins"]}, "all active changed Rust is pinned")
        need(cfg["controlled_nonrust_inputs"] == list(CONTROLLED_NONRUST)
             and set(CONTROLLED_NONRUST) <= {p["path"] for p in cfg["pins"]}, "exact changed Cargo input is pinned; not a postprocessing permission")
        archives_absent()
        expected_engineering = {GATE + "/run_worker_postprocess_ci.py", WORKFLOW} | {GATE + "/prior/" + n for n in PRIOR_FILES}
        need(len(cfg["engineering_sources"]) == len(expected_engineering) and {p["path"] for p in cfg["engineering_sources"]} == expected_engineering, "helper/workflow and exact original evidence pins")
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
        need(Path(__file__).resolve() == engineering / GATE / "run_worker_postprocess_ci.py", "actual helper identity")
        need(platform.system() == "Linux" and platform.machine() == "x86_64" and platform.python_version() == "3.12.16" and sys.implementation.name == "cpython", "fixed runner and Python")
        need(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize, "unmodified Python checks")
        need(env.get("GITHUB_REPOSITORY") == "TrillionniumFoundation/hepta-private-ci" and env.get("GITHUB_EVENT_NAME") == "push"
             and env.get("GITHUB_RUN_ATTEMPT") == "1" and env.get("GITHUB_REF") == "refs/heads/research/ndu-controlled-generation-20261213", "single original push event")
        need(all(env.get("NDU_" + n + "_OUTCOME") == "success" for n in ("PYTHON", "TOOLS", "RUST")), "tool setup outcomes")
        need(not any(env.get(k) for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS", "RUSTC", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "CARGO_BUILD_RUSTC", "CARGO_BUILD_TARGET", "NEXTEST_USER_CONFIG_FILE", "CLIPPY_CONF_DIR", "CLIPPY_ARGS", "CARGO_BIN_EXE_codex", "CODEX_RELEASE_SOURCE_SHA", "CODEX_BUILD_SOURCE_DIRTY")), "no inherited execution overrides")
        need(not any(k in env for k in ("CARGO_BIN_EXE_codex", "HEPTA_COGNITIVE_TEST_CODEX_EXE", "CODEX_RELEASE_SOURCE_SHA", "CODEX_BUILD_SOURCE_DIRTY",
                                       "RUNFILES_MANIFEST_ONLY", "RUNFILES_DIR", "RUNFILES_MANIFEST_FILE")), "no inherited binary or Bazel runfiles binding")
        short_tmp = Path(tempfile.mkdtemp(prefix="ht-", dir="/tmp"))
        temporary_stat = short_tmp.stat()
        need(short_tmp.parent == Path("/tmp") and not short_tmp.is_symlink() and len(os.fsencode(short_tmp)) <= 24
             and temporary_stat.st_uid == os.getuid() and temporary_stat.st_mode & 0o077 == 0, "short exclusive private postprocessing temporary root")
        report["temporary_directory"] = {"path": str(short_tmp), "uid": temporary_stat.st_uid, "mode": oct(temporary_stat.st_mode & 0o777),
                                         "scope": "create-only private postprocessing TMPDIR; contents not archived; retained for CI job lifetime"}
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
        need(not archived and ARCHIVED_RUST_COUNT == 0, "this exact fixed source/base diff has no archived Rust")
        report["unmaterialized_archived_rust"] = []
        report["snapshot_path_limit"] = SNAPSHOT_PATH_LIMIT
        diff = git("full_tree_diff", ["diff", "--name-only", "--no-renames", "-z", BASE, "HEAD", "--"]).read_bytes()
        need(diff.endswith(b"\0"), "complete nonempty NUL diff")
        changed = [os.fsdecode(p) for p in diff.split(b"\0") if p]
        need(len(changed) == ALL_CHANGED_COUNT and set(changed) == set(cfg["all_changed_paths"]), "complete source/base NUL path set")
        need({p for p in changed if p.endswith(".rs")} == set(cfg["changed_rust"]), "exact active and archived changed Rust sources")
        need(all(not owned(p) or p in cfg["changed_rust"] or p in CONTROLLED_NONRUST for p in changed), "no omitted additional formatter owners")
        verify_prior_evidence()
        source_checked = True
        need(snapshot("before_fix")["worktree_clean"], "clean fixed source before postprocessing")
        run("just_fix", [tools["just"], "fix", "-p", "codex-hepta-infer-worker-host"], source / "codex-rs", LIMITS["fix"], allow_failure=True)
        report["fix_exit_zero"] = report["phases"]["just_fix"]["exit_code"] == 0
        need(snapshot("after_fix")["allowed_fix_scope"], "fix changes limited to declared worker-host src/tests Rust; Cargo and other inputs unchanged")
        run("just_fmt", [tools["just"], "fmt", "--base", BASE], source / "codex-rs", LIMITS["fmt"], allow_failure=True)
        report["fmt_exit_zero"] = report["phases"]["just_fmt"]["exit_code"] == 0
        need(snapshot("after_fmt")["allowed_fix_scope"], "format changes limited to declared worker-host src/tests Rust; Cargo and other inputs unchanged")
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
                report["same_source_test_evidence_applicable"] = report["original_evidence_verified"] and final["worktree_clean"] and final["pinned_bytes_unchanged"]
            except BaseException as exc:
                report["final_observation_error"] = repr(exc)
        else:
            report["final_observation_skipped"] = "source admission incomplete or owned group cleanup unconfirmed"
        report["pre_publication_elapsed_seconds"] = time.monotonic() - start
        report["usage_before_publication"] = {n: {"user_cpu_seconds": r.ru_utime, "system_cpu_seconds": r.ru_stime, "maxrss_bytes": r.ru_maxrss * 1024}
            for n, r in (("self", resource.getrusage(resource.RUSAGE_SELF)), ("reaped_children", resource.getrusage(resource.RUSAGE_CHILDREN)))}
        report["aggregate_reaped_cpu_seconds"] = sum(r["user_cpu_seconds"] + r["system_cpu_seconds"] for r in report["usage_before_publication"].values())
        report["peak_RSS_values_not_additive"] = True
        report["gate_passed"] = all(report.get(k) for k in ("original_evidence_verified", "fix_exit_zero", "fmt_exit_zero", "final_capture_complete", "allowed_fix_scope")) and not any(k in report for k in ("error", "final_observation_error")) and not unsafe_group
        report["combined_fixed_source_validation_complete"] = report["gate_passed"] and report["same_source_test_evidence_applicable"]
        save_json("execution_receipt.json", report)
        files = [p for parent in (out / "source", out / "engineering", out / "logs", out / "stages") for p in parent.rglob("*") if p.is_file()]
        files += [out / "execution_receipt.json"]
        save_json("artifact_manifest.json", {"scope": "original source, stages, logs, immutable previous-run evidence and current receipt; excludes this manifest, work directory and outer workflow metadata", "files": {p.relative_to(out).as_posix(): identity(p.read_bytes()) for p in files}})
    print(json.dumps({k: report[k] for k in ("gate_passed", "original_tests_passed", "new_tests_executed", "fix_exit_zero", "fmt_exit_zero", "same_source_test_evidence_applicable", "postprocessed_content_tested")}), flush=True)
    return 0 if report["gate_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
