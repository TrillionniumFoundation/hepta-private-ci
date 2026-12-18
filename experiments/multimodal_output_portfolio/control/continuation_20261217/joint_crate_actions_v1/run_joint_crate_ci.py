#!/usr/bin/env python3
"""One independent Actions check of the fixed genuine Rust workspace."""
import argparse, hashlib, json, os, platform, resource, shutil, signal, subprocess, sys, time
from pathlib import Path

SOURCE = "e8732f21ade84a250128a8cf9a8cb3cf168d1da7"
TREE = "baf1251583cd220da0e597e4580f5a049231a74e"
BASE = "b451a9adf7e1eebbb81626a421815dee7c0ad61d"
GATE = "experiments/multimodal_output_portfolio/control/continuation_20261217/joint_crate_actions_v1"
WORKFLOW = ".github/workflows/ndu-joint-crate-engineering.yml"
LIMITS = {"command_deadline": 1380, "test": 1200, "fmt": 120, "short": 30, "cleanup": 2}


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
    parser = argparse.ArgumentParser()
    for name in ("source", "engineering", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    source, engineering, out = args.source.resolve(), args.engineering.resolve(), args.out.resolve()
    need(not out.exists() and not out.is_relative_to(source) and not out.is_relative_to(engineering), "fresh external evidence directory")
    out.mkdir(parents=True)
    for name in ("logs", "source", "engineering", "work", "work/target", "work/cargo_home", "work/tmp"):
        (out / name).mkdir()
    start = time.monotonic()
    deadline = start + LIMITS["command_deadline"]
    report = {"schema": "hepta.joint-crate.actions.v1", "source_commit": SOURCE, "source_tree": TREE, "format_base": BASE,
              "tests_passed": False, "fmt_exit_zero": False, "worktree_clean": False, "accepted": False,
              "commands": [], "limits": LIMITS, "gate_command_replays": 0, "scientific_trial": False,
              "physical_memory_or_aggregate_cpu_limit_claimed": False, "nextest_policy": "unchanged repository local profile"}
    env, unsafe_group = dict(os.environ), False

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
        try:
            remaining = min(seconds, deadline - time.monotonic() - 5)
            need(remaining > 0, "command admission deadline")
            row["timeout_seconds"] = remaining
            with (out / (prefix + ".stdout")).open("xb") as stdout, (out / (prefix + ".stderr")).open("xb") as stderr:
                process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, start_new_session=True)
                row["pid"] = row["pgid"] = process.pid
                try:
                    save_json(prefix + ".json", row)
                    row["exit_code"] = process.wait(timeout=remaining)
                except subprocess.TimeoutExpired:
                    row["timed_out"] = True
                finally:
                    cleanup(process, row)
                    row["exit_code"] = process.poll()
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

    def interrupted(signum, frame):
        raise RuntimeError("received signal %s" % signum)

    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, interrupted)
    try:
        run_name = GATE + "/RUN_ACTIONS.json"
        raw = (engineering / run_name).read_bytes()
        cfg = json.loads(raw)
        save("engineering/" + run_name, raw)
        need(cfg["schema"] == "hepta.joint-crate.actions.run.v1" and (cfg["source_commit"], cfg["source_tree"], cfg["base_commit"]) == (SOURCE, TREE, BASE), "fixed source contract")
        need(len(cfg["pins"]) == 24 and len({p["path"] for p in cfg["pins"]}) == 24 and len(set(cfg["changed_rust"])) == 5, "24 unique original pins and five Rust changes")
        need({p["path"] for p in cfg["engineering_sources"]} == {GATE + "/run_joint_crate_ci.py", WORKFLOW}, "helper and workflow pins")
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
        need(Path(__file__).resolve() == engineering / GATE / "run_joint_crate_ci.py", "actual helper identity")
        need(platform.system() == "Linux" and platform.machine() == "x86_64" and platform.python_version() == "3.12.16" and sys.implementation.name == "cpython", "fixed runner and Python")
        need(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize, "unmodified Python checks")
        need(env.get("GITHUB_REPOSITORY") == "TrillionniumFoundation/hepta-private-ci" and env.get("GITHUB_EVENT_NAME") == "push"
             and env.get("GITHUB_RUN_ATTEMPT") == "1" and env.get("GITHUB_REF") == "refs/heads/research/ndu-controlled-generation-20261213", "single original push event")
        need(all(env.get("NDU_" + n + "_OUTCOME") == "success" for n in ("PYTHON", "TOOLS", "RUST")), "tool setup outcomes")
        need(not any(env.get(k) for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS", "RUSTC", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "CARGO_BUILD_RUSTC", "CARGO_BUILD_TARGET", "NEXTEST_USER_CONFIG_FILE")), "no inherited execution overrides")
        env.update(RUSTUP_TOOLCHAIN="1.96.0", RUSTUP_AUTO_INSTALL="0", CARGO_HOME=str(out / "work/cargo_home"), CARGO_TARGET_DIR=str(out / "work/target"),
                   CARGO_BUILD_BUILD_DIR=str(out / "work/target"), CARGO_BUILD_JOBS="1", NEXTEST_TEST_THREADS="1", RUST_TEST_THREADS="1", TMPDIR=str(out / "work/tmp"),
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
                                    ("nextest", [tools["cargo"], "nextest", "--version"], "cargo-nextest 0.9.143 "), ("rustfmt", [tools["rustfmt"], "--version"], "rustfmt ")):
            need(text(run(label, argv, source)).startswith(prefix), "tool version " + label)
        need(text(git("event_head", ["rev-parse", "HEAD"], engineering)) == env["GITHUB_SHA"], "engineering event SHA")
        need(text(git("source_head", ["rev-parse", "HEAD"])) == SOURCE and text(git("source_tree", ["rev-parse", "HEAD^{tree}"])) == TREE, "fixed actual source checkout")
        git("base_ancestor", ["merge-base", "--is-ancestor", BASE, "HEAD"])
        need(text(git("base_distance", ["rev-list", "--count", BASE + "..HEAD"])) == "3", "fixed real ancestry")
        need(set(text(git("sparse_scope", ["sparse-checkout", "list"])).splitlines()) == {".cargo", "codex-rs", "scripts"}, "complete genuine workspace and scripts")
        git("complete_source_tree", ["ls-tree", "-r", "-l", "-z", "HEAD", "--", ".cargo", "codex-rs", "scripts", "AGENTS.md", "justfile"])
        for scope, checkout, pins in (("source", source, cfg["pins"]), ("engineering", engineering, cfg["engineering_sources"] + [{"path": run_name, **identity(raw)}])):
            tree = git(scope + "_pinned_tree", ["ls-tree", "-z", "HEAD", "--", *[p["path"] for p in pins]], checkout).read_bytes()
            found = {v.split(b"\t", 1)[1].decode(): v.split(b"\t", 1)[0].split()[2].decode() for v in tree.split(b"\0") if v}
            need(found == {p["path"]: p["git_blob"] for p in pins}, "real tree pinned identities " + scope)
        diff = git("full_tree_diff", ["diff", "--name-only", "--no-renames", "-z", BASE, "HEAD", "--"]).read_bytes()
        need(diff.endswith(b"\0"), "complete nonempty NUL diff")
        changed = [os.fsdecode(p) for p in diff.split(b"\0") if p]
        need({p for p in changed if p.endswith(".rs")} == set(cfg["changed_rust"]), "exact five changed Rust sources")
        need(all(not owned(p) or p in cfg["changed_rust"] for p in changed), "no omitted additional formatter owners")
        need(not git("before_status", ["status", "--porcelain=v1", "-z", "--untracked-files=all"]).read_bytes(), "clean source before tests")
        run("just_test", [tools["just"], "test", "--locked", "-p", "codex-hepta-bellman-operator"], source / "codex-rs", LIMITS["test"])
        report["tests_passed"] = True
        need(not git("after_test_status", ["status", "--porcelain=v1", "-z", "--untracked-files=all"]).read_bytes(), "tests preserved source")
        run("just_fmt", [tools["just"], "fmt", "--base", BASE], source / "codex-rs", LIMITS["fmt"])
        report["fmt_exit_zero"] = True
    except BaseException as exc:
        report["error"] = repr(exc)
    finally:
        if "tools" in locals() and tools.get("git") and not unsafe_group:
            try:
                git("final_diff", ["diff", "--binary", "HEAD", "--"], allow_failure=True)
                report["worktree_clean"] = not git("final_status", ["status", "--porcelain=v1", "-z", "--untracked-files=all"]).read_bytes()
                git("final_diff_exit", ["diff", "--exit-code", "HEAD", "--"])
            except BaseException as exc:
                report["final_observation_error"] = repr(exc)
        elif unsafe_group:
            report["final_observation_skipped"] = "owned group cleanup unconfirmed"
        junit = out / "work/target/nextest/local/junit.xml"
        if junit.is_file():
            save("junit.xml", junit.read_bytes())
        report["pre_publication_elapsed_seconds"] = time.monotonic() - start
        report["usage_before_publication"] = {n: {"user_cpu_seconds": r.ru_utime, "system_cpu_seconds": r.ru_stime, "maxrss_bytes": r.ru_maxrss * 1024}
            for n, r in (("self", resource.getrusage(resource.RUSAGE_SELF)), ("reaped_children", resource.getrusage(resource.RUSAGE_CHILDREN)))}
        report["aggregate_reaped_cpu_seconds"] = sum(r["user_cpu_seconds"] + r["system_cpu_seconds"] for r in report["usage_before_publication"].values())
        report["peak_RSS_values_not_additive"] = True
        report["accepted"] = all(report[k] for k in ("tests_passed", "fmt_exit_zero", "worktree_clean")) and not any(k in report for k in ("error", "final_observation_error")) and not unsafe_group
        save_json("execution_receipt.json", report)
        files = [p for parent in (out / "source", out / "engineering", out / "logs") for p in parent.rglob("*") if p.is_file()]
        files += [out / name for name in ("execution_receipt.json", "junit.xml") if (out / name).is_file()]
        save_json("artifact_manifest.json", {"scope": "gate originals; excludes this manifest, work directory, and outer workflow metadata", "files": {p.relative_to(out).as_posix(): identity(p.read_bytes()) for p in files}})
    print(json.dumps({k: report[k] for k in ("accepted", "tests_passed", "fmt_exit_zero", "worktree_clean")}), flush=True)
    return 0 if report["accepted"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
