"""One independent Actions format gate; never execute research modules."""
import time
START = time.monotonic()
import argparse, hashlib, json, os, platform, re, resource, shutil, stat, sys, types
from pathlib import Path

BASE = "c48dc9df0021443679094df8d0fbedfa1fdf134e"
ROOT = "experiments/multimodal_output_portfolio/control/continuation_20261217/policy90_format/ci_only"
WORKFLOW = ".github/workflows/ndu-policy90-format-only.yml"
PHASE = ROOT.rsplit("/", 1)[0] + "/frozen_phase.py"
PHASE_SHA = "20baba3f3f348a419fc113b807783d2afa8e0548584d8139b6d3b52800144d71"
FORMATS = {"AGENTS.md", "justfile", "scripts/format.py", "scripts/just-shell.py",
           "codex-rs/rust-toolchain.toml"}
CAP = 8 << 20


def need(ok, message):
    if not ok:
        raise ValueError(message)


def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def read(path, cap=2 << 20):
    a = path.lstat()
    need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_size <= cap, "ordinary bounded file")
    raw, b = path.read_bytes(), path.lstat()
    fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(fields(a) == fields(b) and len(raw) == a.st_size, "changed file during read")
    return raw


def save(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    need(len(raw) <= 256 << 10, "record cap")
    path.write_bytes(raw)


def owned(path):
    name = Path(path).name
    return (path == "justfile" or path.endswith(".rs")
            or name in {"pyproject.toml", "ruff.toml", ".ruff.toml", "rustfmt.toml", ".rustfmt.toml",
                        "BUILD", "WORKSPACE", "MODULE.bazel"}
            or name.startswith(("BUILD.", "WORKSPACE."))
            or name.endswith((".BUILD.bazel", ".MODULE.bazel", ".bzl", ".sky"))
            or ".bzl." in name or ".sky." in name
            or (path.startswith(("scripts/", ".github/", "sdk/python/")) and path.endswith((".py", ".pyi"))))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    repo = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
    out = args.out.resolve()
    need(not out.exists() and not out.is_relative_to(repo), "fresh output outside checkout")
    out.mkdir()
    (out / "source").mkdir()
    logs = out / "logs"
    logs.mkdir()
    report = {"schema": "hepta.policy90.format-only.receipt.v1", "passed": False,
              "actual_just_fmt_invoked": False, "automatic_retries": 0, "commands": [],
              "format_base": BASE, "scientific_trial": False, "model_executed": False,
              "experiments_python_owned_by_formatter": False, "cgroup_memory_limit_claimed": False,
              "event": {k: os.environ.get(k) for k in
                        ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_REF")}}
    try:
        need(sys.platform == "linux", "Linux resource accounting")
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        os.nice(max(0, 15 - os.nice(0)))
        resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
        resource.setrlimit(resource.RLIMIT_CPU, (20, 21))
        resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        report["limits"] = {"affinity": sorted(os.sched_getaffinity(0)), "nice": os.nice(0),
                            "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
                            "cpu_soft_hard_per_process": [20, 21], "aggregate_cpu_limit_claimed": False,
                            "whole_helper_seconds": 120, "phase_deadline_offset_seconds": 116,
                            "command_seconds": 60, "cleanup_seconds": 2, "observed_artifact_cap": CAP}
        run_path = ROOT + "/RUN_FORMAT_CI.json"
        run_raw = read(repo / run_path)
        manifest = json.loads(run_raw)
        dest = out / "source" / run_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(run_raw)
        need(manifest["schema"] == "hepta.policy90.format-only.run.v1"
             and manifest["format_base"] == BASE, "fixed format contract")
        rows = manifest["code_sources"] + manifest["format_sources"] + manifest["engineering_sources"]
        need(len(manifest["code_sources"]) == 8 and len(manifest["format_sources"]) == 5
             and {f["path"] for f in manifest["format_sources"]} == FORMATS
             and {f["path"] for f in manifest["engineering_sources"]} == {ROOT + "/run_format_ci.py", WORKFLOW},
             "eight code, five formatter, helper and workflow pins")
        need(len({f["path"] for f in rows}) == len(rows), "unique source paths")
        originals = {run_path: run_raw}
        for f in rows:
            p = Path(f["path"])
            need(not p.is_absolute() and p.as_posix() == f["path"] and ".." not in p.parts, "source path")
            raw = read(repo / p)
            originals[f["path"]] = raw
            dest = out / "source" / p
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
            need(ident(raw) == {k: f[k] for k in ("bytes", "sha256", "git_blob")}, "source pin: " + str(p))
        report["source_identities"] = {p: ident(raw) for p, raw in originals.items()}
        need(platform.python_version() == "3.12.16" and sys.implementation.name == "cpython"
             and sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize, "pinned CPython")
        need(os.environ.get("GITHUB_REPOSITORY") == "TrillionniumFoundation/hepta-private-ci"
             and os.environ.get("GITHUB_RUN_ATTEMPT") == "1" and os.environ.get("GITHUB_EVENT_NAME") == "push"
             and os.environ.get("GITHUB_REF") == "refs/heads/research/ndu-controlled-generation-20261213",
             "one original push event")
        need(re.fullmatch("[0-9a-f]{40}", os.environ["GITHUB_SHA"]), "event SHA")
        need(os.environ.get("NDU_PYTHON_OUTCOME") == "success"
             and os.environ.get("NDU_JUST_OUTCOME") == "success", "setup outcomes")
        need(Path(__file__).resolve() == repo / ROOT / "run_format_ci.py", "actual helper source")
        need(ident(originals[PHASE])["sha256"] == PHASE_SHA, "frozen process-group supervisor")
        phase = types.ModuleType("format_frozen_phase")
        phase.__file__ = str(out / "source" / PHASE)
        exec(compile(originals[PHASE], phase.__file__, "exec", dont_inherit=True), phase.__dict__)
        tools = {name: shutil.which(name) for name in ("git", "just", "python3")}
        need(all(tools.values()), "ordinary Git, just and recipe Python")
        report["tools"], report["python"] = tools, sys.version
        conflicts = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
                     "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_SHALLOW_FILE", "GIT_NAMESPACE",
                     "GIT_REPLACE_REF_BASE", "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS")
        need(not any(os.environ.get(k) for k in conflicts), "inherited Git override; no repair")
        # Command-scope config is inherited by just, its shell, and formatter Git.
        env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0", PYTHONDONTWRITEBYTECODE="1",
                   GIT_CONFIG_COUNT="2",
                   GIT_CONFIG_KEY_0="core.preloadIndex", GIT_CONFIG_VALUE_0="false",
                   GIT_CONFIG_KEY_1="index.threads", GIT_CONFIG_VALUE_1="1")
        report["git_runtime_config"] = {"core.preloadIndex": "false", "index.threads": "1"}

        def command(argv, cwd=repo, cap=256 << 10):
            need(time.monotonic() < START + 116, "shared phase deadline")
            n = len(report["commands"])
            paths = {k: logs / ("%02d.%s" % (n, k)) for k in ("stdout", "stderr")}
            os.chdir(cwd)
            r = phase.run_phase(argv, environment=env, logs=paths,
                                deadline=min(START + 116, time.monotonic() + 60), cap=cap)
            r["cwd"] = str(cwd)
            report["commands"].append(r)
            if argv[:2] == [tools["just"], "fmt"]:
                report["actual_just_fmt_invoked"] = "pid" in r
            save(logs / ("%02d.json" % n), r)
            need(r["complete"] and r.get("group_absent") is True, "command/group/resource failure")
            need(sum(p.stat().st_size for p in out.rglob("*") if p.is_file()) <= CAP, "artifact envelope")
            return read(paths["stdout"], cap)

        def git(*argv, cap=256 << 10):
            return command([tools["git"], "--no-lazy-fetch", "--no-pager", "-c", "gc.auto=0",
                            "-c", "maintenance.auto=false", *argv], cap=cap)

        report["git_version"] = git("--version").decode().strip()
        need(git("rev-parse", "HEAD").decode().strip() == os.environ["GITHUB_SHA"], "checkout event identity")
        git("merge-base", "--is-ancestor", BASE, "HEAD")
        report["base_distance"] = int(git("rev-list", "--count", BASE + "..HEAD"))
        tree = git("ls-tree", "-z", "HEAD", "--", *originals).decode().split("\0")
        tree = {v.split("\t", 1)[1]: v.split("\t", 1)[0].split()[2] for v in tree if v}
        need(tree == {p: ident(raw)["git_blob"] for p, raw in originals.items()}, "real event tree source identities")
        raw_diff = git("diff", "--name-only", "--diff-filter=ACDMRT", "--no-renames", "-z",
                       BASE, "HEAD", "--", cap=2 << 20)
        need(not raw_diff or raw_diff.endswith(b"\0"), "complete NUL path list")
        changed = raw_diff.decode().split("\0")[:-1] if raw_diff else []
        blocked = [p for p in changed if owned(p)]
        report.update(changed_path_count=len(changed), formatter_owned_changed_count=len(blocked),
                      formatter_owned_changed_first_64=blocked[:64])
        need(not blocked, "owned changes require complete owning checkout; sparse omission is forbidden")
        need(all(f["path"] in changed for f in manifest["code_sources"] + manifest["engineering_sources"]),
             "listed code must be real changes since fixed base")
        need(not git("status", "--porcelain=v1", "--untracked-files=all"), "clean before fmt")
        need(command([tools["python3"], "--version"]).decode().strip() == "Python 3.12.16", "recipe Python version")
        need(command([tools["just"], "--version"]).decode().strip() == "just 1.51.0", "just version")
        command([tools["just"], "fmt", "--base", BASE], repo / "codex-rs")
        git("diff", "--exit-code", "--")
        need(not git("status", "--porcelain=v1", "--untracked-files=all"), "clean after fmt")
        need(all(read(repo / p) == raw for p, raw in originals.items()), "source after identity")
        report["passed"] = time.monotonic() < START + 120
    except BaseException as exc:
        report["error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    usage = {n: resource.getrusage(k) for n, k in
             (("self", resource.RUSAGE_SELF), ("reaped_children", resource.RUSAGE_CHILDREN))}
    report["usage_before_publication"] = {n: {"cpu_seconds": u.ru_utime + u.ru_stime,
        "user_cpu_seconds": u.ru_utime, "system_cpu_seconds": u.ru_stime,
        "maxrss_bytes": u.ru_maxrss * 1024} for n, u in usage.items()}
    report["aggregate_cpu_seconds"] = sum(u.ru_utime + u.ru_stime for u in usage.values())
    report["peak_RSS_values_not_additive"] = True
    report["elapsed_before_publication"] = time.monotonic() - START
    rows, scan_complete = {}, False
    try:
        total = 0
        for p in sorted(out.rglob("*")):
            need(not p.is_symlink(), "artifact symlink")
            if p.is_file():
                raw = read(p, 4 << 20)
                total += len(raw)
                need(total <= CAP - (512 << 10), "final artifact envelope")
                rows[p.relative_to(out).as_posix()] = ident(raw)
        scan_complete = True
    except BaseException as exc:
        report.update(passed=False, inventory_error=str(exc)[:1000])
    if time.monotonic() > START + 120:
        report.update(passed=False, final_deadline_exceeded=True)

    def publish():
        save(out / "execution_receipt.json", report)
        rows["execution_receipt.json"] = ident(read(out / "execution_receipt.json"))
        save(out / "artifact_manifest.json", {"files": rows, "complete": scan_complete,
             "scope": "Helper originals; excludes this manifest and later workflow platform metadata."})
    publish()
    if time.monotonic() > START + 120:
        report.update(passed=False, final_deadline_exceeded=True)
        publish()
    print(json.dumps({"passed": report["passed"], "actual_just_fmt_invoked": report["actual_just_fmt_invoked"]}), flush=True)
    return 0 if report["passed"] and time.monotonic() <= START + 120 else 1


if __name__ == "__main__":
    raise SystemExit(main())
