#!/usr/bin/env python3
"""Pinned prior 236-test evidence -> independent cache fix -> format; no test rerun."""
import argparse, hashlib, json, os, platform, resource, shutil, signal, subprocess, sys, tempfile, time
from pathlib import Path
from xml.etree import ElementTree as ET

SOURCE = "f6c34307bdd884b577783bac6e5617779eaaaae9"
TREE = "d0f02b1772c101b8aea870df5e1fe3b1b362dfce"
BASE = "c3955df63675bcfdb759974d914d585e21980731"
GATE = "experiments/multimodal_output_portfolio/control/continuation_20261217/sequence_cache_postprocess_v1"
WORKFLOW = ".github/workflows/ndu-sequence-cache-postprocess-v1.yml"
LIMITS = {"command_deadline": 2040, "fix": 1800, "fmt": 120, "short": 30, "cleanup": 2, "final_capture": 90}
PRIOR_EVENT = "7c6aef7e557b5397e68ec01f46d9dca82f81df26"
PRIOR_RUN = "50373299389"
PRIOR_PINS = {
    "receipt.json": {
        "bytes": 136859,
        "sha256": "847f8818b28f8b705c7e4d78530b9922f29c55f4ec40622f36240ab699df566b",
        "git_blob": "5f5816317479a5790edce81968742b4d71680541"
    },
    "junit.xml": {
        "bytes": 49791,
        "sha256": "a7c99f9dd9389bff47840cae681ee59e8652c0d2a2f9ef495b1111436896403f",
        "git_blob": "541febc273bcd57536857126bd2f26286b98537a"
    },
    "workflow_context.json": {
        "bytes": 208,
        "sha256": "d81feeeab7bf1f485b7b8d39553dccd0e5ed8c2e9352fe8424d4055e904ee92d",
        "git_blob": "52aeec820dbb20942ebe897c2a5f872dc29783dd"
    },
    "RUN_ACTIONS.original.json": {
        "bytes": 10064,
        "sha256": "498c452bb27c7fe02821b70beb548099a217f071668f29b422c1a2c55e31b2a5",
        "git_blob": "fce02f064d67d083cd3488a2fe72d0ff9c56935e"
    }
}
RUST_PINS = {
    "codex-rs/hepta-infer-core/src/sequence_feature_cache_v4.rs": "24f306931f843c53ea4e2eb1694c735c7f30b2ba",
    "codex-rs/hepta-infer-core/src/sequence_feature_cache_v4_tests.rs": "fa1d07aa4075e62f3f1143a78d998f4e1c93bf38",
    "codex-rs/hepta-infer-core/src/sequence_feature_v3.rs": "55bf53df54f361d91877c7ebfe34b2fc3a21019d",
    "codex-rs/hepta-infer-worker-host/src/model_worker.rs": "ddbf4323e9854f54b23316ea242599d04d35ca79",
    "codex-rs/hepta-infer-worker-host/src/model_worker_sequence_cache_v4.rs": "cfa4eb239dae885daa679ec279c6d1267e68873f",
    "codex-rs/hepta-infer-worker-host/src/model_worker_sequence_v3_tests.rs": "f28c3fb7ae9ec8773025ecae5ccfc52996fbce47",
}
PACKAGES = ("codex-hepta-infer-core", "codex-hepta-infer-worker-host")
REQUIRED_TESTS = (
    "sequence_feature_v3::cache_v4::tests::revoked_borrow_and_owned_clone_keep_capacity_until_payloads_drop",
    "sequence_feature_v3::cache_v4::tests::expiry_replacement_charges_old_borrow_and_preserves_expected_hash",
    "sequence_feature_v3::cache_v4::tests::empty_cache_fences_persist_and_never_roll_back_or_admit_future_generation",
    "sequence_feature_v3::cache_v4::tests::fence_capacity_seals_reuse_and_keeps_outstanding_loan_charge",
    "sequence_feature_v3::cache_v4::tests::a_separately_borrowed_mask_keeps_the_retired_entry_charged",
    "model_worker::sequence_v3::tests::cached_sequence_read_revalidates_epoch_and_preserves_the_whole_observation",
    "native_app_server::tests::real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone",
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
    for name in ("logs", "source", "engineering", "stages", "prior", "work", "work/target", "work/cargo_home"):
        (out / name).mkdir()
    start = time.monotonic()
    deadline = start + LIMITS["command_deadline"]
    report = {"schema": "hepta.sequence-cache.postprocess.v1", "source_commit": SOURCE, "source_tree": TREE, "format_base": BASE,
              "prior_tests_verified": False, "tests_executed_this_gate": False, "cli_build_executed_this_gate": False,
              "fix_exit_zero": False, "fmt_exit_zero": False, "gate_passed": False, "production_authority": False,
              "postprocessed_content_tested": False, "semantic_equivalence_established": False,
              "gate_scope": "prior fixed-source test evidence and new fix/fmt process outcomes; changed output remains untested",
              "phases": {n: {"state": "not_started", "exit_code": None} for n in ("just_fix", "just_fmt")},
              "snapshots": {}, "commands": [], "limits": LIMITS, "gate_command_replays": 0, "scientific_trial": False,
              "physical_memory_or_aggregate_cpu_limit_claimed": False, "retest_required_if_semantics_change": True}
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
                  "worktree_clean": not status,
                  "pinned_bytes_unchanged": all(rows[p["path"]]["before"] == rows[p["path"]]["after"] for p in cfg["pins"]),
                  "allowed_fix_scope": not untracked and set(dirty) <= set(RUST_PINS)
                  and all(rows[n].get("protected_lines_unchanged") is True for n in RUST_PINS)}
        save_json("stages/" + stage + "/snapshot.json", result)
        report["snapshots"][stage] = result
        return result

    def verify_prior_test_evidence():
        need(cfg["prior_evidence"] == PRIOR_PINS, "four immutable prior original evidence identities")
        original = {}
        for name, pin in PRIOR_PINS.items():
            path = engineering / GATE / "prior" / name
            need(path.is_file() and not path.is_symlink() and path.stat().st_size == pin["bytes"], "prior evidence file " + name)
            data = path.read_bytes()
            need(identity(data) == pin, "complete prior evidence bytes " + name)
            save("prior/" + name, data)
            original[name] = data
        prior = json.loads(original["receipt.json"])
        prior_cfg = json.loads(original["RUN_ACTIONS.original.json"])
        context = json.loads(original["workflow_context.json"])
        need(context == {"sha": PRIOR_EVENT, "run_id": PRIOR_RUN, "run_attempt": "1", "source_commit": SOURCE, "format_base": BASE}, "exact prior event/run/source")
        need(prior["engineering_event_sha"] == PRIOR_EVENT and (prior["source_commit"], prior["source_tree"], prior["format_base"]) == (SOURCE, TREE, BASE), "prior actual source identity")
        need(prior["schema"] == "hepta.sequence-cache.actions.v3" and prior_cfg["schema"] == "hepta.sequence-cache.actions.run.v3", "original V3 schemas")
        need((prior_cfg["source_commit"], prior_cfg["source_tree"], prior_cfg["base_commit"]) == (SOURCE, TREE, BASE), "prior declared source identity")
        need(all(prior_cfg[k] == cfg[k] for k in ("pins", "changed_rust", "packages", "required_tests")), "same complete source pins and package/test scope")
        actual_pins = [{k: p[k] for k in ("path", "bytes", "sha256", "git_blob")} for p in prior["verified_pins"] if p["scope"] == "source"]
        need(actual_pins == cfg["pins"], "prior actual 34 source identities")
        need(prior["tests_passed"] is True and prior["test_source_unchanged"] is True and prior["junit_original_complete"] is True, "actual prior test success with unchanged source")
        test, fix = prior["phases"]["just_test"], prior["phases"]["just_fix"]
        need(test["argv"][1:] == ["test", "--locked", "-p", PACKAGES[0], "-p", PACKAGES[1]]
             and test["exit_code"] == 0 and test["state"] == "completed" and test["group_absent"] is True and not test.get("timed_out"), "prior whole-crate command succeeded")
        need(prior["gate_passed"] is False and fix["state"] == "timed_out" and fix["group_absent"] is True
             and fix["timeout_seconds"] == 600 and prior["phases"]["just_fmt"]["state"] == "not_started", "preserved failed V3 fix-timeout history")
        for stage in ("before_test", "after_test", "final"):
            snap = prior["snapshots"][stage]
            need(snap["worktree_clean"] and snap["pinned_bytes_unchanged"] and not snap["tracked_changed"] and not snap["untracked"], "prior clean " + stage)
            for pin in cfg["pins"]:
                expected = {k: pin[k] for k in ("bytes", "sha256", "git_blob")}
                need(snap["files"][pin["path"]]["before"] == expected == snap["files"][pin["path"]]["after"], "prior source bytes " + stage + " " + pin["path"])
        junit_raw = original["junit.xml"]
        need(prior["junit_original"] == identity(junit_raw), "receipt binds exact prior JUnit")
        cases = list(ET.fromstring(junit_raw).iter("testcase"))
        need(len(cases) == 236 and all(not any(c.find(t) is not None for t in ("failure", "error", "skipped")) for c in cases), "all 236 prior cases passed without skip")
        selected = {}
        for name in REQUIRED_TESTS:
            matches = [c for c in cases if c.get("name", "").split("::")[-1] == name.split("::")[-1]]
            need(len(matches) == 1, "unique prior required test " + name)
            selected[name] = {"attributes": dict(matches[0].attrib), "child_tags": [node.tag for node in matches[0]]}
        report["prior_evidence"] = PRIOR_PINS
        report["prior_test_evidence"] = {"run_id": PRIOR_RUN, "run_attempt": "1", "event_sha": PRIOR_EVENT,
            "observed_testcases": len(cases), "required_tests": selected, "original_fix_state": fix["state"],
            "original_gate_passed": False, "scope": "source bytes before new postprocessing; normal platform provenance supplied by ROOT"}
        report["prior_tests_verified"] = True

    def interrupted(signum, frame):
        raise RuntimeError("received signal %s" % signum)

    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, interrupted)
    try:
        run_name = GATE + "/RUN_ACTIONS.json"
        raw = (engineering / run_name).read_bytes()
        cfg = json.loads(raw)
        save("engineering/" + run_name, raw)
        need(cfg["schema"] == "hepta.sequence-cache.postprocess.run.v1" and (cfg["source_commit"], cfg["source_tree"], cfg["base_commit"]) == (SOURCE, TREE, BASE), "fixed source contract")
        need(len(cfg["pins"]) == 34 and len({p["path"] for p in cfg["pins"]}) == 34 and len(cfg["changed_rust"]) == 6 and set(cfg["changed_rust"]) == set(RUST_PINS), "34 unique pins and six cache Rust paths")
        need({p["path"]: p["git_blob"] for p in cfg["pins"] if p["path"] in RUST_PINS} == RUST_PINS, "frozen six cache source identities")
        need(cfg["packages"] == list(PACKAGES) and cfg["required_tests"] == list(REQUIRED_TESTS), "exact two packages and seven required fixtures")
        need(len(cfg["engineering_sources"]) == 2 and {p["path"] for p in cfg["engineering_sources"]} == {GATE + "/run_sequence_cache_postprocess.py", WORKFLOW}, "helper and workflow pins")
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
        need(Path(__file__).resolve() == engineering / GATE / "run_sequence_cache_postprocess.py", "actual helper identity")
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
             and temporary_stat.st_uid == os.getuid() and temporary_stat.st_mode & 0o077 == 0, "short exclusive private temporary root")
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
        need(text(git("base_distance", ["rev-list", "--count", BASE + "..HEAD"])) == "5", "fixed real ancestry")
        need(set(text(git("sparse_scope", ["sparse-checkout", "list"])).splitlines()) == {".cargo", "codex-rs", "docs", "scripts"}, "complete genuine workspace, compile data and scripts")
        git("complete_source_tree", ["ls-tree", "-r", "-l", "-z", "HEAD", "--", ".cargo", "codex-rs", "docs", "scripts", "AGENTS.md", "justfile"])
        for scope, checkout, pins in (("source", source, cfg["pins"]), ("engineering", engineering, cfg["engineering_sources"] + [{"path": run_name, **identity(raw)}]
                + [{"path": GATE + "/prior/" + name, **pin} for name, pin in PRIOR_PINS.items()])):
            tree = git(scope + "_pinned_tree", ["ls-tree", "-z", "HEAD", "--", *[p["path"] for p in pins]], checkout).read_bytes()
            found = {v.split(b"\t", 1)[1].decode(): v.split(b"\t", 1)[0].split()[2].decode() for v in tree.split(b"\0") if v}
            need(found == {p["path"]: p["git_blob"] for p in pins}, "real tree pinned identities " + scope)
        diff = git("full_tree_diff", ["diff", "--name-only", "--no-renames", "-z", BASE, "HEAD", "--"]).read_bytes()
        need(diff.endswith(b"\0"), "complete nonempty NUL diff")
        changed = [os.fsdecode(p) for p in diff.split(b"\0") if p]
        need({p for p in changed if p.endswith(".rs")} == set(cfg["changed_rust"]), "exact six changed cache Rust sources")
        need(all(not owned(p) or p in cfg["changed_rust"] for p in changed), "no omitted additional formatter owners")
        source_checked = True
        verify_prior_test_evidence()
        need(snapshot("before_fix")["worktree_clean"], "clean fixed source before independent postprocessing")
        run("just_fix", [tools["just"], "fix", "-p", PACKAGES[0], "-p", PACKAGES[1]], source / "codex-rs", LIMITS["fix"], allow_failure=True)
        report["fix_exit_zero"] = report["phases"]["just_fix"]["exit_code"] == 0
        need(snapshot("after_fix")["allowed_fix_scope"], "fix preserves protected lines and the six cache Rust source scope")
        run("just_fmt", [tools["just"], "fmt", "--base", BASE], source / "codex-rs", LIMITS["fmt"], allow_failure=True)
        report["fmt_exit_zero"] = report["phases"]["just_fmt"]["exit_code"] == 0
        need(snapshot("after_fmt")["allowed_fix_scope"], "format preserves protected lines and the six cache Rust source scope")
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
        report["pre_publication_elapsed_seconds"] = time.monotonic() - start
        report["usage_before_publication"] = {n: {"user_cpu_seconds": r.ru_utime, "system_cpu_seconds": r.ru_stime, "maxrss_bytes": r.ru_maxrss * 1024}
            for n, r in (("self", resource.getrusage(resource.RUSAGE_SELF)), ("reaped_children", resource.getrusage(resource.RUSAGE_CHILDREN)))}
        report["aggregate_reaped_cpu_seconds"] = sum(r["user_cpu_seconds"] + r["system_cpu_seconds"] for r in report["usage_before_publication"].values())
        report["peak_RSS_values_not_additive"] = True
        report["gate_passed"] = all(report.get(k) for k in ("prior_tests_verified", "fix_exit_zero", "fmt_exit_zero", "final_capture_complete", "allowed_fix_scope")) and not any(k in report for k in ("error", "final_observation_error")) and not unsafe_group
        save_json("execution_receipt.json", report)
        files = [p for parent in (out / "source", out / "engineering", out / "logs", out / "stages", out / "prior") for p in parent.rglob("*") if p.is_file()]
        files += [out / "execution_receipt.json"]
        save_json("artifact_manifest.json", {"scope": "original source, stages, logs and pinned prior evidence; no new JUnit; excludes this manifest, work directory and outer workflow metadata", "files": {p.relative_to(out).as_posix(): identity_file(p) for p in files}})
    print(json.dumps({k: report[k] for k in ("gate_passed", "prior_tests_verified", "tests_executed_this_gate", "fix_exit_zero", "fmt_exit_zero", "postprocessed_content_tested")}), flush=True)
    return 0 if report["gate_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
